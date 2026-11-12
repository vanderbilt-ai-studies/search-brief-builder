"""Shared helper: one isolated, non-interactive Claude Code call (`claude -p`).

Used by screen.py (and later grade.py). Uses Jordyn's existing Claude Code
sign-in; no API key.

Isolation:
- Runs from a NEW, EMPTY temporary folder outside the repo, deleted after.
- --safe-mode turns off CLAUDE.md files, skills, plugins, hooks, and MCP
  servers; --tools "" gives the model no tools; --system-prompt replaces
  Claude Code's default prompt.
- Stops if the model name is empty or an alias, or if the model claude -p
  reports using is not exactly the one requested.

Known limitation (account context): with the normal Claude Code sign-in,
Claude Code attaches the signed-in user's email to every call, even with
--safe-mode, --restricted, or CLAUDE_CODE_DISABLE_ATTACHMENTS=1. Only
--bare drops it, and --bare needs an API key, which this project does not
use. So every script guards against it:
- the screener's system prompt says it has no information about the person
  running the request (the same line in every round);
- every model output is checked for the terms in LEAK_TERMS (.env, never
  committed) with find_leaks(); a leaking output is retried, and redacted
  with redact() if it still leaks, so no file is ever written with them;
- `python scripts/claude_cli.py --scan FILE...` checks files on disk.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ALIASES = {"opus", "sonnet", "haiku", "fable", "default", "best", "opusplan"}


class ClaudeCallError(RuntimeError):
    pass


def check_model(name, var):
    if not name:
        raise ClaudeCallError(f"{var} is empty in .env.")
    if name.lower() in ALIASES or not re.match(r"^claude-[a-z]+-\d", name):
        raise ClaudeCallError(f"{var}={name!r} looks like an alias. Use a full model name, e.g. claude-haiku-5-5.")
    return name


_VERSION = None


def cli_version():
    """The Claude Code version, e.g. "2.1.322 (Claude Code)". Recorded in every
    output so a harness change between rounds is visible."""
    global _VERSION
    if _VERSION is None:
        if shutil.which("claude") is None:
            raise ClaudeCallError("the claude command is not on the PATH.")
        out = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=60)
        _VERSION = out.stdout.strip()
        if out.returncode != 0 or not _VERSION:
            raise ClaudeCallError(f"claude --version failed: {out.stderr.strip()[:200]}")
    return _VERSION


def build_command(model, system_prompt):
    return ["claude", "-p", "--safe-mode", "--tools", "", "--strict-mcp-config",
            "--disable-slash-commands", "--no-session-persistence",
            "--output-format", "json", "--model", model,
            "--system-prompt", system_prompt]


def call(prompt, model, system_prompt, timeout=900):
    """Send prompt on stdin. Return (result_text, raw_json)."""
    version_before = cli_version()
    tmp = Path(tempfile.mkdtemp(prefix="sbb-")).resolve()
    try:
        if REPO == tmp or REPO in tmp.parents or any(tmp.iterdir()):
            raise ClaudeCallError(f"temp folder {tmp} is not empty or is inside the repo.")
        # DISABLE_UPDATES=1: documented env var that blocks all Claude Code updates,
        # so a scripted call can never update the CLI mid-run.
        env = dict(os.environ, DISABLE_UPDATES="1")
        proc = subprocess.run(build_command(model, system_prompt), input=prompt,
                              capture_output=True, text=True, cwd=tmp, timeout=timeout, env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise ClaudeCallError(f"claude -p did not return JSON (exit {proc.returncode}): "
                              f"{(proc.stderr or proc.stdout)[:300]}")
    if out.get("is_error"):
        raise ClaudeCallError(f"claude -p returned an error: {str(out.get('result'))[:300]}")
    used = set((out.get("modelUsage") or {}).keys())
    if used != {model}:
        raise ClaudeCallError(f"model mismatch: asked for {model}, claude -p reported {sorted(used)}.")
    # Stop if Claude Code updated itself mid-run.
    now = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    if now != version_before:
        raise ClaudeCallError(f"Claude Code version changed during the run: {version_before} -> {now}.")
    return out["result"], out


# --- Account-detail leak guard -------------------------------------------

REDACTED = "[REDACTED]"


def load_leak_terms(env):
    """Terms from LEAK_TERMS in .env (comma-separated). Required."""
    terms = [t.strip() for t in (env.get("LEAK_TERMS") or "").split(",") if t.strip()]
    if not terms:
        raise ClaudeCallError("LEAK_TERMS is empty in .env. Set it to the account details the "
                              "scripts must never write (see .env.example).")
    return terms


def _pattern(terms):
    # Substring, case-insensitive (so plurals and possessives count too);
    # longest first so the email is matched whole rather than in parts.
    alts = sorted((re.escape(t) for t in terms), key=len, reverse=True)
    return re.compile("|".join(alts), re.I)


def find_leaks(value, terms, path=""):
    """Return the field paths (not the text) where any term appears."""
    pat = _pattern(terms)
    hits = []
    if isinstance(value, str):
        if pat.search(value):
            hits.append(path or "<text>")
    elif isinstance(value, dict):
        for k, v in value.items():
            hits += find_leaks(v, terms, f"{path}.{k}" if path else k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            hits += find_leaks(v, terms, f"{path}[{i}]")
    return hits


def redact(value, terms):
    pat = _pattern(terms)
    if isinstance(value, str):
        return pat.sub(REDACTED, value)
    if isinstance(value, dict):
        return {k: redact(v, terms) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, terms) for v in value]
    return value


def scan_files(paths, terms):
    """Return {path: [line numbers]} for files that contain any term."""
    pat = _pattern(terms)
    found = {}
    for p in paths:
        lines = [i for i, ln in enumerate(Path(p).read_text().split("\n"), 1) if pat.search(ln)]
        if lines:
            found[str(p)] = lines
    return found


if __name__ == "__main__":
    import argparse
    import sys
    from dotenv import dotenv_values
    ap = argparse.ArgumentParser(description="Scan files for account details (LEAK_TERMS in .env).")
    ap.add_argument("--scan", nargs="+", required=True, type=Path)
    args = ap.parse_args()
    terms = load_leak_terms(dotenv_values(REPO / ".env"))
    found = scan_files(args.scan, terms)
    for p, lines in found.items():
        print(f"LEAK {p}: lines {', '.join(map(str, lines))}")
    print(f"scanned {len(args.scan)} file(s): {len(found)} with account details")
    sys.exit(1 if found else 0)
