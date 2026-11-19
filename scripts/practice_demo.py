"""Practice-module demo (#39): run one intake note with and without the
Consumer practice file and save both briefs for a side-by-side read.

Usage:
    python scripts/practice_demo.py                                    # both sides, v2-consumer
    python scripts/practice_demo.py --with-tag v2-consumer.1 --only with

DEMO, NOT AN EVALUATION. Note 01 was used to build the Skill, each side runs
once, nothing is scored or blinded, and the Consumer file names patterns
planted in note 01.

- Without: the "## Stage 1" section of skill/SKILL.md at tag `final`, the
  same text the Stage 1 evaluation used (#16).
- With: the practice-module instruction and the "## Stage 1" section at tag
  `v2-consumer`, a line saying the consultant named the Consumer practice,
  and the text of skill/practices/consumer.md at the same tag. The runs have
  no tools, so the file's text is put in the prompt in place of reading it.
- Both sides: same model, system prompt and user prompt as stage1_run.py,
  isolated calls through claude_cli.call(), answer key removed, leak guard.
- --with-tag picks the tag for the "with" side. Any tag other than
  v2-consumer saves with the tag in the file name (with_consumer_TAG.md,
  run_info_TAG.json), next to the first run.
- Never overwrites an output.
"""

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402
from stage1_run import BASELINE_PROMPT, MODEL, SYSTEM_PROMPT, build_prompt, run_side, sha  # noqa: E402

NOTE_ID = "01"
OUT = s1.REPO / "demos" / "consumer_note01"
INSTRUCTION_START = "**Practice modules.**"


def die(msg):
    sys.exit(f"practice_demo.py: {msg}")


def show(tag, path):
    out = subprocess.run(["git", "show", f"{tag}:{path}"], cwd=s1.REPO, capture_output=True, text=True)
    if out.returncode != 0:
        die(f"cannot read {path} at tag {tag}: {out.stderr.strip()}")
    return out.stdout


def stage1_section(text, tag):
    i, j = text.find("\n## Stage 1"), text.find("\n## Stage 2")
    if i < 0 or j < i:
        die(f"skill/SKILL.md at tag {tag} has no '## Stage 1' section before '## Stage 2'.")
    return text[i + 1:j].strip()


def skill_texts(tag):
    without = stage1_section(show("final", "skill/SKILL.md"), "final")
    v = show(tag, "skill/SKILL.md")
    line = next((ln for ln in v.splitlines() if ln.startswith(INSTRUCTION_START)), None)
    if not line:
        die(f"no practice-module instruction in skill/SKILL.md at tag {tag}.")
    consumer = show(tag, "skill/practices/consumer.md").strip()
    with_ = "\n\n".join([
        line,
        stage1_section(v, tag),
        "## Practice named by the consultant: Consumer\n\n"
        "Contents of practices/consumer.md:\n\n" + consumer,
    ])
    return {"without_consumer": without, "with_consumer": with_}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--with-tag", default="v2-consumer")
    ap.add_argument("--only", choices=["with", "without"])
    args = ap.parse_args()
    suffix = "" if args.with_tag == "v2-consumer" else f"_{args.with_tag}"

    from dotenv import dotenv_values
    terms = claude_cli.load_leak_terms(dotenv_values(s1.REPO / ".env"))
    claude_cli.check_model(MODEL, "MODEL")
    version = claude_cli.cli_version()
    path = next(p for p in s1.note_files() if s1.note_id(p) == NOTE_ID)
    n = s1.load_note(path)

    OUT.mkdir(parents=True, exist_ok=True)
    info_path = OUT / f"run_info{suffix}.json"
    if info_path.exists():
        die(f"{info_path.relative_to(s1.REPO)} exists; refusing to overwrite.")
    info = {"note": "DEMO, NOT AN EVALUATION (#39). One run per side, not scored, not blinded.",
            "with_tag": args.with_tag, "model": MODEL, "system_prompt": SYSTEM_PROMPT, "baseline_prompt": BASELINE_PROMPT,
            "note_file": n["file"], "note_sha256": sha(n["note"]),
            "command": claude_cli.build_command(MODEL, "<SYSTEM_PROMPT>"), "runs": {}}
    for side, skill in skill_texts(args.with_tag).items():
        if args.only and side != f"{args.only}_consumer":
            continue
        dest = OUT / (f"{side}{suffix}.md" if side == "with_consumer" else f"{side}.md")
        if dest.exists():
            die(f"{dest.relative_to(s1.REPO)} exists; refusing to overwrite.")
        prompt = build_prompt(n["note"], skill)
        reply, run = run_side(prompt, terms, side)
        if claude_cli.find_leaks(reply, terms):
            die("refusing to write an output with account details")
        dest.write_text(reply + "\n")
        info["runs"][side] = dict(run, skill_sha256=sha(skill), prompt_sha256=sha(prompt),
                                  reply_sha256=sha(reply), claude_code_version=version,
                                  timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        print(f"wrote {dest.relative_to(s1.REPO)}")
    info_path.write_text(json.dumps(info, indent=2) + "\n")
    print(f"wrote {info_path.relative_to(s1.REPO)}")


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
