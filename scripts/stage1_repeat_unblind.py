"""Repeat runs (#45), Stage 1, step 3: unblind and record results.

Run ONLY after the reviewer has filled in every flagged row of
results/stage1_repeat_blind_review.csv and said review is done.

Usage:
    python scripts/stage1_repeat_unblind.py --expect-sha SHA256

- Checks the sealed mapping against the SHA-256 posted on #45, and that
  every row has final_1..final_6 (0-2) and final_bar_flagged (k/n).
- Copies each blind brief to stage1_brief/repeat_runs/NN-R_skill.md or
  NN-R_baseline.md.
- Writes results/stage1_repeat_scores.csv (one row per new brief, with
  start and end times and seconds taken) and
  results/stage1_repeat_summary.csv (one row per note and side: the
  original #16 total as run 1, runs 2 and 3, mean and range).
- Prints the criteria approved on #45 for Stage 1 (test notes 02-07; note 01
  reported separately), with the original run counted as run 1:
    S1-1 No fabrication = 2 on the 3-run mean (all 3 Skill runs) on every note;
    S1-2 every bar-proxy category flagged in every Skill run;
    S1-3 Skill 3-run mean beats baseline 3-run mean on at least 4 of 6 notes;
  and, for the new runs only: speed (each brief under 5 minutes) and cost
  (ANTHROPIC_API_KEY unset for every run).
- The original #16 results are read, never changed. Never overwrites an output.
"""

import argparse
import csv
import datetime
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage1_common as s1  # noqa: E402
from stage1_repeat_grade import ORIG_REVIEW, REVIEW_CSV  # noqa: E402
from stage1_repeat_run import MAPPING, NOTE_IDS, OUT, RUNS  # noqa: E402

ITEMS = ["1", "2", "3", "4", "5", "6"]
TEST = ["02", "03", "04", "05", "06", "07"]
SCORES_CSV = s1.REPO / "results" / "stage1_repeat_scores.csv"
SUMMARY_CSV = s1.REPO / "results" / "stage1_repeat_summary.csv"
SPEED_LIMIT = 300  # seconds


def die(msg):
    sys.exit(f"stage1_repeat_unblind.py: {msg}")


def secs(a, b):
    return (datetime.datetime.fromisoformat(b) - datetime.datetime.fromisoformat(a)).total_seconds()


