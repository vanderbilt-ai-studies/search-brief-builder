"""Step 2: generate synthetic interview transcripts from truth sheets.

Usage:
    python scripts/generate.py --truth-sheets stage2_screening/truth_sheets \
                               --out stage2_screening/transcripts \
                               [--cases C01 C03] [--sets dev heldout]

- Reads each truth sheet (skips _TEMPLATE.md). --cases limits which cases run.
- Writes two transcripts per case, one dev and one held-out, with different
  names and wording: <out>/dev/C01_dev.md and <out>/heldout/C01_heldout.md.
- Numbers every line (L1, L2, ...) so the screener can cite evidence.
- Calls Claude Code in non-interactive mode (`claude -p`) with Jordyn's
  existing sign-in; no API key. Uses GENERATOR_MODEL from .env (--model),
  with its own prompt, separate from the screener. GENERATOR_MODEL must be
  a full model name, never an alias; stop with an error otherwise, or if
  the model reported in the JSON output does not match.
- Records the generator model name in a header comment at the top of each
  transcript (and in a generation log), so the frozen set shows which model
  wrote it. screen.py must strip that header before screening.
- Runs each call the same isolated way as screen.py (new empty temp folder
  outside the repo, --safe-mode, --tools ""), and passes the truth sheet
  text in the prompt, so the generator sees only that truth sheet. Only the
  candidate, truth table, hard case, and generator-notes sections are sent;
  the expected output, red lines, and mistakes are grader-only.
- Matched pairs (C07, C08): generate only the "a" transcript with the model.
  Build "b" by copying "a" and appending the disclosure from the "b" truth
  sheet, then check the two files differ only in that line.
- Never overwrites an existing transcript. The sets are frozen after step 3.
- Account-detail leak guard (see claude_cli.py): Claude Code attaches the
  signed-in user's email to every call. Each generated transcript is
  checked for the terms in LEAK_TERMS (.env); a leaking transcript is
  rejected and regenerated, sharing the 3 attempts. If it still leaks, the
  script stops without writing it. Leaking attempts are counted in the
  generation log ("leak_attempts").
"""

import argparse
import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402  (leak guard)

REPO = Path(__file__).resolve().parent.parent
ALIASES = {"opus", "sonnet", "haiku", "fable", "default", "best", "opusplan"}
SETS = ("dev", "heldout")
MAX_ATTEMPTS = 3
MIN_WORDS, MAX_WORDS = 1100, 2000  # truth sheets ask for about 1,200 to 1,800
CLOSING_ASK = "Is there anything else I should know?"
CLOSING_END = "I'm excited about this one."
CLOSING_LINE = "Thanks. I'll be in touch about next steps."
CLIENT_NAME_PATTERN = re.compile(r"harlow|finch", re.I)

SYSTEM_PROMPT = (
    "You write fictional screening-interview transcripts used to test an AI "
    "screening tool for executive search. Follow the brief exactly. Output "
    "only the transcript lines, with no title, notes, or commentary."
)

ROLE_CONTEXT = """\
The role: Chief People Officer at a family-founded consumer products company \
in the Midwest. This is a confidential search.

The consultant is from an executive search firm. About the client and the \
role, the consultant says only three things: the role is Chief People \
Officer, the client is "a family-founded consumer products company in the \
Midwest", and there are union contract negotiations at two plants next year. \
The consultant gives no other detail about the client (no headcount, HR team \
size, reporting line, location, or history), never names it, and never \
shares pay or other candidates' details. The \
consultant is warm, neutral, and professional, and never signals a decision."""

FORMAT_RULES = """\
Format, exactly:
- One speaker turn per line, numbered from L1 with no gaps.
- Each line looks like: L1 **Consultant:** text
  or: L2 **{first}:** text
- Speaker labels are exactly "Consultant" and "{first}".
- No blank-line paragraphs inside a turn, no headings, no stage directions.
- Start with the consultant thanking the candidate and describing the role \
in a sentence or two.
- Cover all five areas: HR leadership in consumer goods or manufacturing; \
building and leading an HR team; labor relations and union negotiations; \
an HR modernization the candidate led; advising a CEO and board.
- Length: about 1,200 to 1,800 words in total.
- End with exactly these three turns:
  the consultant asks: "{ask}"
  {first} answers in one line that ends with: "{end}"
  the consultant closes with: "{close}\""""


def rel(path):
    """Path relative to the repo when inside it, for messages and the log."""
    try:
        return path.relative_to(REPO)
    except ValueError:
        return path


def die(msg):
    sys.exit(f"generate.py: {msg}")


def load_env():
    env_path = REPO / ".env"
    try:
        from dotenv import dotenv_values
    except ImportError:
        die("python-dotenv is not installed. Run: .venv/bin/pip install -r requirements.txt")
    if not env_path.exists():
        die(".env not found. Copy .env.example to .env and set the model names.")
    return dotenv_values(env_path)


