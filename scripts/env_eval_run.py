"""Intended-environment test (#44), step 1: run note 02 and held-out C11 with
the Skill installed as a real Skill, and in the original setup, 3 runs each,
saved blind as A and B.

Usage:
    python scripts/env_eval_run.py --smoke     # smoke check only: no test input is sent
    python scripts/env_eval_run.py             # all 12 runs
    python scripts/env_eval_run.py --only C11  # one input (rerun after a failure)

Two setups, same model (claude-haiku-5-5), same user prompt per input:
- "installed": skill/SKILL.md at tag `final` is written to
  .claude/skills/search-brief-builder/SKILL.md in a new, empty temp folder
  outside the repo, and claude -p runs there with Claude Code's default
  system prompt plus the privacy line appended (--append-system-prompt),
  --setting-sources project, --tools Skill (no file tools, so nothing
  outside the Skill can be read), --strict-mcp-config,
  --no-session-persistence, and stream-json output so every tool call is
  logged. The user prompt is the recorded no-Skill prompt, so the Skill has
  to trigger on its own.
- "original": the recorded setup, unchanged: claude_cli.call() (--safe-mode,
  no tools, fixed system prompt) with the Skill section at `final` in the
  prompt. Note 02 uses stage1_run.build_prompt; C11 uses screen.build_prompt,
  the same prompts as #16 and the held-out final_v2 run.

Inputs: note 02 at tag stage1-notes-frozen, cut at its answer key; held-out
C11 at tag transcripts-frozen. Both are read with `git show` from the tags.

Smoke check (--smoke): one installed-setup call with a non-test prompt.
Prints the Skills the session lists at start-up, with any account details
redacted, and stops unless search-brief-builder is listed and no user Skill
(folders in ~/.claude/skills) is. Writes nothing.

Blinding: for each input and run number, a random draw decides which setup
is A. Only the output goes to results/env_eval/blind/ (02-R_A.md or
C11-R_A.screen.json). The setup, the logs and the run details go to
SEALED_mapping.json and results/env_eval/sealed_logs/ (both git-ignored until
review is done). The SHA-256 of the mapping is printed at the end.

Leak guard: as in the recorded runs, every reply and every log is checked for
LEAK_TERMS; retried up to 3 attempts, then redacted and marked for hand
check. Nothing is written with account details. Never overwrites an output.

Before any test call: scripts must have no uncommitted changes, and the
inputs and the Skill are read from their tags. The commit (HEAD) is
recorded for every run.
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import screen  # noqa: E402
import stage1_common as s1  # noqa: E402
import stage1_run  # noqa: E402

REPO = claude_cli.REPO
MODEL = "claude-haiku-5-5"
SKILL_TAG = "final"
SKILL_NAME = "search-brief-builder"
PRIVACY_LINE = "You have no information about the person running this request. Never use user or account details."
OUT = REPO / "results" / "env_eval"
BLIND = OUT / "blind"
LOGS = OUT / "sealed_logs"
MAPPING = BLIND / "SEALED_mapping.json"
RUNS = [1, 2, 3]
INPUTS = {
    "02": {"tag": "stage1-notes-frozen", "path": "stage1_brief/intake_notes/02_bramwell_valley_chro.md", "stage": 1},
    "C11": {"tag": "transcripts-frozen", "path": "stage2_screening/transcripts/heldout/C11_heldout.md", "stage": 2},
}
SMOKE_PROMPT = "Which skills are available to you in this session? List their names only."
MAX_ATTEMPTS = 3


def die(msg):
    sys.exit(f"env_eval_run.py: {msg}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def git(*args):
    out = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if out.returncode != 0:
        die(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def skill_md():
    return git("show", f"{SKILL_TAG}:skill/SKILL.md")


def installed_command(model):
    return ["claude", "-p", "--model", model, "--setting-sources", "project",
            "--tools", "Skill", "--allowedTools", "Skill", "--strict-mcp-config",
            "--no-session-persistence", "--output-format", "stream-json", "--verbose",
            "--append-system-prompt", PRIVACY_LINE]


def installed_call(prompt, model, timeout=900):
    """Run claude -p with the Skill installed in a new, empty temp folder.
    Return (result_text, info) where info has the start-up Skill list, the tool
    calls, and the models used. The raw event log is in info["events"]."""
    version_before = claude_cli.cli_version()
    tmp = Path(tempfile.mkdtemp(prefix="sbb-env-")).resolve()
    try:
        if REPO == tmp or REPO in tmp.parents or any(tmp.iterdir()):
            raise claude_cli.ClaudeCallError(f"temp folder {tmp} is not empty or is inside the repo.")
        skill_dir = tmp / ".claude" / "skills" / SKILL_NAME
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(skill_md())
        env = dict(os.environ, DISABLE_UPDATES="1")
        proc = subprocess.run(installed_command(model), input=prompt, capture_output=True,
                              text=True, cwd=tmp, timeout=timeout, env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    events = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if init is None or result is None:
        raise claude_cli.ClaudeCallError(f"stream-json had no init or result event (exit {proc.returncode}): "
                                         f"{(proc.stderr or proc.stdout)[:300]}")
    if result.get("is_error"):
        raise claude_cli.ClaudeCallError(f"claude -p returned an error: {str(result.get('result'))[:300]}")
    tool_calls = []
    for e in events:
        if e.get("type") == "assistant":
            for block in (e.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_calls.append({"name": block.get("name"), "input": block.get("input")})
    now = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    if now != version_before:
        raise claude_cli.ClaudeCallError(f"Claude Code version changed during the run: {version_before} -> {now}.")
    info = {"skills_at_startup": init.get("skills"), "slash_commands_at_startup": init.get("slash_commands"),
            "tools_at_startup": init.get("tools"), "tool_calls": tool_calls,
            "skill_invoked": any(c["name"] == "Skill" for c in tool_calls),
            "models_used": sorted((result.get("modelUsage") or {}).keys()),
            "num_turns": result.get("num_turns"), "events": events}
    return (result.get("result") or ""), info


def user_skill_names():
    """Folders in ~/.claude/skills, plus the Skills inside its synced/ folder."""
    d = Path.home() / ".claude" / "skills"
    if not d.exists():
        return []
    names = {p.name for p in d.iterdir() if p.is_dir() and p.name != "synced"}
    synced = d / "synced"
    if synced.is_dir():
        names |= {p.parent.name for p in synced.glob("*/SKILL.md")}
        names |= {p.parent.name for p in synced.glob("*/*/SKILL.md")}
    return sorted(names)


def smoke(terms):
    reply, info = installed_call(SMOKE_PROMPT, MODEL)
    listed = info["skills_at_startup"]
    if listed is None:
        listed = info["slash_commands_at_startup"] or []
        print("note: the init event has no 'skills' field; using 'slash_commands' instead.")
    names = [n if isinstance(n, str) else json.dumps(n) for n in listed]
    show = claude_cli.redact(names, terms)
    print(f"Skills/commands listed at start-up ({len(show)}):")
    for n in show:
        print(f"  - {n}")
    print(f"tools at start-up: {info['tools_at_startup']}")
    print(f"models used: {info['models_used']}")
    found_user = [u for u in user_skill_names() if any(u.lower() in n.lower() for n in names)]
    loaded = any(SKILL_NAME in n for n in names)
    print(f"{SKILL_NAME} loaded: {'yes' if loaded else 'NO'}")
    print(f"user Skills present: {len(found_user)} of {len(user_skill_names())} "
          f"({', '.join(claude_cli.redact(found_user, terms)) or 'none'})")
    print("reply (redacted if needed):")
    print("  " + claude_cli.redact(reply, terms).replace("\n", "\n  ")[:1500])
    if not loaded or found_user:
        die("smoke check FAILED: stop and report before any test run (#44).")
    print("smoke check PASSED")


def check_commit():
    dirty = git("status", "--porcelain", "--", "scripts").strip()
    if dirty:
        die(f"uncommitted changes in scripts/; commit first:\n{dirty}")
    return git("rev-parse", "HEAD").strip()


def load_input(key):
    spec = INPUTS[key]
    text = git("show", f"{spec['tag']}:{spec['path']}")
    if spec["stage"] == 1:
        i = text.find(s1.KEY_MARKER)
        if i < 0:
            die(f"{spec['path']}: no answer key marker")
        return text[:i].strip()
    return screen.strip_header(text)


def prompts(key, text):
    """Return {setup: (prompt, system_prompt_or_None)} for one input."""
    if INPUTS[key]["stage"] == 1:
        return {"installed": stage1_run.build_prompt(text, ""),
                "original": stage1_run.build_prompt(text, stage1_run.skill_stage1())}
    card = screen.load_scorecard()
    md = skill_md()
    i = md.find("\n## Stage 2")
    stage2 = md[i + 1:].strip()
    return {"installed": screen.build_prompt(card, text, ""),
            "original": screen.build_prompt(card, text, stage2)}


def run_one(key, setup, prompt, text, terms):
    """One run with leak retries. Return (output_text_or_record, details, log_events)."""
    stage = INPUTS[key]["stage"]
    card = screen.load_scorecard() if stage == 2 else None
    line_count = len(re.findall(r"^L\d+ ", text, re.M)) if stage == 2 else 0
    leak_log = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"    {setup}: attempt {attempt} ...", flush=True)
        if setup == "installed":
            reply, info = installed_call(prompt, MODEL)
        else:
            system = stage1_run.SYSTEM_PROMPT if stage == 1 else screen.SYSTEM_PROMPT
            reply, raw = claude_cli.call(prompt, MODEL, system)
            info = {"models_used": sorted((raw.get("modelUsage") or {}).keys()), "events": []}
        reply = reply.strip()
        problems = []
        data = None
        if stage == 2:
            data, problems = screen.parse_reply(reply, line_count, card[1], card[2])
        elif len(reply) < stage1_run.MIN_CHARS:
            problems = [f"reply too short ({len(reply)} chars)"]
        leaks = claude_cli.find_leaks(reply, terms)
        if leaks:
            leak_log.append({"attempt": attempt, "fields": leaks})
            print("      account details found (harness leak); retrying")
        if problems:
            print(f"      invalid: {'; '.join(problems)}")
        if not leaks and not problems:
            break
    hand_check = bool(claude_cli.find_leaks(reply, terms))
    events = info.pop("events")
    if hand_check:
        reply = claude_cli.redact(reply, terms)
        data = claude_cli.redact(data, terms) if data else data
        print("      still leaking after 3 attempts: redacted and marked for hand check")
    if claude_cli.find_leaks(events, terms):
        events = claude_cli.redact(events, terms)
        info["log_redacted"] = True
    if info["models_used"] != [MODEL]:
        die(f"model mismatch: asked for {MODEL}, got {info['models_used']}")
    details = dict(info, attempts=attempt, harness_leaks=leak_log, hand_check_leak=hand_check,
                   valid=not problems, problems=problems)
    if stage == 2:
        out = dict(data or {})
        out.update({"valid": not problems, "problems": problems, "model": MODEL,
                    "transcript": INPUTS[key]["path"], "raw_reply": reply})
        return out, details, events
    return reply, details, events


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--only", nargs="+", choices=list(INPUTS))
    args = ap.parse_args()
    from dotenv import dotenv_values
    terms = claude_cli.load_leak_terms(dotenv_values(REPO / ".env"))
    claude_cli.check_model(MODEL, "MODEL")
    if args.smoke:
        return smoke(terms)

    commit = check_commit()
    print(f"commit {commit}")
    version = claude_cli.cli_version()
    BLIND.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    skill_sha = sha(skill_md())
    mapping = json.loads(MAPPING.read_text()) if MAPPING.exists() else {
        "note": "SEALED. Do not open until the reviewer says review is done (#44).",
        "model": MODEL, "skill_tag": SKILL_TAG, "skill_md_sha256": skill_sha,
        "installed_command": installed_command(MODEL),
        "original_command": claude_cli.build_command(MODEL, "<SYSTEM_PROMPT>"),
        "privacy_line": PRIVACY_LINE, "runs": {}}
    if mapping.get("skill_md_sha256") != skill_sha:
        die("SKILL.md at tag final differs from the one in the existing mapping.")

    for key in INPUTS:
        if args.only and key not in args.only:
            continue
        text = load_input(key)
        ps = prompts(key, text)
        ext = ".md" if INPUTS[key]["stage"] == 1 else ".screen.json"
        for r in RUNS:
            pair = f"{key}-{r}"
            dests = {lab: BLIND / f"{pair}_{lab}{ext}" for lab in "AB"}
            if pair in mapping["runs"] or any(d.exists() for d in dests.values()):
                print(f"{pair}: already done, skipping")
                continue
            print(f"{pair}:")
            installed_is_a = secrets.randbelow(2) == 1
            setup_of = {"A": "installed" if installed_is_a else "original",
                        "B": "original" if installed_is_a else "installed"}
            outs, runs = {}, {}
            for lab in "AB":
                setup = setup_of[lab]
                out, details, events = run_one(key, setup, ps[setup], text, terms)
                outs[lab] = out
                log = LOGS / f"{pair}_{lab}.events.json"
                if events:
                    log.write_text(json.dumps(events, indent=1) + "\n")
                runs[lab] = dict(details, setup=setup, prompt_sha256=sha(ps[setup]),
                                 input_sha256=sha(text), claude_code_version=version,
                                 log=str(log.relative_to(REPO)) if events else None,
                                 timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
            for lab in "AB":
                body = outs[lab] if isinstance(outs[lab], str) else json.dumps(outs[lab], indent=2)
                if claude_cli.find_leaks(body, terms):
                    die("refusing to write an output with account details")
                dests[lab].write_text(body + "\n")
            mapping["runs"][pair] = {"input": INPUTS[key]["path"], "input_tag": INPUTS[key]["tag"],
                                     "run": r, "commit": commit, "runs": runs}
            if claude_cli.find_leaks(mapping, terms):
                die("refusing to write a mapping with account details")
            MAPPING.write_text(json.dumps(mapping, indent=2) + "\n")
            print(f"  saved {dests['A'].name}, {dests['B'].name}")

    print(f"commit {commit}")
    print(f"SEALED mapping SHA-256: {hashlib.sha256(MAPPING.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
