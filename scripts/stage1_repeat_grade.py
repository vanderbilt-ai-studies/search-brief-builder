"""Repeat runs (#45), Stage 1, step 2: grader drafts for the 28 blind briefs,
and the review sheet with the side-free review rule applied.

Usage:
    python scripts/stage1_repeat_grade.py

- Same grader prompt, rubric (Attachment B), answer keys and parser as #16
  (scripts/stage1_grade.py), through claude_cli.call() with GRADER_MODEL.
  Writes NN-R_L.grade.json next to each brief; never overwrites one.
- Review rule (approved on #45, side-free): a brief is flagged for the
  reviewer only if its grader total is 3 or more points from BOTH original
  final totals for that note (results/stage1_blind_review.csv, both labels,
  no side needed), or if it misses any bar-proxy category. The sealed
  mapping is never read. Only the labels to check are printed.
- results/stage1_repeat_blind_review.csv: grader drafts, a check column
  (yes/no, with the reason), and final_* columns. Rows not flagged are
  pre-filled with final = grader draft; flagged rows are left empty for the
  reviewer. Rebuilt from the grade files, keeping anything already entered.
"""

import csv
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402
import stage1_grade as g1  # noqa: E402
from stage1_repeat_run import NOTE_IDS, OUT, RUNS  # noqa: E402

ORIG_REVIEW = s1.REPO / "results" / "stage1_blind_review.csv"
REVIEW_CSV = s1.REPO / "results" / "stage1_repeat_blind_review.csv"
ITEMS = g1.ITEMS
COLS = (["brief", "note"] + [f"grader_{i}" for i in ITEMS] + ["grader_total", "grader_bar_flagged", "grader_valid",
        "original_totals_both_sides", "check", "check_reason"] + [f"final_{i}" for i in ITEMS]
        + ["final_bar_flagged", "reviewer_notes"])
FINAL = [f"final_{i}" for i in ITEMS] + ["final_bar_flagged", "reviewer_notes"]


def die(msg):
    sys.exit(f"stage1_repeat_grade.py: {msg}")


def original_totals():
    """{note: [total of label A, total of label B]} from the #16 final scores."""
    out = {}
    with ORIG_REVIEW.open() as f:
        for r in csv.DictReader(f):
            out.setdefault(r["note"], []).append(sum(int(r[f"final_{i}"]) for i in ITEMS))
    return out


def grade_one(n, src, dest, model, terms, rubric, version):
    brief = src.read_text().strip()
    label = src.stem.split("_")[-1]
    prompt = g1.build_prompt(n, label, brief, rubric)
    leak_log = []
    for attempt in range(1, g1.MAX_ATTEMPTS + 1):
        print(f"{src.name}: grading (attempt {attempt}) ...", flush=True)
        reply, raw = claude_cli.call(prompt, model, g1.SYSTEM_PROMPT)
        data, problems = g1.parse(reply, n, label)
        leaks = claude_cli.find_leaks(reply, terms)
        if leaks:
            leak_log.append({"attempt": attempt, "fields": ["raw_reply"]})
            print("  account details found (harness leak)")
        for p in problems:
            print(f"  problem: {p}")
        if not problems and not leaks:
            break
    hand = bool(claude_cli.find_leaks(reply, terms))
    if hand:
        reply, data = claude_cli.redact(reply, terms), (claude_cli.redact(data, terms) if data else data)
    rec = {"brief": src.name, "note": n["id"], "valid": not problems, "problems": problems, "grade": data,
           "model": model, "claude_code_version": version, "system_prompt": g1.SYSTEM_PROMPT,
           "prompt_sha256": g1.sha(prompt), "brief_sha256": g1.sha(brief), "attempts": attempt,
           "harness_leaks": leak_log, "hand_check_leak": hand, "raw_reply": reply,
           "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    if claude_cli.find_leaks(rec, terms):
        die("refusing to write a grade with account details")
    dest.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"  saved {dest.name} (total {(data or {}).get('total')})")


def rebuild_review():
    orig = original_totals()
    old = {}
    if REVIEW_CSV.exists():
        with REVIEW_CSV.open() as f:
            old = {r["brief"]: r for r in csv.DictReader(f)}
    rows, flagged = [], []
    for nid in NOTE_IDS:
        for r in RUNS:
            for lab in "AB":
                name = f"{nid}-{r}_{lab}"
                gp = OUT / f"{name}.grade.json"
                if not gp.exists():
                    continue
                d = json.loads(gp.read_text())
                gr = d.get("grade") or {}
                sc = gr.get("scores") or {}
                bars = gr.get("bar_categories") or []
                k, nb = sum(1 for b in bars if b.get("flagged")), len(bars)
                total = gr.get("total")
                reasons = []
                if not d.get("valid"):
                    reasons.append("grader output invalid")
                if isinstance(total, int) and all(abs(total - t) >= 3 for t in orig[nid]):
                    reasons.append(f"3+ points from both original totals {orig[nid]}")
                if k < nb:
                    reasons.append(f"bar-proxy miss ({k}/{nb})")
                row = {c: "" for c in COLS}
                row.update({"brief": name, "note": nid,
                            **{f"grader_{i}": (sc.get(i) or {}).get("score", "") for i in ITEMS},
                            "grader_total": total, "grader_bar_flagged": f"{k}/{nb}", "grader_valid": d.get("valid"),
                            "original_totals_both_sides": " / ".join(map(str, orig[nid])),
                            "check": "yes" if reasons else "no", "check_reason": "; ".join(reasons)})
                if name in old and any(old[name].get(c) for c in FINAL):
                    row.update({c: old[name].get(c, "") for c in FINAL})
                elif not reasons:
                    row.update({**{f"final_{i}": row[f"grader_{i}"] for i in ITEMS},
                                "final_bar_flagged": row["grader_bar_flagged"],
                                "reviewer_notes": "Not flagged under the #45 review rule: final = grader draft."})
                if reasons:
                    flagged.append(f"{name} ({'; '.join(reasons)})")
                rows.append(row)
    with REVIEW_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {REVIEW_CSV.relative_to(s1.REPO)} ({len(rows)} rows)")
    print(f"flagged for the reviewer ({len(flagged)}):")
    for x in flagged:
        print(f"  {x}")


def main():
    from dotenv import dotenv_values
    env = dotenv_values(s1.REPO / ".env")
    terms = claude_cli.load_leak_terms(env)
    model = claude_cli.check_model(env.get("GRADER_MODEL"), "GRADER_MODEL")
    rubric = g1.rubric_text()
    version = claude_cli.cli_version()
    notes = {s1.note_id(p): s1.load_note(p) for p in s1.note_files() if s1.note_id(p) in NOTE_IDS}
    for nid in NOTE_IDS:
        for r in RUNS:
            for lab in "AB":
                src = OUT / f"{nid}-{r}_{lab}.md"
                dest = OUT / f"{nid}-{r}_{lab}.grade.json"
                if src.exists() and not dest.exists():
                    grade_one(notes[nid], src, dest, model, terms, rubric, version)
    rebuild_review()


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