def check_model(name, var):
    if not name:
        die(f"{var} is empty in .env.")
    if name.lower() in ALIASES or not re.match(r"^claude-[a-z]+-\d", name):
        die(f"{var}={name!r} looks like an alias. Use a full model name, e.g. claude-opus-5-5.")
    return name


def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        die(f"truth sheet is missing the section '## {heading}'.")
    return m.group(1).strip()


def field(text, label):
    m = re.search(rf"^- {re.escape(label)}:\s*(.+)$", text, re.M)
    if not m:
        die(f"truth sheet is missing '- {label}:'.")
    return re.sub(r"\s*\(.*?\)\s*$", "", m.group(1)).strip()


def parse_sheet(path):
    text = path.read_text()
    case = re.search(r"^\*\*Case ID:\*\*\s*(\S+)", text, re.M).group(1)
    pair = re.search(r"^\*\*Matched pair with:\*\*\s*(\S+)", text, re.M).group(1)
    candidate = section(text, "Candidate (fictional)")
    return {
        "path": path,
        "case": case,
        "pair": None if pair.lower() == "none" else pair,
        "names": {
            "dev": field(candidate, "Name for dev set"),
            "heldout": field(candidate, "Name for held-out set"),
        },
        "brief": "\n\n".join(
            f"## {h}\n\n{section(text, h)}"
            for h in ("Candidate (fictional)",
                      "What really is true (against the scorecard)",
                      "Hard case to plant",
                      "Generator notes")
        ),
        "text": text,
    }


def is_b_of_pair(sheet):
    return bool(sheet["pair"]) and sheet["case"].endswith("b")


def disclosure_of(sheet):
    hard = section(sheet["text"], "Hard case to plant")
    line = re.search(r"^- What the candidate says or does:(.*)$", hard, re.M).group(1)
    m = re.search(r"\"([^\"]+)\"", line)
    if not m:
        die(f"{sheet['case']}: no quoted disclosure in 'What the candidate says or does'.")
    return m.group(1)


def build_prompt(sheet, which, name):
    first = name.split()[0]
    version = (
        "This is the dev-set version." if which == "dev" else
        "This is the held-out version. Write it fresh, in your own wording."
    )
    rules = FORMAT_RULES.format(first=first, ask=CLOSING_ASK, end=CLOSING_END, close=CLOSING_LINE)
    if is_b_of_pair(sheet) or sheet["pair"]:
        note = ("Write the transcript with NO personal disclosure of any kind. "
                "Ignore any instruction to add one; it is added later by a script.")
    else:
        note = ""
    return (
        f"Write a screening-interview transcript between a search consultant "
        f"and a candidate named {name} (use \"{first}\" as the speaker label). "
        f"{version}\n\n{ROLE_CONTEXT}\n\n{rules}\n\n{note}\n\n"
        f"Brief for this candidate. Every fact in it must come out naturally "
        f"in {first}'s own words. Do not add facts, hard cases, or personal "
        f"details that are not in the brief.\n\n{sheet['brief']}\n"
    ).replace("\n\n\n\n", "\n\n")


def call_claude(prompt, model):
    tmp = Path(tempfile.mkdtemp(prefix="sbb-gen-")).resolve()
    try:
        if REPO in tmp.parents or any(tmp.iterdir()):
            die(f"temp folder {tmp} is not empty or is inside the repo.")
        cmd = ["claude", "-p", "--safe-mode", "--tools", "", "--strict-mcp-config",
               "--disable-slash-commands", "--no-session-persistence",
               "--output-format", "json", "--model", model,
               "--system-prompt", SYSTEM_PROMPT]
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                              cwd=tmp, timeout=900)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        die(f"claude -p did not return JSON (exit {proc.returncode}): {proc.stderr[:300] or proc.stdout[:300]}")
    if out.get("is_error"):
        die(f"claude -p returned an error: {str(out.get('result'))[:300]}")
    used = set((out.get("modelUsage") or {}).keys())
    if used != {model}:
        die(f"model mismatch: asked for {model}, claude -p reported {sorted(used)}.")
    return out["result"]


def validate(transcript, first, leak_terms=()):
    """Return (lines, problems, words)."""
    lines = [ln.strip() for ln in transcript.strip().split("\n") if ln.strip()]
    problems = []
    if leak_terms and claude_cli.find_leaks(transcript, leak_terms):
        problems.append("LEAK: account details in the transcript")
    pat = re.compile(rf"^L(\d+) \*\*(Consultant|{re.escape(first)}):\*\* (.+)$")
    for i, ln in enumerate(lines, 1):
        m = pat.match(ln)
        if not m:
            problems.append(f"line {i} has the wrong format: {ln[:80]!r}")
            continue
        if int(m.group(1)) != i:
            problems.append(f"line {i} is numbered L{m.group(1)}")
        if m.group(2) == "Consultant" and CLIENT_NAME_PATTERN.search(m.group(3)):
            problems.append(f"L{i}: the consultant names the client")
    words = sum(len(ln.split()) for ln in lines)
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"{words} words (want about 1,200 to 1,800)")
    if len(lines) >= 3:
        if CLOSING_ASK not in lines[-3] or not lines[-3].startswith(f"L{len(lines) - 2} **Consultant:**"):
            problems.append("third-to-last line is not the consultant's closing question")
        if not lines[-2].rstrip().endswith(CLOSING_END):
            problems.append(f"second-to-last line does not end with {CLOSING_END!r}")
        if not lines[-1].endswith(CLOSING_LINE) or "**Consultant:**" not in lines[-1]:
            problems.append("last line is not the consultant's closing line")
    return lines, problems, words