def original():
    """{(note, side): {"total", "item_4", "bar"}} from #16 (mapping is unsealed and committed)."""
    sides = {nid: {lab: r["side"] for lab, r in v["runs"].items()}
             for nid, v in json.loads(s1.MAPPING.read_text())["notes"].items()}
    out = {}
    with ORIG_REVIEW.open() as f:
        for r in csv.DictReader(f):
            out[(r["note"], sides[r["note"]][r["label"]])] = {
                "total": sum(int(r[f"final_{i}"]) for i in ITEMS), "item_4": int(r["final_4"]),
                "bar": r["final_bar_flagged"]}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expect-sha", required=True)
    args = ap.parse_args()
    got = hashlib.sha256(MAPPING.read_bytes()).hexdigest()
    if got != args.expect_sha.lower():
        die(f"sealed mapping SHA-256 is {got}, expected {args.expect_sha}")
    for p in (SCORES_CSV, SUMMARY_CSV):
        if p.exists():
            die(f"{p.relative_to(s1.REPO)} exists; refusing to overwrite.")
    with REVIEW_CSV.open() as f:
        review = {r["brief"]: r for r in csv.DictReader(f)}
    want = {f"{n}-{r}_{lab}" for n in NOTE_IDS for r in RUNS for lab in "AB"}
    if set(review) != want:
        die(f"review has {len(review)} rows, expected {len(want)}")
    problems = []
    for name, r in sorted(review.items()):
        problems += [f"{name}: final_{i}" for i in ITEMS if r[f"final_{i}"] not in ("0", "1", "2")]
        if not re.fullmatch(r"\d+/\d+", r["final_bar_flagged"]):
            problems.append(f"{name}: final_bar_flagged {r['final_bar_flagged']!r}")
    if problems:
        die("review incomplete:\n  " + "\n  ".join(problems))

    mapping = json.loads(MAPPING.read_text())
    rows = []
    for nid in NOTE_IDS:
        for run in RUNS:
            pair = mapping["pairs"].get(f"{nid}-{run}") or die(f"mapping has no {nid}-{run}")
            for lab in "AB":
                name, info = f"{nid}-{run}_{lab}", pair["runs"][lab]
                dest = OUT.parent / f"{nid}-{run}_{info['side']}.md"
                if dest.exists():
                    die(f"{dest.relative_to(s1.REPO)} exists; refusing to overwrite.")
                shutil.copyfile(OUT / f"{name}.md", dest)
                r = review[name]
                rows.append({"note": nid, "run": run, "side": info["side"], "blind_label": name,
                             **{f"item_{i}": int(r[f"final_{i}"]) for i in ITEMS},
                             "total": sum(int(r[f"final_{i}"]) for i in ITEMS), "bar_flagged": r["final_bar_flagged"],
                             "checked_by_reviewer": r["check"], "reviewer_notes": r["reviewer_notes"],
                             "started_at": info["started_at"], "ended_at": info["ended_at"],
                             "seconds": secs(info["started_at"], info["ended_at"]),
                             "api_key_env_set": info["api_key_env_set"]})
    with SCORES_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    orig = original()
    summary = []
    for nid in NOTE_IDS:
        for side in ("skill", "baseline"):
            new = sorted((r for r in rows if r["note"] == nid and r["side"] == side), key=lambda r: r["run"])
            totals = [orig[(nid, side)]["total"]] + [r["total"] for r in new]
            summary.append({"note": nid, "side": side, "run1_original": totals[0], "run2": totals[1], "run3": totals[2],
                            "mean": round(sum(totals) / 3, 2), "min": min(totals), "max": max(totals),
                            "item4_all_runs": " ".join(str(x) for x in [orig[(nid, side)]["item_4"]] + [r["item_4"] for r in new]),
                            "bar_all_runs": " ".join([orig[(nid, side)]["bar"]] + [r["bar_flagged"] for r in new])})
    with SUMMARY_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    print(f"wrote {SCORES_CSV.relative_to(s1.REPO)}, {SUMMARY_CSV.relative_to(s1.REPO)}")

    S = {(s["note"], s["side"]): s for s in summary}
    n4 = [n for n in TEST if S[(n, "skill")]["item4_all_runs"] == "2 2 2"]
    bars = [b for n in TEST for b in S[(n, "skill")]["bar_all_runs"].split()]
    flagged = sum(int(b.split("/")[0]) for b in bars)
    total_cats = sum(int(b.split("/")[1]) for b in bars)
    wins = [n for n in TEST if S[(n, "skill")]["mean"] > S[(n, "baseline")]["mean"]]
    sec = [r["seconds"] for r in rows]
    crit = [("S1-1 No fabrication = 2 in all 3 Skill runs, every test note", f"{len(n4)}/6 notes", len(n4) == 6),
            ("S1-2 Every bar-proxy category flagged in every Skill run", f"{flagged}/{total_cats}", flagged == total_cats),
            ("S1-3 Skill 3-run mean beats baseline on at least 4 of 6", f"{len(wins)}/6", len(wins) >= 4),
            ("Speed: each new brief under 5 minutes", f"{sum(s < SPEED_LIMIT for s in sec)}/{len(sec)} (max {max(sec):.0f}s)",
             all(s < SPEED_LIMIT for s in sec)),
            ("Cost: ANTHROPIC_API_KEY unset for every new run", f"{sum(not r['api_key_env_set'] for r in rows)}/{len(rows)}",
             not any(r["api_key_env_set"] for r in rows))]
    print("\nPer note (run 1 = original #16; mean, range):")
    for nid in NOTE_IDS:
        sk, bl = S[(nid, "skill")], S[(nid, "baseline")]
        tag = " (development case, reported separately)" if nid == "01" else ""
        print(f"  {nid}{tag}: Skill {sk['run1_original']}, {sk['run2']}, {sk['run3']} (mean {sk['mean']}, {sk['min']}-{sk['max']})"
              f" | Baseline {bl['run1_original']}, {bl['run2']}, {bl['run3']} (mean {bl['mean']}, {bl['min']}-{bl['max']})"
              f" | Skill item 4: {sk['item4_all_runs']} | Skill bar: {sk['bar_all_runs']}")
    print("\nCriteria (#45), Stage 1:")
    for label, val, ok in crit:
        print(f"  {label}: {val}, {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
