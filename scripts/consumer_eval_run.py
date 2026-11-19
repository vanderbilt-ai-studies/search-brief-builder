"""Consumer module test (#41), step 1: write With and Without briefs for
notes 08-10, 2 runs per side, saved blind as A and B.

Usage:
    python scripts/consumer_eval_run.py --show-prompts 08 OUT_DIR   # no model calls
    python scripts/consumer_eval_run.py                             # all 12 briefs
    python scripts/consumer_eval_run.py --only 09                   # one note (rerun after a failure)

- Notes 08, 09 and 10 only, each cut at its "**Answer key" line (nothing
  from that line down is sent).
- Without: the "## Stage 1" section of skill/SKILL.md at tag `final`.
- With: the "**Practice modules.**" line and the "## Stage 1" section at tag
  `v2-consumer.2`, then "## Practice named by the consultant: Consumer",
  "Contents of practices/consumer.md:" and that file's text at the same tag.
  Built by practice_demo.skill_texts(), the same assembly as the note 01
  demo. Read with `git show` from the tags, never the working copy.
- Same model, system prompt, user prompt, isolation (claude_cli.call) and
  leak guard as the Stage 1 evaluation (stage1_run.py).
- Blinding: each run pair (note NN, run R) gets its own random draw for
  which side is A. Only the brief text goes to
  stage1_brief/consumer_eval/blind/NN-R_A.md and NN-R_B.md. The mapping and
  all run details that reveal the side go to SEALED_mapping.json
  (git-ignored until scoring is done). It holds no names and is leak-scanned
  before it is written. Its SHA-256 is printed at the end.
- After the run: counts how many of the 12 briefs contain a phrase that
  could reveal the side (TELL_PHRASES, case-insensitive) and prints the
  total only, never file names. Outputs are not masked.
- Before any call: the scripts and notes must have no uncommitted changes,
  and notes 08-10 must match tag `consumer-notes-frozen`. The commit hash
  (HEAD) is recorded in the mapping for every run pair.
- --show-prompts writes the two prompts for one note to OUT_DIR
  (without.txt, with.txt) and prints their hashes. It calls no model and
  writes nothing in the repo.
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
from practice_demo import skill_texts  # noqa: E402
from stage1_run import BASELINE_PROMPT, MODEL, SYSTEM_PROMPT, build_prompt, run_side, sha  # noqa: E402

WITH_TAG = "v2-consumer.2"
WITHOUT_TAG = "final"
NOTE_IDS = ["08", "09", "10"]
RUNS = [1, 2]
OUT = s1.REPO / "stage1_brief" / "consumer_eval" / "blind"
MAPPING = OUT / "SEALED_mapping.json"
FROZEN_TAG = "consumer-notes-frozen"
CHECKED_PATHS = ["scripts", "stage1_brief/intake_notes"]
TELL_PHRASES = ["practice module", "consumer practice", "practices/", "consumer.md", "module"]


def die(msg):
    sys.exit(f"consumer_eval_run.py: {msg}")


def git(*args):
    out = subprocess.run(["git", *args], cwd=s1.REPO, capture_output=True, text=True)
    if out.returncode != 0:
        die(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout.strip()


def check_commit():
    """Return HEAD; stop if scripts or notes have uncommitted changes or notes moved since the freeze."""
    dirty = git("status", "--porcelain", "--", *CHECKED_PATHS)
    if dirty:
        die(f"uncommitted changes in {CHECKED_PATHS}; commit first:\n{dirty}")
    files = [f"stage1_brief/intake_notes/{p.name}" for p in s1.note_files() if s1.note_id(p) in NOTE_IDS]
    if git("diff", "--name-only", FROZEN_TAG, "HEAD", "--", *files):
        die(f"notes {NOTE_IDS} differ from tag {FROZEN_TAG}")
    return git("rev-parse", "HEAD")


def load_notes():
    notes = {s1.note_id(p): s1.load_note(p) for p in s1.note_files() if s1.note_id(p) in NOTE_IDS}
    if sorted(notes) != NOTE_IDS:
        die(f"expected notes {NOTE_IDS}, found {sorted(notes)}")
    for n in notes.values():
        if s1.KEY_MARKER in n["note"]:
            die(f"{n['file']}: answer key marker found in the text to be sent")
    return notes


def sides():
    t = skill_texts(WITH_TAG)
    return {"without": t["without_consumer"], "with": t["with_consumer"]}


def show_prompts(note_id, out_dir):
    n = load_notes()[note_id]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for side, skill in sides().items():
        prompt = build_prompt(n["note"], skill)
        dest = out_dir / f"{side}.txt"
        dest.write_text(prompt)
        print(f"{side}: {dest}  prompt_sha256={sha(prompt)}  skill_sha256={sha(skill)}  "
              f"{len(prompt.split())} words")
    print(f"note {note_id} (as sent) sha256={sha(n['note'])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="+", choices=NOTE_IDS)
    ap.add_argument("--show-prompts", nargs=2, metavar=("NOTE", "OUT_DIR"))
    args = ap.parse_args()
    if args.show_prompts:
        if args.show_prompts[0] not in NOTE_IDS:
            die(f"--show-prompts note must be one of {NOTE_IDS}")
        return show_prompts(*args.show_prompts)

    from dotenv import dotenv_values
    terms = claude_cli.load_leak_terms(dotenv_values(s1.REPO / ".env"))
    claude_cli.check_model(MODEL, "MODEL")
    commit = check_commit()
    print(f"commit {commit}")
    notes = load_notes()
    skills = sides()
    version = claude_cli.cli_version()

    OUT.mkdir(parents=True, exist_ok=True)
    mapping = json.loads(MAPPING.read_text()) if MAPPING.exists() else {
        "note": "SEALED. Do not open until the reviewer says scoring is done (#41).",
        "model": MODEL, "with_tag": WITH_TAG, "without_tag": WITHOUT_TAG,
        "skill_sha256": {s: sha(t) for s, t in skills.items()},
        "system_prompt": SYSTEM_PROMPT, "baseline_prompt": BASELINE_PROMPT,
        "command": claude_cli.build_command(MODEL, "<SYSTEM_PROMPT>"), "pairs": {}}
    if mapping.get("skill_sha256") != {s: sha(t) for s, t in skills.items()}:
        die("the Skill text differs from the one in the existing mapping.")

    for nid in NOTE_IDS:
        if args.only and nid not in args.only:
            continue
        n = notes[nid]
        for r in RUNS:
            pair = f"{nid}-{r}"
            dests = {lab: OUT / f"{pair}_{lab}.md" for lab in "AB"}
            if pair in mapping["pairs"] or any(d.exists() for d in dests.values()):
                print(f"{pair}: already done, skipping")
                continue
            print(f"{pair} ({n['file']}, run {r}):")
            with_is_a = secrets.randbelow(2) == 1
            side_of = {"A": "with" if with_is_a else "without", "B": "without" if with_is_a else "with"}
            replies, runs = {}, {}
            for lab in "AB":
                prompt = build_prompt(n["note"], skills[side_of[lab]])
                reply, info = run_side(prompt, terms, lab)
                replies[lab] = reply
                runs[lab] = dict(info, side=side_of[lab], prompt_sha256=sha(prompt),
                                 reply_sha256=sha(reply), claude_code_version=version,
                                 timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
            for lab in "AB":
                if claude_cli.find_leaks(replies[lab], terms):
                    die("refusing to write an output with account details")
                dests[lab].write_text(replies[lab] + "\n")
            mapping["pairs"][pair] = {"file": n["file"], "run": r, "note_sha256": sha(n["note"]),
                                     "commit": commit, "runs": runs}
            if claude_cli.find_leaks(mapping, terms):
                die("refusing to write a mapping with account details")
            MAPPING.write_text(json.dumps(mapping, indent=2) + "\n")
            print(f"  saved {dests['A'].name}, {dests['B'].name}")

    briefs = [p for p in OUT.glob("*.md")]
    tells = sum(1 for p in briefs if any(ph in p.read_text().lower() for ph in TELL_PHRASES))
    print(f"side-tell scan: {tells} of {len(briefs)} briefs contain a listed phrase (total only)")
    print(f"commit {commit}")
    print(f"SEALED mapping SHA-256: {hashlib.sha256(MAPPING.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