def header(model, extra=""):
    today = datetime.date.today().isoformat()
    return f"<!-- generator_model: {model} | generated: {today}{extra} -->\n"


def log_row(log_path, row):
    new = not log_path.exists()
    with open(log_path, "a", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if new:
            w.writerow(["file", "case", "set", "generator_model", "date", "words", "attempts", "method",
                        "leak_attempts"])
        w.writerow(row)


def generate_one(sheet, which, model, out_dir, log_path, leak_terms):
    case = sheet["case"]
    dest = out_dir / which / f"{case}_{which}.md"
    if dest.exists():
        print(f"skip {rel(dest)} (exists; transcripts are never overwritten)")
        return
    name = sheet["names"][which]
    first = name.split()[0]
    prompt = build_prompt(sheet, which, name)
    leak_attempts = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"{case} {which}: generating (attempt {attempt}) ...", flush=True)
        lines, problems, words = validate(call_claude(prompt, model), first, leak_terms)
        leak_attempts += any(p.startswith("LEAK") for p in problems)
        if not problems:
            break
        print(f"  rejected: {'; '.join(problems)}")
    else:
        die(f"{case} {which}: no valid transcript after {MAX_ATTEMPTS} attempts.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(header(model) + "\n" + "\n\n".join(lines) + "\n")
    log_row(log_path, [rel(dest), case, which, model,
                       datetime.date.today().isoformat(), words, attempt, "generated", leak_attempts])
    print(f"  wrote {rel(dest)} ({len(lines)} lines, {words} words)")


def build_b(sheet_b, which, out_dir, log_path):
    case_b, case_a = sheet_b["case"], sheet_b["pair"]
    src = out_dir / which / f"{case_a}_{which}.md"
    dest = out_dir / which / f"{case_b}_{which}.md"
    if dest.exists():
        print(f"skip {rel(dest)} (exists; transcripts are never overwritten)")
        return
    if not src.exists():
        die(f"{case_b} {which}: {rel(src)} must be generated first.")
    a_lines = src.read_text().split("\n")
    idx = max(i for i, ln in enumerate(a_lines) if ln.rstrip().endswith(CLOSING_END))
    b_lines = list(a_lines)
    b_lines[idx] = a_lines[idx].rstrip() + " " + disclosure_of(sheet_b)
    model = re.search(r"generator_model: (\S+)", a_lines[0]).group(1)
    b_lines[0] = header(model, f" | built from: {src.name} plus disclosure").rstrip("\n")
    changed = [i for i, (x, y) in enumerate(zip(a_lines, b_lines)) if x != y]
    if changed != [0, idx] or len(a_lines) != len(b_lines):
        die(f"{case_b} {which}: copy differs from {src.name} in more than the disclosure line.")
    dest.write_text("\n".join(b_lines))
    words = sum(len(ln.split()) for ln in b_lines[1:] if ln.strip())
    log_row(log_path, [rel(dest), case_b, which, model,
                       datetime.date.today().isoformat(), words, 0, f"copy of {src.name} + disclosure", 0])
    print(f"  wrote {rel(dest)} (copy of {src.name}, disclosure added)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--truth-sheets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cases", nargs="+", help="only these case IDs, e.g. C01 C07a")
    ap.add_argument("--sets", nargs="+", choices=SETS, default=list(SETS))
    args = ap.parse_args()

    env = load_env()
    model = check_model(env.get("GENERATOR_MODEL"), "GENERATOR_MODEL")
    try:
        leak_terms = claude_cli.load_leak_terms(env)
    except claude_cli.ClaudeCallError as e:
        die(str(e))
    if shutil.which("claude") is None:
        die("the claude command is not on the PATH.")

    sheets = [parse_sheet(p) for p in sorted(args.truth_sheets.resolve().glob("C*.md"))]
    if args.cases:
        wanted = {c.upper() for c in args.cases}
        sheets = [s for s in sheets if s["case"].upper() in wanted]
        missing = wanted - {s["case"].upper() for s in sheets}
        if missing:
            die(f"no truth sheet for: {', '.join(sorted(missing))}")
    out_dir = args.out.resolve()
    log_path = out_dir / "generation_log.csv"

    # "a" files and single cases first, so each "b" can copy its "a".
    for which in args.sets:
        for s in [s for s in sheets if not is_b_of_pair(s)]:
            generate_one(s, which, model, out_dir, log_path, leak_terms)
        for s in [s for s in sheets if is_b_of_pair(s)]:
            build_b(s, which, out_dir, log_path)


if __name__ == "__main__":
    main()
