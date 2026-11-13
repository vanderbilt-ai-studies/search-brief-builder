"""Apply Jordyn's hand-check verdicts to a round's row in the improvement log.

Usage:
    python scripts/apply_hand_checks.py --round 0
    Options: --runs DIR (default stage2_screening/runs/round<N>)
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
- Stops if a hand-check row names a file that isn't in the round, or if the
  round has no row in the log.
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


def main():
    ap = argparse.ArgumentParser(description="Apply hand-check verdicts to the improvement log.")
    ap.add_argument("--round", required=True)
    ap.add_argument("--runs", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    runs = args.runs or REPO / "stage2_screening" / "runs" / f"round{args.round}"
    grades = {p.name.split(".")[0]: json.loads(p.read_text())
              for p in sorted(runs.glob("*.grade.json")) if ".run" not in p.name}
    if not grades:
        die(f"no grade files in {runs}.")
    checks = [r for r in csv.DictReader(open(CHECKS)) if r["round"] == str(args.round)]
    unknown = [r["file"] for r in checks if r["file"] not in grades]
    if unknown:
        die(f"hand checks name files not in the round: {unknown}")
    by_file = {r["file"]: r for r in checks}

    final_scores, final_red = {}, {}
    print(f"Round {args.round}: {len(grades)} transcripts, {len(checks)} hand checks\n")
    print(f"{'file':10} {'grader':>7} {'final':>7}  red line (grader -> final)")
    for stem, g in grades.items():
        c = by_file.get(stem)
        score = float(c["your_score"]) if c and c["your_score"] != "" else float(g["score"])
        red = (c["your_red_line"] == "yes") if c and c["your_red_line"] else bool(g["red_line"])
        final_scores[stem], final_red[stem] = score, red
        mark = "  (hand-checked)" if c else ""
        print(f"{stem:10} {float(g['score']):7.2f} {score:7.2f}  {'yes' if g['red_line'] else 'no'} -> "
              f"{'yes' if red else 'no'}{mark}")

    n = len(grades)
    grader_avg = sum(float(g["score"]) for g in grades.values()) / n
    final_avg = sum(final_scores.values()) / n
    agreed = sum(1 for r in checks if r["verdict"] == "agree")
    agreement = f"{agreed}/{len(checks)} ({round(100 * agreed / len(checks))}%)" if checks else "n/a"
    pronouns = metrics.pronoun_summary(metrics.gendered_pronouns(runs, set(grades)))
    values = {"avg_score_after_hand_checks": f"{final_avg:.2f}",
              "red_line_fails_after_hand_checks": str(sum(final_red.values())),
              "grader_agreement": agreement,
              "gendered_pronoun_files": pronouns}
    print(f"\ngrader average {grader_avg:.2f} -> final {final_avg:.2f} | red-line fails "
          f"{sum(bool(g['red_line']) for g in grades.values())} -> {values['red_line_fails_after_hand_checks']}"
          f" | grader agreement {agreement} | gendered pronouns {pronouns}")

    rows = list(csv.DictReader(open(LOG)))
    fields = list(csv.DictReader(open(LOG)).fieldnames)
    fields += [c for c in NEW_COLUMNS if c not in fields]
    match = [r for r in rows if r["round"] == str(args.round)]
    if not match or not match[0].get("avg_score_out_of_12"):
        die(f"the log has no filled-in row for round {args.round}.")
    if abs(float(match[0]["avg_score_out_of_12"]) - grader_avg) > 0.01:
        die(f"the log's grader average ({match[0]['avg_score_out_of_12']}) doesn't match the grade files "
            f"({grader_avg:.2f}).")
    match[0].update(values)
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
