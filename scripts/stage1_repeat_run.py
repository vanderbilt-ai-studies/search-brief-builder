"""Repeat runs (#45), Stage 1, step 1: 2 more runs of every intake note
(01-07), baseline and Skill, in the original #16 setup, saved blind as A and B.

Usage:
    python scripts/stage1_repeat_run.py --check    # prompt hash check only, no model calls
    python scripts/stage1_repeat_run.py            # all 28 briefs
    python scripts/stage1_repeat_run.py --only 03  # one note (rerun after a failure)

- Same setup as #16 (scripts/stage1_run.py): claude-haiku-5-5, the fixed
  system prompt, the baseline prompt, the "## Stage 1" section of
  skill/SKILL.md at tag `final`, claude_cli.call() isolation, and the leak
  guard with up to 3 attempts. The original run is run 1; these are runs 2
  and 3.
- Before any call: notes 01-07 must match tag stage1-notes-frozen, the Skill
  section must hash to the value recorded in the #16 mapping, and every
  prompt must hash to the #16 prompt for that note and side. --check does
  only this.
- Blinding: for each note and run, a random draw decides which side is A.
  Only the brief goes to stage1_brief/repeat_runs/blind/NN-R_A.md and
  NN-R_B.md. Sides and run details go to SEALED_mapping.json (git-ignored
  until review is done); its SHA-256 is printed at the end. Progress lines
  print only blind labels, never sides.
- Speed and cost (#45): each brief records started_at (before the first
  attempt) and ended_at (after the last), and whether ANTHROPIC_API_KEY was
  set.
- Never overwrites an output.
"""

import argparse
import datetime
import hashlib
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402
import stage1_run as r1  # noqa: E402

NOTE_IDS = ["01", "02", "03", "04", "05", "06", "07"]
RUNS = [2, 3]
OUT = s1.REPO / "stage1_brief" / "repeat_runs" / "blind"
MAPPING = OUT / "SEALED_mapping.json"
FROZEN_TAG = "stage1-notes-frozen"
TELL_PHRASES = ["## instructions", "skill", "instructions"]


def die(msg):
    sys.exit(f"stage1_repeat_run.py: {msg}")


def git(*args):
    out = subprocess.run(["git", *args], cwd=s1.REPO, capture_output=True, text=True)
    if out.returncode != 0:
        die(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout.strip()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def setup_and_check():
    """Load notes and prompts; stop unless everything matches #16."""
    notes = {s1.note_id(p): s1.load_note(p) for p in s1.note_files() if s1.note_id(p) in NOTE_IDS}
    if sorted(notes) != NOTE_IDS:
        die(f"expected notes {NOTE_IDS}, found {sorted(notes)}")
    files = [f"stage1_brief/intake_notes/{n['file']}" for n in notes.values()]
    if git("diff", "--name-only", FROZEN_TAG, "HEAD", "--", *files):
        die(f"notes differ from tag {FROZEN_TAG}")
    orig = json.loads(s1.MAPPING.read_text())
    skill = r1.skill_stage1()
    if r1.sha(skill) != orig["skill_stage1_sha256"]:
        die("the Stage 1 section at tag final differs from the one #16 used")
    prompts = {}
    for nid, n in notes.items():
        recorded = {r["side"]: r["prompt_sha256"] for r in orig["notes"][nid]["runs"].values()}
        prompts[nid] = {"baseline": r1.build_prompt(n["note"], ""), "skill": r1.build_prompt(n["note"], skill)}
        for side, p in prompts[nid].items():
            if r1.sha(p) != recorded[side]:
                die(f"note {nid}: the {side} prompt differs from #16")
    return notes, prompts, skill


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="+", choices=NOTE_IDS)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    notes, prompts, skill = setup_and_check()
    print(f"prompt check: all {2 * len(notes)} prompts match #16 (SHA-256); Skill section matches")
    if args.check:
        return

    from dotenv import dotenv_values
    terms = claude_cli.load_leak_terms(dotenv_values(s1.REPO / ".env"))
    claude_cli.check_model(r1.MODEL, "MODEL")
    if git("status", "--porcelain", "--", "scripts"):
        die("uncommitted changes in scripts/; commit first")
    commit = git("rev-parse", "HEAD")
    print(f"commit {commit}")
    version = claude_cli.cli_version()
    OUT.mkdir(parents=True, exist_ok=True)
    mapping = json.loads(MAPPING.read_text()) if MAPPING.exists() else {
        "note": "SEALED. Do not open until the reviewer says review is done (#45).",
        "model": r1.MODEL, "skill_tag": r1.SKILL_TAG, "skill_stage1_sha256": r1.sha(skill),
        "system_prompt": r1.SYSTEM_PROMPT, "baseline_prompt": r1.BASELINE_PROMPT,
        "command": claude_cli.build_command(r1.MODEL, "<SYSTEM_PROMPT>"), "pairs": {}}

    for nid in NOTE_IDS:
        if args.only and nid not in args.only:
            continue
        for r in RUNS:
            pair = f"{nid}-{r}"
            dests = {lab: OUT / f"{pair}_{lab}.md" for lab in "AB"}
            if pair in mapping["pairs"] or any(d.exists() for d in dests.values()):
                print(f"{pair}: already done, skipping")
                continue
            print(f"{pair}:")
            skill_is_a = secrets.randbelow(2) == 1
            side_of = {"A": "skill" if skill_is_a else "baseline", "B": "baseline" if skill_is_a else "skill"}
            replies, runs = {}, {}
            for lab in "AB":
                p = prompts[nid][side_of[lab]]
                started = now()
                reply, info = r1.run_side(p, terms, lab)
                ended = now()
                replies[lab] = reply
                runs[lab] = dict(info, side=side_of[lab], prompt_sha256=r1.sha(p), reply_sha256=r1.sha(reply),
                                 claude_code_version=version, started_at=started, ended_at=ended,
                                 api_key_env_set=bool(os.environ.get("ANTHROPIC_API_KEY")))
            for lab in "AB":
                if claude_cli.find_leaks(replies[lab], terms):
                    die("refusing to write an output with account details")
                dests[lab].write_text(replies[lab] + "\n")
            mapping["pairs"][pair] = {"file": notes[nid]["file"], "run": r, "note_sha256": r1.sha(notes[nid]["note"]),
                                      "commit": commit, "runs": runs}
            if claude_cli.find_leaks(mapping, terms):
                die("refusing to write a mapping with account details")
            MAPPING.write_text(json.dumps(mapping, indent=2) + "\n")
            print(f"  saved {dests['A'].name}, {dests['B'].name}")

    briefs = sorted(OUT.glob("*.md"))
    tells = sum(1 for p in briefs if any(ph in p.read_text().lower() for ph in TELL_PHRASES))
    print(f"side-tell scan: {tells} of {len(briefs)} briefs contain a listed phrase (total only)")
    print(f"commit {commit}")
    print(f"SEALED mapping SHA-256: {hashlib.sha256(MAPPING.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
