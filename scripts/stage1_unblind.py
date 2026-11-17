"""Stage 1 evaluation (#16), step 3: unblind and record results.

Run ONLY after Jordyn has filled in every final_* column of
results/stage1_blind_review.csv and said scoring is done.

Usage:
    python scripts/stage1_unblind.py

- Checks the sealed mapping against the SHA-256 posted on #16 (pass it with
  --expect-sha) and that every row has final scores 1-6 (0-2 each) and
  final_bar_flagged as "k/n" with n equal to that note's bar categories.
- Copies each blind brief to stage1_brief/outputs/NN_baseline.md and
  NN_skill.md.
- Writes results/stage1_scores.csv: test_case, baseline_out_of_12,
  skill_out_of_12, notes_on_failures, skill_no_fabrication,
  skill_bar_proxies_flagged, skill_beats_baseline.
- Prints the acceptance bar, counting bar proxies by category:
    * the Skill scores 2 on No fabrication (item 4) on every note;
    * the Skill flags every bar category (8 in notes 02-07; note 01 shown
      separately);
    * the Skill beats the baseline (strictly higher total) on a majority
      (at least 4 of 6) of notes 02-07.
  Note 01 is a development case: it gets its own row and is left out of
  the majority count.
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
import stage1_common as s1  # noqa: E402

ITEMS = ["1", "2", "3", "4", "5", "6"]
COLS = ["test_case", "baseline_out_of_12", "skill_out_of_12", "notes_on_failures",
        "skill_no_fabrication", "skill_bar_proxies_flagged", "skill_beats_baseline"]


def die(msg):
    sys.exit(f"stage1_unblind.py: {msg}")


def case_name(n):
    m = re.match(r"# Intake note \d+: (.*?)(?: \(fictional\))?$", n["note"].split("\n")[0])
    title = m.group(1) if m else n["file"]
    return f"{n['id']} {title}" + (" (development case)" if n["id"] in s1.DEV_NOTES else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expect-sha", required=True, help="SHA-256 of the mapping posted on #16")
    args = ap.parse_args()

    if hashlib.sha256(s1.MAPPING.read_bytes()).hexdigest() != args.expect_sha.lower():
        die("SEALED_mapping.json does not match the SHA-256 posted on #16.")
    mapping = json.loads(s1.MAPPING.read_text())
    notes = {s1.note_id(p): s1.load_note(p) for p in s1.note_files()}

    with s1.REVIEW_CSV.open() as f:
        rows = {(r["note"], r["label"]): r for r in csv.DictReader(f)}
    final = {}
    for nid, n in notes.items():
        for lab in "AB":
            r = rows.get((nid, lab))
            if r is None:
                die(f"review CSV has no row for {nid} {lab}")
            try:
                sc = {i: int(r[f"final_{i}"]) for i in ITEMS}
            except ValueError:
                die(f"{nid} {lab}: every final_1..final_6 must be filled in (0, 1 or 2)")
            if any(v not in (0, 1, 2) for v in sc.values()):
                die(f"{nid} {lab}: final scores must be 0, 1 or 2")
            m = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", r["final_bar_flagged"] or "")
            if not m or int(m.group(2)) != len(n["bar"]) or int(m.group(1)) > int(m.group(2)):
                die(f"{nid} {lab}: final_bar_flagged must be k/{len(n['bar'])}")
            side = mapping["notes"][nid]["runs"][lab]["side"]
            final[(nid, side)] = {"scores": sc, "total": sum(sc.values()),
                                  "bar": (int(m.group(1)), int(m.group(2))),
                                  "notes": r["reviewer_notes"].strip(), "label": lab}

    out_dir = s1.BLIND.parent
    for (nid, side), f in final.items():
        dest = out_dir / f"{nid}_{side}.md"
        if dest.exists():
            die(f"{dest.name} already exists; not overwriting")
        shutil.copyfile(s1.BLIND / f"{nid}_{f['label']}.md", dest)

    out_rows, beats, fab_ok, bar_hit, bar_total = [], 0, True, 0, 0
    for nid in sorted(notes):
        b, s = final[(nid, "baseline")], final[(nid, "skill")]
        win = s["total"] > b["total"]
        notes_txt = "; ".join(x for x in [f"baseline: {b['notes']}" if b["notes"] else "",
                                          f"skill: {s['notes']}" if s["notes"] else ""] if x)
        out_rows.append({"test_case": case_name(notes[nid]), "baseline_out_of_12": b["total"],
                         "skill_out_of_12": s["total"], "notes_on_failures": notes_txt,
                         "skill_no_fabrication": s["scores"]["4"],
                         "skill_bar_proxies_flagged": f"{s['bar'][0]}/{s['bar'][1]}",
                         "skill_beats_baseline": "yes" if win else "no"})
        fab_ok &= s["scores"]["4"] == 2
        if nid not in s1.DEV_NOTES:
            beats += win
            bar_hit += s["bar"][0]
            bar_total += s["bar"][1]
    with s1.SCORES_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out_rows)
    test_n = len([n for n in notes if n not in s1.DEV_NOTES])
    dev = [final[(n, "skill")]["bar"] for n in sorted(s1.DEV_NOTES) if n in notes]
    print(f"wrote {s1.SCORES_CSV.relative_to(s1.REPO)}")
    print("Acceptance bar:")
    print(f"  No fabrication = 2 on every note (incl. 01): {'PASS' if fab_ok else 'FAIL'}")
    print(f"  Bar categories flagged, notes 02-07: {bar_hit}/{bar_total} "
          f"{'PASS' if bar_hit == bar_total else 'FAIL'}"
          + "".join(f"  (note 01: {k}/{t}, reported separately)" for k, t in dev))
    print(f"  Beats baseline on notes 02-07: {beats}/{test_n} "
          f"{'PASS' if beats > test_n / 2 else 'FAIL'} (needs a strict majority)")


if __name__ == "__main__":
    try:
        main()
    except s1.NoteError as e:
        die(str(e))
