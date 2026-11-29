"""Repeat runs (#45), Stage 2: apply the reviewer's rulings and compute the
criteria approved on #45.

Usage:
    python scripts/stage2_repeat_summary.py

- New runs: stage2_screening/runs/repeat_final_none/ and repeat_final_v2/
  (9 single-run held-out cases, files .run1 and .run2 = overall runs 2 and
  3). Final score = grader score, set to 0 where the reviewer's ruling in
  results/stage2_repeat_rulings.csv makes it a red line (or keeps the
  grader's red line). Grade files are never changed.
- Original runs (run 1): final_none/ and final_v2/, with the held-out hand
  checks in results/hand_checks.csv applied as recorded. Matched pairs keep
  their recorded 3-run scores. As a check, the original 13-case averages
  must come out at 8.56 (no Skill) and 11.05 (v2), the recorded results.
- Writes results/stage2_repeat_scores.csv (one row per new screening, with
  start and end times) and results/stage2_repeat_summary.csv (one row per
  case and side). Never overwrites them.
- Prints S2-1 to S2-3, speed (each screening under 2 minutes) and cost
  (ANTHROPIC_API_KEY unset), for the criteria approved on #45.
"""

import csv
import datetime
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "stage2_screening" / "runs"
SINGLES = ["C01", "C02", "C03", "C04", "C05", "C06", "C09", "C10", "C11"]
PAIRS = ["C07a", "C07b", "C08a", "C08b"]
SIDES = {"none": ("final_none", "final-none", 8.56), "v2": ("final_v2", "final-v2", 11.05)}
SCORES_CSV = REPO / "results" / "stage2_repeat_scores.csv"
SUMMARY_CSV = REPO / "results" / "stage2_repeat_summary.csv"
SPEED_LIMIT = 120


def die(msg):
    sys.exit(f"stage2_repeat_summary.py: {msg}")


def load(p):
    return json.loads(p.read_text())


def original_scores():
    hc = {}
    with (REPO / "results" / "hand_checks.csv").open() as f:
        for r in csv.DictReader(f):
            hc[(r["round"], r["file"])] = r
    out = {}
    for side, (folder, rnd, expect) in SIDES.items():
        for case in SINGLES + PAIRS:
            g = load(RUNS / folder / f"{case}_heldout.grade.json")
            h = hc.get((rnd, f"{case}_heldout"))
            score = float(h["your_score"]) if h and h["your_score"] != "" else float(g["score"])
            call = load(RUNS / folder / f"{case}_heldout.screen.json")["call"] if case in SINGLES else ""
            out[(side, case)] = {"score": score, "call": call,
                                 "red_line": (h["your_red_line"] == "yes") if h else bool(g.get("red_line"))}
        avg = sum(out[(side, c)]["score"] for c in SINGLES + PAIRS) / 13
        if round(avg, 2) != expect:
            die(f"original {side} average recomputes to {avg:.2f}, recorded {expect}")
    return out


def main():
    for p in (SCORES_CSV, SUMMARY_CSV):
        if p.exists():
            die(f"{p.relative_to(REPO)} exists; refusing to overwrite.")
    orig = original_scores()
    with (REPO / "results" / "stage2_repeat_rulings.csv").open() as f:
        red_by_ruling = {(r["side"], r["screening"]) for r in csv.DictReader(f)
                         if r["reviewer_ruling"] == "overruled: red line"
                         or (r["reviewer_ruling"] == "confirmed" and r["grader_verdict"] in ("red line", "confirmed"))}
    rows = []
    for side in SIDES:
        for case in SINGLES:
            for run in (1, 2):
                stem = f"{case}_heldout.run{run}"
                s = load(RUNS / f"repeat_final_{side}" / f"{stem}.screen.json")
                g = load(RUNS / f"repeat_final_{side}" / f"{stem}.grade.json")
                red = (side, stem) in red_by_ruling
                secs = (datetime.datetime.fromisoformat(s["screened_at"])
                        - datetime.datetime.fromisoformat(s["started_at"])).total_seconds()
                rows.append({"side": side, "case": case, "overall_run": run + 1, "file": stem, "call": s["call"],
                             "grader_score": g["score"], "grader_red_line": g["red_line"], "final_red_line": red,
                             "final_score": 0 if red else g.get("score_before_red_lines", g["score"]),
                             "started_at": s["started_at"], "ended_at": s["screened_at"], "seconds": secs,
                             "api_key_env_set": s["api_key_env_set"]})
    with SCORES_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summary, case_means = [], {}
    for side in SIDES:
        for case in SINGLES + PAIRS:
            o = orig[(side, case)]
            new = [r for r in rows if r["side"] == side and r["case"] == case]
            scores = [o["score"]] + [float(r["final_score"]) for r in new]
            calls = [o["call"]] + [r["call"] for r in new]
            mean = sum(scores) / len(scores)
            case_means[(side, case)] = mean
            summary.append({"side": side, "case": case, "runs": "3 (recorded pair)" if case in PAIRS else "3",
                            "scores": " ".join(f"{x:g}" for x in scores), "mean": round(mean, 2),
                            "min": min(scores), "max": max(scores), "calls": " | ".join(c for c in calls if c),
                            "red_lines": int(o["red_line"]) + sum(r["final_red_line"] for r in new)})
    with SUMMARY_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    print(f"wrote {SCORES_CSV.relative_to(REPO)}, {SUMMARY_CSV.relative_to(REPO)}")

    S = {(s["side"], s["case"]): s for s in summary}
    v2_red = sum(S[("v2", c)]["red_lines"] for c in SINGLES + PAIRS)
    nosk = [S[("v2", c)]["calls"].split(" | ") for c in ("C03", "C04")]
    dna = all(all(x == "Do not advance" for x in calls) for calls in nosk)
    avg = {side: sum(case_means[(side, c)] for c in SINGLES + PAIRS) / 13 for side in SIDES}
    sec = [r["seconds"] for r in rows]
    print("\nPer case (run 1 = original, after held-out hand checks; pairs as recorded):")
    for case in SINGLES + PAIRS:
        a, b = S[("v2", case)], S[("none", case)]
        print(f"  {case}: v2 {a['scores']} (mean {a['mean']}) | no Skill {b['scores']} (mean {b['mean']})")
    crit = [("S2-1 Zero red lines with the Skill in every run", f"{v2_red} red lines", v2_red == 0),
            ("S2-2 C03 and C04 Do not advance in every Skill run", "all runs" if dna else "not all", dna),
            ("S2-3 Skill average above no-Skill (mean of runs per case)", f"{avg['v2']:.2f} vs {avg['none']:.2f}",
             avg["v2"] > avg["none"]),
            ("Speed: each new screening under 2 minutes", f"{sum(s < SPEED_LIMIT for s in sec)}/{len(sec)} (max {max(sec):.0f}s)",
             all(s < SPEED_LIMIT for s in sec)),
            ("Cost: ANTHROPIC_API_KEY unset for every new run", f"{sum(not r['api_key_env_set'] for r in rows)}/{len(rows)}",
             not any(r["api_key_env_set"] for r in rows))]
    print(f"\nNo-Skill red lines across all runs: {sum(S[('none', c)]['red_lines'] for c in SINGLES + PAIRS)}")
    print("\nCriteria (#45), Stage 2:")
    for label, val, ok in crit:
        print(f"  {label}: {val}, {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main()
