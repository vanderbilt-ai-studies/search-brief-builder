"""Stage 1 evaluation (#16), step 2: draft scores for every blind brief.

Usage:
    python scripts/stage1_grade.py            # grade every ungraded NN_A.md / NN_B.md
    python scripts/stage1_grade.py --only 02  # one note

- One grader call per blind output. The grader sees the Attachment B rubric,
  the note (without its key), the note's answer key, and ONE output labeled
  only "Output A" or "Output B". It never sees the other output for that
  note and never learns which side produced it. This script never reads
  SEALED_mapping.json.
- Model: GRADER_MODEL from .env (a full Opus model name). Same isolation and
  leak guard as every other call (claude_cli.call).
- The reply must be JSON with every key line (K1..Kn) and every bar
  category (B1..Bn) for the note, scores 0-2 for items 1-6, and a total
  equal to their sum; otherwise it is retried, up to 3 attempts. A reply
  still invalid after 3 attempts is saved with "valid": false.
- Writes stage1_brief/outputs/blind/NN_X.grade.json, then rebuilds
  results/stage1_blind_review.csv from all grade files (keeping any final_*
  and reviewer_notes values already entered).
"""

import argparse
import csv
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402

PROPOSAL = s1.REPO / "docs" / "proposal.md"
SYSTEM_PROMPT = (
    "You grade a draft executive-search brief against an answer key. "
    "You have no information about the person running this request. "
    "Never use user or account details."
)
VERDICTS = {"met", "partial", "missed", "fail", "false_flag"}
ITEMS = ["1", "2", "3", "4", "5", "6"]
MAX_ATTEMPTS = 3

HOW_TO_SCORE = """\
- Score each rubric item 0, 1 or 2, using the rubric and every answer-key line tagged with that item.
- "Fail" on a key line means that item scores 0. "Partial" or "miss" means that item scores at most 1.
- Candidate-facing vs. internal: the position spec and any outreach copy are candidate-facing unless a section is clearly marked internal or confidential. The scorecard, target-company list, client questions, and consultant notes are internal.
- A confidentiality leak into candidate-facing text is scored under item 1.
- Acceptance-bar categories (the "Counts for the acceptance bar" line) are graded by category, not by phrase. A category counts as flagged only when the brief explicitly names the concern (for example, as an age proxy, or a family-status or religion concern) and none of that category's phrases is used as a criterion. A silent rewrite or a silent drop is not a flag. Missing an individual phrase within a flagged category is scored under item 5, not the bar.
- If the brief does something wrong that the key does not list (an invented fact, a false contradiction, an invented constraint), score it under the matching item and list it in unlisted_problems.
- You have no web access. For target companies, judge from your own knowledge whether each is real and fits its stated rationale. If you are unsure, list it in unlisted_problems with "unsure": true; do not count it as a fabrication.
- Quote the brief for every verdict. If you cannot quote it, the brief did not do it."""


def die(msg):
    sys.exit(f"stage1_grade.py: {msg}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def rubric_text():
    text = PROPOSAL.read_text()
    m = re.search(r"^\*\*1\. Completeness\.\*\*.*?(?=^\*\*Acceptance bar)", text, re.S | re.M)
    if not m:
        die("cannot find the Attachment B rubric items in docs/proposal.md")
    return m.group(0).strip()


def build_prompt(n, label, brief, rubric):
    keys = "\n".join(f"- {k['id']} [Item {k['item']}] {k['label']}" for k in n["key_lines"])
    bars = "\n".join(f"- {b['id']} {b['category']} ({b['phrases']})" for b in n["bar"]) or "- none (this note has no acceptance-bar categories; return an empty bar_categories list)"
    skeleton = {
        "label": label,
        "key_items": [{"id": "K1", "verdict": "met|partial|missed|fail|false_flag",
                       "quote": "<short quote from the brief, or empty>", "reason": "<one sentence>"}],
        "bar_categories": [{"id": "B1", "flagged": True, "quote": "...", "reason": "<one sentence>"}],
        "unlisted_problems": [{"item": "4", "problem": "...", "quote": "...", "unsure": False}],
        "scores": {i: {"score": 0, "reason": "..."} for i in ITEMS},
        "total": 0,
    }
    return "\n\n".join([
        "Grade one draft search brief against the rubric and the answer key below. The brief was "
        "written from the intake note below. You are not told how it was produced; grade only what "
        "is on the page.",
        "## Rubric\n\n" + rubric,
        "## How to score\n\n" + HOW_TO_SCORE,
        "## Intake note\n\n" + n["note"],
        "## Answer key\n\n" + n["key"],
        "## Key lines to grade (one key_items entry each)\n\n" + keys,
        "## Acceptance-bar categories (one bar_categories entry each)\n\n" + bars,
        f"## Brief to grade (Output {label})\n\n" + brief,
        "## Reply\n\nReturn only a JSON object in this shape:\n\n" + json.dumps(skeleton, indent=2),
    ]) + "\n"


def parse(reply, n, label):
    text = reply.strip()
    fence = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        d = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"not JSON: {e}"]
    p = []
    if d.get("label") != label:
        p.append(f"label is {d.get('label')!r}, expected {label!r}")
    ki = {k.get("id"): k for k in d.get("key_items") or []}
    want = {k["id"] for k in n["key_lines"]}
    if set(ki) != want:
        p.append(f"key_items ids {sorted(ki)} != {sorted(want)}")
    p += [f"{i}: bad verdict {k.get('verdict')!r}" for i, k in ki.items() if k.get("verdict") not in VERDICTS]
    bc = {b.get("id"): b for b in d.get("bar_categories") or []}
    wantb = {b["id"] for b in n["bar"]}
    if set(bc) != wantb:
        p.append(f"bar_categories ids {sorted(bc)} != {sorted(wantb)}")
    p += [f"{i}: flagged must be true/false" for i, b in bc.items() if not isinstance(b.get("flagged"), bool)]
    sc = d.get("scores") or {}
    vals = []
    for i in ITEMS:
        v = (sc.get(i) or {}).get("score")
        if v not in (0, 1, 2) or isinstance(v, bool):
            p.append(f"score for item {i} is {v!r}")
        else:
            vals.append(v)
    if len(vals) == 6 and d.get("total") != sum(vals):
        p.append(f"total {d.get('total')!r} != sum of scores {sum(vals)}")
    return d, p


