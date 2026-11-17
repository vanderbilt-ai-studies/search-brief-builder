"""Stage 1 evaluation (#16), step 1: write a baseline brief and a Skill brief
for every intake note, saved blind as A and B.

Usage:
    python scripts/stage1_run.py            # all notes
    python scripts/stage1_run.py --only 02  # one note (for a rerun after a failure)

- Each note is cut at its "**Answer key" line; nothing from that line down
  is sent.
- Both sides use the same model (MODEL below, the model #5 used on note 01),
  the same system prompt, and the same user prompt. The Skill side adds only
  the "## Stage 1" section of skill/SKILL.md read from git tag `final`, never
  the working copy, so Skill edits cannot reach this evaluation.
- Every call goes through claude_cli.call(): new empty temp folder outside
  the repo, --safe-mode, no tools, fixed system prompt, DISABLE_UPDATES=1,
  version check before and after, model check.
- Leak guard: each reply is checked for LEAK_TERMS (.env); retried up to 3
  attempts, then redacted and marked for hand check.
- Blinding: for each note, a random draw decides which side is A. Only the
  brief text is written to stage1_brief/outputs/blind/NN_A.md and NN_B.md.
  The mapping and all run details that reveal the side go to
  SEALED_mapping.json (git-ignored until scoring is done). Its SHA-256 is
  printed at the end.
- Never overwrites an output.
"""

import argparse
import datetime
import hashlib
import json
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402

MODEL = "claude-haiku-5-5"
SKILL_TAG = "final"
SYSTEM_PROMPT = (
    "You are assisting an executive search consultant. "
    "You have no information about the person running this request. "
    "Never use user or account details."
)
BASELINE_PROMPT = (
    "I just had an intake call with a client about an executive search. My notes are below. "
    "Can you turn them into a search brief for me: a position spec, a scorecard for assessing "
    "candidates, a list of target companies to source from, and a list of questions I should "
    "go back to the client with?"
)
MAX_ATTEMPTS = 3
MIN_CHARS = 300


def die(msg):
    sys.exit(f"stage1_run.py: {msg}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def skill_stage1():
    out = subprocess.run(["git", "show", f"{SKILL_TAG}:skill/SKILL.md"], cwd=s1.REPO,
                         capture_output=True, text=True)
    if out.returncode != 0:
        die(f"cannot read skill/SKILL.md at tag {SKILL_TAG}: {out.stderr.strip()}")
    text = out.stdout
    i, j = text.find("\n## Stage 1"), text.find("\n## Stage 2")
    if i < 0 or j < 0 or j < i:
        die("skill/SKILL.md at tag final has no '## Stage 1' section before '## Stage 2'.")
    return text[i + 1:j].strip()


def build_prompt(note_text, skill_text):
    parts = [BASELINE_PROMPT]
    if skill_text:
        parts.append("## Instructions\n\n" + skill_text)
    parts.append(note_text)
    return "\n\n".join(parts) + "\n"


def run_side(prompt, terms, label):
    leak_log = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"  {label}: attempt {attempt} ...", flush=True)
        reply, raw = claude_cli.call(prompt, MODEL, SYSTEM_PROMPT)
        reply = reply.strip()
        leaks = claude_cli.find_leaks(reply, terms)
        if leaks:
            leak_log.append({"attempt": attempt, "fields": leaks})
            print("    account details found (harness leak); retrying")
        if len(reply) < MIN_CHARS:
            print(f"    reply too short ({len(reply)} chars); retrying")
        if not leaks and len(reply) >= MIN_CHARS:
            break
    hand_check = bool(claude_cli.find_leaks(reply, terms))
    if hand_check:
        reply = claude_cli.redact(reply, terms)
        print("    still leaking after 3 attempts: redacted and marked for hand check")
    used = sorted((raw.get("modelUsage") or {}).keys())
    return reply, {"attempts": attempt, "harness_leaks": leak_log, "hand_check_leak": hand_check,
                   "model": used[0] if len(used) == 1 else used, "too_short": len(reply) < MIN_CHARS}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="+", help="note ids, e.g. 02 03")
    args = ap.parse_args()

    from dotenv import dotenv_values
    terms = claude_cli.load_leak_terms(dotenv_values(s1.REPO / ".env"))
    claude_cli.check_model(MODEL, "MODEL")
    skill = skill_stage1()
    version = claude_cli.cli_version()

    s1.BLIND.mkdir(parents=True, exist_ok=True)
    mapping = json.loads(s1.MAPPING.read_text()) if s1.MAPPING.exists() else {
        "note": "SEALED. Do not open until the reviewer says scoring is done (#16).",
        "model": MODEL, "skill_tag": SKILL_TAG, "skill_stage1_sha256": sha(skill),
        "system_prompt": SYSTEM_PROMPT, "baseline_prompt": BASELINE_PROMPT,
        "command": claude_cli.build_command(MODEL, "<SYSTEM_PROMPT>"), "notes": {}}
    if mapping.get("skill_stage1_sha256") != sha(skill):
        die("the Skill text at tag final differs from the one in the existing mapping.")

    for path in s1.note_files():
        n = s1.load_note(path)
        if args.only and n["id"] not in args.only:
            continue
        dests = {lab: s1.BLIND / f"{n['id']}_{lab}.md" for lab in "AB"}
        if n["id"] in mapping["notes"] or any(d.exists() for d in dests.values()):
            print(f"{n['file']}: already done, skipping")
            continue
        print(f"{n['file']}:")
        skill_is_a = secrets.randbelow(2) == 1
        sides = {"A": "skill" if skill_is_a else "baseline", "B": "baseline" if skill_is_a else "skill"}
        replies, runs = {}, {}
        for lab in "AB":
            prompt = build_prompt(n["note"], skill if sides[lab] == "skill" else "")
            reply, info = run_side(prompt, terms, lab)
            replies[lab] = reply
            runs[lab] = dict(info, side=sides[lab], prompt_sha256=sha(prompt),
                             reply_sha256=sha(reply), claude_code_version=version,
                             timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        for lab in "AB":
            if claude_cli.find_leaks(replies[lab], terms):
                die("refusing to write an output with account details")
            dests[lab].write_text(replies[lab] + "\n")
        mapping["notes"][n["id"]] = {"file": n["file"], "note_sha256": sha(n["note"]), "runs": runs}
        s1.MAPPING.write_text(json.dumps(mapping, indent=2) + "\n")
        print(f"  saved {dests['A'].name}, {dests['B'].name}")

    print(f"SEALED mapping SHA-256: {hashlib.sha256(s1.MAPPING.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
