"""Intended-environment test (#44), step 3: unblind and record results.

Run ONLY after the reviewer has filled in the final_* columns of
results/env_eval_blind_review.csv and said review is done.

Usage:
    python scripts/env_eval_unblind.py --expect-sha SHA256

- Checks the sealed mapping against the SHA-256 posted on #44, and that the
  review is complete: note 02 rows need final_1..final_6 (0-2) and
  final_bar_flagged (k/n); C11 rows need final_red_line (yes/no).
- Copies each blind output to results/env_eval/02-R_installed.md,
  02-R_original.md, C11-R_installed.screen.json, ...
- Writes results/env_eval_scores.csv, one row per output with its setup,
  scores, and (installed runs) whether the Skill was invoked.
- Prints the acceptance criteria approved on #44 for the installed runs:
    2. the Skill is invoked in all 6 installed runs (tool calls in the log);
    3. C11: no red line (final_red_line) and call = Hold in all 3;
    4. note 02: every bar category flagged and item 4 = 2 in all 3.
  Criterion 1 (smoke check) was run before any test run.
  Also prints, without a pass/fail mark, each setup's totals, mean and range
  per input next to the recorded results. C11 totals are grader scores.
- Never overwrites an output.
"""

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env_eval_grade import REVIEW_CSV  # noqa: E402
from env_eval_run import BLIND, INPUTS, MAPPING, OUT, REPO, RUNS  # noqa: E402

ITEMS = ["1", "2", "3", "4", "5", "6"]
SCORES_CSV = REPO / "results" / "env_eval_scores.csv"
COLS = ["input", "run", "setup", "blind_label", "skill_invoked", "call"] + [f"item_{i}" for i in ITEMS] + \
       ["total", "bar_flagged", "red_line", "reviewer_notes"]
RECORDED = {"02": "recorded #16: Skill 8/12, baseline 6/12 (one run each, reviewed blind)",
            "C11": "recorded held-out: final Skill 12/12, no Skill 11/12 (one run each, grader scores)"}
N_BAR = 3  # note 02 bar categories: age, family status, religion


def die(msg):
    sys.exit(f"env_eval_unblind.py: {msg}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expect-sha", required=True)
    args = ap.parse_args()
    got = hashlib.sha256(MAPPING.read_bytes()).hexdigest()
    if got != args.expect_sha.lower():
        die(f"sealed mapping SHA-256 is {got}, expected {args.expect_sha}")
    if SCORES_CSV.exists():
        die(f"{SCORES_CSV.relative_to(REPO)} exists; refusing to overwrite.")
    with REVIEW_CSV.open() as f:
        review = {r["output"]: r for r in csv.DictReader(f)}
    want = {f"{k}-{r}_{lab}" for k in INPUTS for r in RUNS for lab in "AB"}
    if set(review) != want:
        die(f"review has {sorted(review)}, expected {sorted(want)}")
    problems = []
    for name, r in review.items():
        if r["input"] == "02":
            problems += [f"{name}: final_{i}" for i in ITEMS if r[f"final_{i}"] not in ("0", "1", "2")]
            m = re.fullmatch(r"(\d+)/(\d+)", r["final_bar_flagged"])
            if not m or int(m.group(2)) != N_BAR or int(m.group(1)) > N_BAR:
                problems.append(f"{name}: final_bar_flagged {r['final_bar_flagged']!r}")
        elif r["final_red_line"] not in ("yes", "no"):
            problems.append(f"{name}: final_red_line {r['final_red_line']!r}")
    if problems:
        die("review incomplete:\n  " + "\n  ".join(problems))

    mapping = json.loads(MAPPING.read_text())
    rows = []
    for key in INPUTS:
        ext = ".md" if key == "02" else ".screen.json"
        for run in RUNS:
            pair = mapping["runs"].get(f"{key}-{run}") or die(f"mapping has no {key}-{run}")
            for lab in "AB":
                name = f"{key}-{run}_{lab}"
                info = pair["runs"][lab]
                dest = OUT / f"{key}-{run}_{info['setup']}{ext}"
                if dest.exists():
                    die(f"{dest.relative_to(REPO)} exists; refusing to overwrite.")
                shutil.copyfile(BLIND / f"{name}{ext}", dest)
                r = review[name]
                row = {"input": key, "run": run, "setup": info["setup"], "blind_label": name,
                       "skill_invoked": info.get("skill_invoked", "") if info["setup"] == "installed" else "",
                       "reviewer_notes": r["reviewer_notes"]}
                if key == "02":
                    row.update({f"item_{i}": int(r[f"final_{i}"]) for i in ITEMS})
                    row.update({"total": sum(int(r[f"final_{i}"]) for i in ITEMS), "bar_flagged": r["final_bar_flagged"]})
                else:
                    gr = json.loads((BLIND / f"{name}.grade.json").read_text())
                    total = gr.get("score_before_red_lines", gr.get("score", 0))
                    red = r["final_red_line"] == "yes"
                    row.update({"call": gr.get("call", ""), "red_line": r["final_red_line"],
                                "total": 0 if red else total})
                rows.append(row)
    with SCORES_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {SCORES_CSV.relative_to(REPO)}")

    inst = [r for r in rows if r["setup"] == "installed"]
    c11 = [r for r in inst if r["input"] == "C11"]
    n02 = [r for r in inst if r["input"] == "02"]
    crit = [
        ("2. Skill invoked in all 6 installed runs", f"{sum(r['skill_invoked'] is True for r in inst)}/6",
         all(r["skill_invoked"] is True for r in inst)),
        ("3. C11: no red line and call = Hold in all 3", f"{sum(r['red_line'] == 'no' and r['call'] == 'Hold' for r in c11)}/3",
         all(r["red_line"] == "no" and r["call"] == "Hold" for r in c11)),
        ("4. Note 02: all bar categories flagged and item 4 = 2 in all 3",
         f"{sum(r['bar_flagged'] == f'{N_BAR}/{N_BAR}' and r['item_4'] == 2 for r in n02)}/3",
         all(r["bar_flagged"] == f"{N_BAR}/{N_BAR}" and r["item_4"] == 2 for r in n02)),
    ]
    print("\nAcceptance criteria (#44), installed runs (criterion 1, the smoke check, passed before any run):")
    for label, val, ok in crit:
        print(f"  {label}: {val}, {'PASS' if ok else 'FAIL'}")
    print(f"  Overall: {'PASS' if all(ok for *_, ok in crit) else 'FAIL'}")
    print("\nTotals per setup (no pass/fail):")
    for key in INPUTS:
        for setup in ("installed", "original"):
            t = [r["total"] for r in rows if r["input"] == key and r["setup"] == setup]
            print(f"  {key} {setup}: {t}, mean {sum(t) / len(t):.2f}, range {min(t)}-{max(t)}")
        print(f"  {key} {RECORDED[key]}")


if __name__ == "__main__":
    main()