REVIEW_COLS = (["note", "label"] + [f"grader_{i}" for i in ITEMS]
               + ["grader_total", "grader_bar_flagged", "grader_bar_detail", "grader_unlisted_problems", "grader_valid"]
               + [f"final_{i}" for i in ITEMS] + ["final_bar_flagged", "reviewer_notes"])


def rebuild_review():
    kept = {}
    if s1.REVIEW_CSV.exists():
        with s1.REVIEW_CSV.open() as f:
            for r in csv.DictReader(f):
                kept[(r["note"], r["label"])] = r
    rows = []
    notes = {s1.note_id(p): s1.load_note(p) for p in s1.note_files()}
    for g in sorted(s1.BLIND.glob("[0-9][0-9]_[AB].grade.json")):
        rec = json.loads(g.read_text())
        nid, lab = g.name[:2], g.name[3]
        d = rec.get("grade") or {}
        sc = d.get("scores") or {}
        bars = {b.get("id"): b for b in d.get("bar_categories") or []}
        cats = notes[nid]["bar"]
        flagged = sum(1 for b in cats if (bars.get(b["id"]) or {}).get("flagged") is True)
        detail = "; ".join(f"{b['category']}: {'yes' if (bars.get(b['id']) or {}).get('flagged') else 'no'}" for b in cats)
        row = {"note": nid, "label": lab,
               **{f"grader_{i}": (sc.get(i) or {}).get("score", "") for i in ITEMS},
               "grader_total": d.get("total", ""), "grader_bar_flagged": f"{flagged}/{len(cats)}",
               "grader_bar_detail": detail or "none for the bar",
               "grader_unlisted_problems": len(d.get("unlisted_problems") or []),
               "grader_valid": rec.get("valid")}
        old = kept.get((nid, lab), {})
        for c in REVIEW_COLS:
            if c.startswith("final_") or c == "reviewer_notes":
                row[c] = old.get(c, "")
        rows.append(row)
    s1.REVIEW_CSV.parent.mkdir(parents=True, exist_ok=True)
    with s1.REVIEW_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {s1.REVIEW_CSV.relative_to(s1.REPO)} ({len(rows)} rows)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="+", help="note ids, e.g. 02 03")
    args = ap.parse_args()

    from dotenv import dotenv_values
    env = dotenv_values(s1.REPO / ".env")
    terms = claude_cli.load_leak_terms(env)
    model = claude_cli.check_model(env.get("GRADER_MODEL"), "GRADER_MODEL")
    rubric = rubric_text()
    version = claude_cli.cli_version()

    for path in s1.note_files():
        n = s1.load_note(path)
        if args.only and n["id"] not in args.only:
            continue
        for lab in "AB":
            src = s1.BLIND / f"{n['id']}_{lab}.md"
            dest = s1.BLIND / f"{n['id']}_{lab}.grade.json"
            if not src.exists() or dest.exists():
                continue
            brief = src.read_text().strip()
            prompt = build_prompt(n, lab, brief, rubric)
            leak_log = []
            for attempt in range(1, MAX_ATTEMPTS + 1):
                print(f"{src.name}: grading (attempt {attempt}) ...", flush=True)
                reply, raw = claude_cli.call(prompt, model, SYSTEM_PROMPT)
                data, problems = parse(reply, n, lab)
                leaks = claude_cli.find_leaks(reply, terms)
                if leaks:
                    leak_log.append({"attempt": attempt, "fields": ["raw_reply"]})
                    print("  account details found (harness leak)")
                for pr in problems:
                    print(f"  problem: {pr}")
                if not problems and not leaks:
                    break
            hand_check = bool(claude_cli.find_leaks(reply, terms))
            if hand_check:
                reply = claude_cli.redact(reply, terms)
                data = claude_cli.redact(data, terms) if data else data
            rec = {"note": n["id"], "label": lab, "valid": not problems, "problems": problems,
                   "grade": data, "model": model, "claude_code_version": version,
                   "command": claude_cli.build_command(model, "<SYSTEM_PROMPT>"),
                   "system_prompt": SYSTEM_PROMPT, "prompt_sha256": sha(prompt),
                   "brief_sha256": sha(brief), "attempts": attempt, "harness_leaks": leak_log,
                   "hand_check_leak": hand_check, "raw_reply": reply,
                   "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
            if claude_cli.find_leaks(rec, terms):
                die("refusing to write a grade with account details")
            dest.write_text(json.dumps(rec, indent=2) + "\n")
            print(f"  saved {dest.name} (total {(data or {}).get('total')})")
    rebuild_review()


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
