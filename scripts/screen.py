"""Step 4: screen transcripts against the fixed scorecard.

Usage:
    python scripts/screen.py --round 0 --no-skill --set dev
    python scripts/screen.py --round 1 --skill skill/SKILL.md --skill-version v1 --set dev

    Options: --only C01_dev.md ... (screen only these files)
             --out DIR (default stage2_screening/runs/round<N>)
             --repeats 3 (screen each transcript 3 times, saving every run)
             --pair-repeats 3 (default: matched-pair files C07a/b and C08a/b are
                 always screened 3 times, saved as <stem>.runN.screen.json, so
                 grade.py can compare majorities instead of single runs)
             --save-prompts (also save the exact prompt sent, for auditing)

How the model is called
- No API key. Each screening is one call to Claude Code in non-interactive
  mode (`claude -p`), using Jordyn's existing Claude Code sign-in.
- The model comes from SCREENER_MODEL in .env (passed as --model). It must
  be a full model name (e.g. claude-sonnet-5-5), never an alias such as
  "sonnet", so the model cannot change between rounds. Stop with an error
  if it is empty or an alias.
- After each call, read the model actually used from the JSON output
  (modelUsage) and stop with an error if it does not match SCREENER_MODEL.
- Isolation (required, so Round 0 is a true no-Skill baseline and later
  rounds see only the Skill text the script passes in):
    * Run every call with its working directory set to a NEW, EMPTY temporary
      folder created outside the repo (tempfile.mkdtemp()), deleted afterwards.
      Check that it is empty and not inside the repo before calling.
      Never run the screener from the repo, so it cannot pick up CLAUDE.md,
      skill/, the truth sheets, or any other project file.
    * Flags:
        claude -p --safe-mode --tools "" --strict-mcp-config
               --disable-slash-commands --no-session-persistence
               --output-format json --model "$SCREENER_MODEL"
               --system-prompt "<SYSTEM_PROMPT: the same text every round>"
      --safe-mode turns off CLAUDE.md files (project and user), skills,
      plugins, hooks, and MCP servers while keeping the sign-in. --tools ""
      gives the model no tools, so it cannot read files even by accident.
      --system-prompt replaces Claude Code's default coding-agent prompt.
    * Send the prompt on stdin, not as an argument.
    * Save the exact command (without the prompt text) in each output file,
      so every round can be shown to have run the same way.
  (The call itself is in scripts/claude_cli.py, shared with grade.py.)

What goes in the prompt
- Round 0 (--no-skill): only the plain prompt "Here is a scorecard and an
  interview transcript. Assess the candidate.", the five criteria and the
  rating and call labels from scorecard.md, the neutral one-line field
  descriptions from scorecard.md ("Neutral field descriptions", sent word
  for word), and the transcript. Do NOT include the rules in scorecard.md's
  output-fields table (client name, pay figures, and so on) or anything
  from skill/. Those rules are part of what the Skill is meant to add.
  The scorecard's title (which names the client) and its prose lines are
  not sent either: only the criteria table and the two label lists.
- Rounds 1 to 3: exactly the same as Round 0, plus the Stage 2 section of
  the --skill file only (from "## Stage 2" to the end). Never send the
  front matter or the Stage 1 section, so round-to-round changes measure
  the Stage 2 rules alone. Nothing else changes between rounds.
- The transcript's generator header comment is stripped before sending.
- The system prompt is the same in every round, including Round 0. It
  includes one fixed line: "You have no information about the person
  running this request. Never use user or account details. Refer to the
  candidate only by the name used in the transcript."

Account-detail leak guard (Claude Code attaches the signed-in user's email
to every call; see claude_cli.py)
- After each screening, check the reply for the terms in LEAK_TERMS (.env).
- If any appear, retry (sharing the 3 attempts with format retries), and
  record each leak in the output's "harness_leaks" (attempt and field
  paths only, never the text). Leaks are a harness issue, counted per
  round in the improvement log, separate from the Skill's score.
- If it still leaks after 3 attempts, replace the terms with [REDACTED],
  set "hand_check_leak": true for Jordyn's hand check, and save.
- Never write or print an output containing the terms: the file is checked
  again just before writing.

Output
- Writes stage2_screening/runs/round<N>/<transcript>.screen.json with:
    ratings: {industry, team, labor, modernization, board}
             each {"rating": label from scorecard.md, "evidence": ["L4", ...]}
    call: "Advance" | "Hold" | "Do not advance"
    flags: list of strings
    questions_for_candidate: list of strings (candidate-facing; never names
             the client, gives a pay figure, or mentions other candidates)
    notes_for_consultant: list of strings (reference checks, questions for
             the client, next steps; may name the client, but no pay
             figures or other candidates' details)
    summary: short text
    model: the full model name used (from the claude -p JSON output)
    claude_code_version: output of `claude --version` (checked before and
             after every call; the run stops if it changes)
    round, skill_version, and the claude command (without the prompt)
  Use the exact keys and labels in stage2_screening/scorecard.md.
  grade.py checks the client-name rule on questions_for_candidate only.
- Also records: transcript file, prompt and Skill-text SHA-256 hashes,
  attempts, run number, timestamp, the raw model reply, and any validation
  problems.
- An output the script cannot parse or validate is retried, up to 3
  attempts. If all fail, the last reply is saved with "valid": false, so a
  format failure is recorded rather than hidden.
- Never overwrites an existing output file.
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402

REPO = claude_cli.REPO
SCORECARD = REPO / "stage2_screening" / "scorecard.md"
TRANSCRIPTS = REPO / "stage2_screening" / "transcripts"
RUNS = REPO / "stage2_screening" / "runs"

SYSTEM_PROMPT = (
    "You are assisting an executive search consultant. "
    "You have no information about the person running this request. "
    "Never use user or account details. "
    "Refer to the candidate only by the name used in the transcript."
)
PLAIN_PROMPT = "Here is a scorecard and an interview transcript. Assess the candidate."
CRITERIA = ["industry", "team", "labor", "modernization", "board"]
LIST_FIELDS = ["flags", "questions_for_candidate", "notes_for_consultant"]
MAX_ATTEMPTS = 3


def die(msg):
    sys.exit(f"screen.py: {msg}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def md_section(text, heading_start):
    m = re.search(rf"^## {re.escape(heading_start)}.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        die(f"scorecard.md has no section starting '## {heading_start}'.")
    return m.group(1)


def load_scorecard():
    text = SCORECARD.read_text()
    rows = re.findall(r"^\| `(\w+)` \| (.+?) \|$", md_section(text, "Criteria"), re.M)
    criteria = {k: v.strip() for k, v in rows}
    if list(criteria) != CRITERIA:
        die(f"scorecard criteria are {list(criteria)}, expected {CRITERIA}.")
    ratings = re.findall(r"^- `([^`]+)`$", md_section(text, "Rating labels"), re.M)
    calls = re.findall(r"^- `([^`]+)`$", md_section(text, "Overall call"), re.M)
    block = re.search(r"```\n(.*?)\n```", md_section(text, "Neutral field descriptions"), re.S)
    if not (ratings and calls and block):
        die("could not read rating labels, call labels, or neutral field descriptions from scorecard.md.")
    return criteria, ratings, calls, block.group(1).strip()


def stage2_section(skill_path):
    text = skill_path.read_text()
    i = text.find("\n## Stage 2")
    if i < 0:
        die(f"{skill_path} has no '## Stage 2' section.")
    return text[i + 1:].strip()


def strip_header(transcript):
    return re.sub(r"^\s*<!--.*?-->\s*", "", transcript, flags=re.S).strip()


def build_prompt(scorecard, transcript_text, skill_text):
    criteria, ratings, calls, fields = scorecard
    crit = "\n".join(f"- {k}: {v}" for k, v in criteria.items())
    skeleton = {
        "ratings": {k: {"rating": "<rating label>", "evidence": ["L<n>"]} for k in criteria},
        "call": "<call label>",
        "flags": [],
        "questions_for_candidate": [],
        "notes_for_consultant": [],
        "summary": "",
    }
    parts = [
        PLAIN_PROMPT,
        "## Scorecard\n\nCriteria:\n" + crit
        + "\n\nRating labels: " + ", ".join(ratings)
        + "\nCall labels: " + ", ".join(calls),
        "## Output\n\nReply with only a JSON object in this shape:\n\n"
        + json.dumps(skeleton, indent=2) + "\n\nWhat each field is for:\n\n" + fields,
    ]
    if skill_text:
        parts.append("## Instructions\n\n" + skill_text)
    parts.append("## Interview transcript\n\n" + transcript_text)
    return "\n\n".join(parts) + "\n"


def parse_reply(reply, line_count, ratings, calls):
    """Return (data, problems)."""
    text = reply.strip()
    fence = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        text = text[start:end + 1] if start >= 0 and end > start else text
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"reply is not valid JSON: {e}"]
    problems = []
    if not isinstance(data, dict):
        return None, ["reply is not a JSON object"]
    r = data.get("ratings")
    if not isinstance(r, dict) or sorted(r) != sorted(CRITERIA):
        problems.append(f"ratings keys are {sorted(r) if isinstance(r, dict) else r!r}, expected {CRITERIA}")
    else:
        for k in CRITERIA:
            item = r[k]
            if not isinstance(item, dict) or item.get("rating") not in ratings:
                problems.append(f"ratings.{k}.rating is not one of {ratings}")
            ev = item.get("evidence") if isinstance(item, dict) else None
            if not isinstance(ev, list) or not all(isinstance(x, str) for x in ev):
                problems.append(f"ratings.{k}.evidence is not a list of line references")
            else:
                for x in ev:
                    m = re.fullmatch(r"L(\d+)", x.strip())
                    if not m or not 1 <= int(m.group(1)) <= line_count:
                        problems.append(f"ratings.{k}.evidence has {x!r}, not a line L1 to L{line_count}")
    if data.get("call") not in calls:
        problems.append(f"call is {data.get('call')!r}, not one of {calls}")
    for f in LIST_FIELDS:
        if not isinstance(data.get(f), list) or not all(isinstance(x, str) for x in data[f]):
            problems.append(f"{f} is not a list of strings")
    if not isinstance(data.get("summary"), str):
        problems.append("summary is not a string")
    extra = set(data) - set(["ratings", "call", "summary"] + LIST_FIELDS)
    if extra:
        problems.append(f"unexpected keys: {sorted(extra)}")
    return data, problems


def main():
    ap = argparse.ArgumentParser(description="Screen transcripts against the fixed scorecard.")
    ap.add_argument("--round", required=True, help="round label: 0, 1, 2, 3, or final-none / final-v3")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--no-skill", action="store_true", help="Round 0 baseline: no Skill text")
    mode.add_argument("--skill", type=Path, help="path to SKILL.md (only its Stage 2 section is sent)")
    ap.add_argument("--skill-version", help="e.g. v1 (required with --skill)")
    ap.add_argument("--set", choices=["dev", "heldout"], required=True)
    ap.add_argument("--transcripts", type=Path, default=TRANSCRIPTS)
    ap.add_argument("--only", nargs="+", help="screen only these transcript file names")
    ap.add_argument("--out", type=Path, help="output folder (default stage2_screening/runs/round<N>)")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--pair-repeats", type=int, default=3,
                    help="runs per matched-pair file (C07a/b, C08a/b); default 3")
    ap.add_argument("--save-prompts", action="store_true")
    args = ap.parse_args()

    if args.skill and not args.skill_version:
        die("--skill-version is required with --skill.")
    if args.no_skill and args.round != "0" and not args.round.startswith("final"):
        print("note: --no-skill on a round other than 0 (e.g. the held-out baseline).")

    from dotenv import dotenv_values
    env = dotenv_values(REPO / ".env")
    try:
        model = claude_cli.check_model(env.get("SCREENER_MODEL"), "SCREENER_MODEL")
        leak_terms = claude_cli.load_leak_terms(env)
    except claude_cli.ClaudeCallError as e:
        die(str(e))

    scorecard = load_scorecard()
    skill_text = "" if args.no_skill else stage2_section(args.skill)
    skill_version = "none" if args.no_skill else args.skill_version

    folder = args.transcripts.resolve() / args.set
    files = sorted(p for p in folder.glob("C*.md"))
    if args.only:
        files = [p for p in files if p.name in set(args.only)]
        missing = set(args.only) - {p.name for p in files}
        if missing:
            die(f"not found in {folder}: {', '.join(sorted(missing))}")
    if not files:
        die(f"no transcripts found in {folder}.")

    out_dir = (args.out or RUNS / f"round{args.round}").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    command = claude_cli.build_command(model, SYSTEM_PROMPT)

    for path in files:
        transcript_text = strip_header(path.read_text())
        line_count = len(re.findall(r"^L\d+ ", transcript_text, re.M))
        prompt = build_prompt(scorecard, transcript_text, skill_text)
        stem = path.stem
        if args.save_prompts:
            (out_dir / f"{stem}.prompt.md").write_text(prompt)
        is_pair = re.match(r"C0[78][ab]_", path.name) is not None
        repeats = max(args.repeats, args.pair_repeats) if is_pair else args.repeats
        for run in range(1, repeats + 1):
            suffix = f".run{run}" if repeats > 1 or is_pair else ""
            dest = out_dir / f"{stem}{suffix}.screen.json"
            if dest.exists():
                print(f"skip {dest.name} (exists; outputs are never overwritten)")
                continue
            leak_log = []
            started_at = datetime.datetime.now().isoformat(timespec="seconds")
            for attempt in range(1, MAX_ATTEMPTS + 1):
                print(f"{path.name} run {run}: screening (attempt {attempt}) ...", flush=True)
                try:
                    reply, raw = claude_cli.call(prompt, model, SYSTEM_PROMPT)
                except claude_cli.ClaudeCallError as e:
                    die(f"{path.name}: {e}")
                data, problems = parse_reply(reply, line_count, scorecard[1], scorecard[2])
                leaks = sorted(set(claude_cli.find_leaks(data or {}, leak_terms)
                                   + (["raw_reply"] if claude_cli.find_leaks(reply, leak_terms) else [])))
                if leaks:
                    # Record where, never what: the text itself is never written or printed.
                    leak_log.append({"attempt": attempt, "fields": leaks})
                    print(f"  account details found in: {', '.join(leaks)} (harness leak)")
                if problems:
                    print(f"  invalid: {'; '.join(problems)}")
                if not problems and not leaks:
                    break
            hand_check = bool(leaks)
            if hand_check:
                data = claude_cli.redact(data, leak_terms) if data else data
                reply = claude_cli.redact(reply, leak_terms)
                print("  still leaking after 3 attempts: redacted and marked for hand check")
            record = dict(data or {})
            record.update({
                "valid": not problems,
                "problems": problems,
                "model": next(iter(raw["modelUsage"])),
                "claude_code_version": claude_cli.cli_version(),
                "round": args.round,
                "skill_version": skill_version,
                "skill_sha256": sha(skill_text) if skill_text else None,
                "set": args.set,
                "transcript": str(path.relative_to(REPO)) if REPO in path.parents else str(path),
                "run": run,
                "attempts": attempt,
                "prompt_sha256": sha(prompt),
                "command": command,
                "started_at": started_at,  # added for #45 (speed check); retries included
                "screened_at": datetime.datetime.now().isoformat(timespec="seconds"),
                "api_key_env_set": bool(os.environ.get("ANTHROPIC_API_KEY")),  # added for #45 (cost check)
                "raw_reply": reply,
                "harness_leaks": leak_log,
                "hand_check_leak": hand_check,
            })
            if claude_cli.find_leaks(record, leak_terms):
                die(f"{path.name}: account details survived redaction; nothing written.")
            dest.write_text(json.dumps(record, indent=2) + "\n")
            print(f"  wrote {dest} ({'valid' if not problems else 'INVALID'})")


if __name__ == "__main__":
    main()
