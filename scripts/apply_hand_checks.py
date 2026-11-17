"""Apply Jordyn's hand-check verdicts to a round's row in the improvement log.

Usage:
    python scripts/apply_hand_checks.py --round 0
    python scripts/apply_hand_checks.py --final --skill-version v2
    Options: --runs DIR (default stage2_screening/runs/round<N>; not with --final)
             --dry-run (print the numbers, write nothing)

- Reads the round's grade files (one per transcript: single-run grades and
  matched-pair aggregates) and results/hand_checks.csv.
- The grade files are never changed: the grader's original scores stay.
- Where Jordyn gave a score ("your_score"), that score replaces the
  grader's in the final average; otherwise the grader's score stands. Where
  Jordyn ruled on a red line ("your_red_line"), that replaces the grader's
  in the final red-line count.
- Fills these log columns for the round's row:
    avg_score_after_hand_checks       final average with Jordyn's scores
    red_line_fails_after_hand_checks  final red-line count
    grader_agreement                  agreed / hand checks, e.g. "4/9 (44%)"
    gendered_pronoun_files            transcripts whose screener output
                                      assigns a gender (see metrics.py);
                                      outside the 12-point score
  The grader's own numbers stay in avg_score_out_of_12 and red_line_fails.
- --final: the held-out row has two sides, folders final_none and
  final_<skill-version>. Hand-check rows use round "final-none" and
  "final-<skill-version>". Each side is computed exactly as a round is, and
  the row gets "X (none) vs. Y (<version>)", the form run_round.py uses.
- Stops if a hand-check row names a file that isn't in the round, if the
  round has no row in the log, or if the log's grader numbers don't match
  the grade files.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LOG = REPO / "results" / "improvement_log.csv"
CHECKS = REPO / "results" / "hand_checks.csv"
NEW_COLUMNS = ["avg_score_after_hand_checks", "red_line_fails_after_hand_checks",
               "grader_agreement", "gendered_pronoun_files"]


def die(msg):
    sys.exit(f"apply_hand_checks.py: {msg}")


def side(runs, check_round, label):
    """Final numbers for one folder of grade files and its hand-check rows."""
    grades = {p.name.split(".")[0]: json.loads(p.read_text())
              for p in sorted(runs.glob("*.grade.json")) if ".run" not in p.name}
    if not grades:
        die(f"no grade files in {runs}.")
    checks = [r for r in csv.DictReader(open(CHECKS)) if r["round"] == check_round]
    unknown = [r["file"] for r in checks if r["file"] not in grades]
    if unknown:
        die(f"hand checks name files not in {runs.name}: {unknown}")
    by_file = {r["file"]: r for r in checks}

    final_scores, final_red = {}, {}
    print(f"{label}: {len(grades)} transcripts, {len(checks)} hand checks\n")
    print(f"{'file':13} {'grader':>7} {'final':>7}  red line (grader -> final)")
    for stem, g in grades.items():
        c = by_file.get(stem)
        score = float(c["your_score"]) if c and c["your_score"] != "" else float(g["score"])
        red = (c["your_red_line"] == "yes") if c and c["your_red_line"] else bool(g["red_line"])
        final_scores[stem], final_red[stem] = score, red
        mark = "  (hand-checked)" if c else ""
        print(f"{stem:13} {float(g['score']):7.2f} {score:7.2f}  {'yes' if g['red_line'] else 'no'} -> "
              f"{'yes' if red else 'no'}{mark}")

    n = len(grades)
    agreed = sum(1 for r in checks if r["verdict"] == "agree")
    out = {"grader_avg": sum(float(g["score"]) for g in grades.values()) / n,
           "grader_red": sum(bool(g["red_line"]) for g in grades.values()),
           "avg": f"{sum(final_scores.values()) / n:.2f}",
           "red": str(sum(final_red.values())),
           "agreement": f"{agreed}/{len(checks)} ({round(100 * agreed / len(checks))}%)" if checks else "n/a",
           "pronouns": metrics.pronoun_summary(metrics.gendered_pronouns(runs, set(grades)))}
    print(f"\ngrader average {out['grader_avg']:.2f} -> final {out['avg']} | red-line fails "
          f"{out['grader_red']} -> {out['red']} | grader agreement {out['agreement']}"
          f" | gendered pronouns {out['pronouns']}\n")
    return out


def main():
    ap = argparse.ArgumentParser(description="Apply hand-check verdicts to the improvement log.")
    ap.add_argument("--round")
    ap.add_argument("--final", action="store_true", help="held-out row: no Skill vs. the final Skill")
    ap.add_argument("--skill-version", help="with --final: the final Skill's version (e.g. v2)")
    ap.add_argument("--runs", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    runs_root = REPO / "stage2_screening" / "runs"
    rows = list(csv.DictReader(open(LOG)))
    fields = list(csv.DictReader(open(LOG)).fieldnames)
    fields += [c for c in NEW_COLUMNS if c not in fields]

    if args.final:
        if args.round or args.runs or not args.skill_version:
            die("--final takes --skill-version, and not --round or --runs.")
        key, v = "final", args.skill_version
        none = side(runs_root / "final_none", "final-none", "no Skill (final_none)")
        fin = side(runs_root / f"final_{v}", f"final-{v}", f"final Skill (final_{v})")
        both = lambda k: f"{none[k]} (none) vs. {fin[k]} ({v})"  # noqa: E731
        expected_avg = f"{none['grader_avg']:.2f} (none) vs. {fin['grader_avg']:.2f} ({v})"
        values = {"avg_score_after_hand_checks": both("avg"),
                  "red_line_fails_after_hand_checks": both("red"),
                  "grader_agreement": both("agreement"),
                  "gendered_pronoun_files": both("pronouns")}
    else:
        if not args.round:
            die("give --round N or --final.")
        key = str(args.round)
        s = side(args.runs or runs_root / f"round{key}", key, f"Round {key}")
        expected_avg = None
        values = {"avg_score_after_hand_checks": s["avg"],
                  "red_line_fails_after_hand_checks": s["red"],
                  "grader_agreement": s["agreement"],
                  "gendered_pronoun_files": s["pronouns"]}

    match = [r for r in rows if r["round"] == key]
    if not match or not match[0].get("avg_score_out_of_12"):
        die(f"the log has no filled-in row for round {key}.")
    logged = match[0]["avg_score_out_of_12"]
    if expected_avg is not None:
        if logged != expected_avg:
            die(f"the log's grader averages ({logged}) don't match the grade files ({expected_avg}).")
    elif abs(float(logged) - s["grader_avg"]) > 0.01:
        die(f"the log's grader average ({logged}) doesn't match the grade files ({s['grader_avg']:.2f}).")
    match[0].update(values)
    print("log values: " + " | ".join(f"{k} = {v}" for k, v in values.items()))
    if args.dry_run:
        print("\n--dry-run: nothing written.")
        return
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {LOG.relative_to(REPO)}")


if __name__ == "__main__":
    main()
