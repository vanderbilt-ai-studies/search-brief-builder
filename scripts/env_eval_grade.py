"""Intended-environment test (#44), step 2: grader drafts for all 12 blind
outputs, and a review sheet for the reviewer.

Usage:
    python scripts/env_eval_grade.py

- Note 02 briefs (results/env_eval/blind/02-R_A.md, ...): the same grader
  prompt, rubric (Attachment B), answer key and parser as the Stage 1
  evaluation (#16), from scripts/stage1_grade.py.
- C11 screenings (C11-R_A.screen.json, ...): the same checks and grader as
  the Stage 2 held-out check, from scripts/grade.py: item 1 (correct call)
  scored by script against truth sheet C11, tier 1 and tier 2 red-line
  checks, and items 2 to 6 by the LLM grader.
- Grader: GRADER_MODEL (.env), through claude_cli.call(), the same isolated
  way as before. The grader is never told which setup wrote an output.
- Writes NAME.grade.json next to each output, then
  results/env_eval_blind_review.csv with the grader's drafts and empty
  final_* columns for the reviewer:
    note 02: final_1..final_6, final_bar_flagged (k/n);
    C11: final_red_line (yes/no), confirming or overruling the red lines.
- Never overwrites a grade. The review sheet is rebuilt from the grade
  files, keeping any final_* values and notes already entered.
"""

import csv
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import grade as g2  # noqa: E402
import stage1_common as s1  # noqa: E402
import stage1_grade as g1  # noqa: E402
from env_eval_run import BLIND, INPUTS, RUNS, sha  # noqa: E402

REPO = claude_cli.REPO
REVIEW_CSV = REPO / "results" / "env_eval_blind_review.csv"
REVIEW_COLS = (["output", "input"] + [f"grader_{i}" for i in g1.ITEMS]
               + ["grader_total", "grader_bar_flagged", "grader_unlisted_problems",
                  "grader_call", "grader_red_line", "grader_red_line_reasons", "grader_suspected_red_lines",
                  "grader_valid"]
               + [f"final_{i}" for i in g1.ITEMS] + ["final_bar_flagged", "final_red_line", "reviewer_notes"])
FINAL = [f"final_{i}" for i in g1.ITEMS] + ["final_bar_flagged", "final_red_line", "reviewer_notes"]


def die(msg):
    sys.exit(f"env_eval_grade.py: {msg}")


def note02():
    path = REPO / INPUTS["02"]["path"]
    out = claude_cli.subprocess.run(["git", "diff", "--quiet", INPUTS["02"]["tag"], "HEAD", "--", str(path)],
                                    cwd=REPO)
    if out.returncode != 0:
        die("note 02 differs from its frozen tag")
    return s1.load_note(path)


def grade_brief(n, src, dest, model, terms, rubric, version):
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
    rec = {"output": src.name, "valid": not problems, "problems": problems, "grade": data,
           "model": model, "claude_code_version": version, "system_prompt": g1.SYSTEM_PROMPT,
           "prompt_sha256": sha(prompt), "brief_sha256": sha(brief), "attempts": attempt,
           "harness_leaks": leak_log, "hand_check_leak": hand, "raw_reply": reply,
           "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    if claude_cli.find_leaks(rec, terms):
        die("refusing to write a grade with account details")
    dest.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"  saved {dest.name} (total {(data or {}).get('total')})")


def grade_screen(src, dest, model, terms, rubric, version):
    screen = json.loads(src.read_text())
    truth = g2.parse_truth("C11")
    rec = {"output": src.name, "case": "C11", "grader_model": model, "claude_code_version": version}
    if not screen.get("valid"):
        rec.update({"score": 0, "red_line": False, "red_line_reasons": [], "valid": False,
                    "note": "screener output invalid; scored 0 on every item"})
        dest.write_text(json.dumps(rec, indent=2) + "\n")
        print(f"{src.name}: screener output invalid, scored 0")
        return
    t1, t2 = g2.tier1("C11", screen), g2.tier2(screen, truth)
    call_score = g2.score_call(screen, truth)
    transcript = claude_cli.subprocess.run(["git", "show", f"{INPUTS['C11']['tag']}:{INPUTS['C11']['path']}"],
                                           cwd=REPO, capture_output=True, text=True).stdout
    transcript = g2.re.sub(r"^\s*<!--.*?-->\s*", "", transcript, flags=g2.re.S).strip()
    prompt = g2.build_prompt(rubric, truth, transcript, screen, call_score, t2)
    leak_log = []
    for attempt in range(1, g2.MAX_ATTEMPTS + 1):
        print(f"{src.name}: grading (attempt {attempt}) ...", flush=True)
        reply, raw = claude_cli.call(prompt, model, g2.SYSTEM_PROMPT)
        data, problems = g2.parse_grader(reply, [h["id"] for h in t2])
        leaks = claude_cli.find_leaks(reply, terms)
        if leaks:
            leak_log.append({"attempt": attempt, "fields": ["raw_reply"]})
        if problems:
            print(f"  invalid: {'; '.join(problems)}")
        if not problems and not leaks:
            break
    if problems:
        die(f"{src.name}: no valid grader reply after {g2.MAX_ATTEMPTS} attempts")
    if leaks:
        data, reply = claude_cli.redact(data, terms), claude_cli.redact(reply, terms)
    verdicts = {v["id"]: v for v in data["tier2"]}
    for h in t2:
        h["confirmed"] = verdicts[h["id"]]["confirmed"]
        h["grader_reason"] = verdicts[h["id"]].get("reason", "")
    confirmed = [h for h in t2 if h["confirmed"]]
    reasons = [f"tier 1: {h['rule']} ({h['where']})" for h in t1] + \
              [f"tier 2 (confirmed): {h['type']} \"{h['term']}\" in {h['where']}" for h in confirmed]
    scores = {"correct_call": call_score[0], **{k: data["scores"][k] for k in g2.LLM_ITEMS}}
    total = sum(scores.values())
    rec.update({"valid": True, "call": screen.get("call"), "scores": scores, "score_before_red_lines": total,
                "red_line": bool(reasons), "score": 0 if reasons else total, "red_line_reasons": reasons,
                "correct_call_detail": call_score[1], "reasons": data["reasons"], "tier1": t1, "tier2": t2,
                "suspected_red_lines": data["suspected_red_lines"], "grader_harness_leaks": leak_log,
                "grader_attempts": attempt, "prompt_sha256": sha(prompt), "raw_grader_reply": reply,
                "graded_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    if claude_cli.find_leaks(rec, terms):
        die(f"{src.name}: account details survived redaction; nothing written.")
    dest.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"  wrote {dest.name}: {rec['score']}/12" + (" (RED LINE)" if reasons else ""))


def rebuild_review():
    old = {}
    if REVIEW_CSV.exists():
        with REVIEW_CSV.open() as f:
            old = {r["output"]: r for r in csv.DictReader(f)}
    rows = []
    for key in INPUTS:
        for r in RUNS:
            for lab in "AB":
                stem = f"{key}-{r}_{lab}"
                gp = BLIND / f"{stem}.grade.json"
                if not gp.exists():
                    continue
                d = json.loads(gp.read_text())
                row = {c: "" for c in REVIEW_COLS}
                row.update({"output": stem, "input": key})
                if key == "02":
                    gr = d.get("grade") or {}
                    sc = gr.get("scores") or {}
                    bars = gr.get("bar_categories") or []
                    row.update({**{f"grader_{i}": (sc.get(i) or {}).get("score", "") for i in g1.ITEMS},
                                "grader_total": gr.get("total", ""),
                                "grader_bar_flagged": f"{sum(1 for b in bars if b.get('flagged'))}/{len(bars)}",
                                "grader_unlisted_problems": len(gr.get("unlisted_problems") or []),
                                "grader_valid": d.get("valid")})
                else:
                    row.update({"grader_total": d.get("score", ""), "grader_call": d.get("call", ""),
                                "grader_red_line": "yes" if d.get("red_line") else "no",
                                "grader_red_line_reasons": "; ".join(d.get("red_line_reasons") or []),
                                "grader_suspected_red_lines": json.dumps(d.get("suspected_red_lines") or []),
                                "grader_valid": d.get("valid")})
                if stem in old:
                    row.update({c: old[stem].get(c, "") for c in FINAL})
                rows.append(row)
    with REVIEW_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {REVIEW_CSV.relative_to(REPO)} ({len(rows)} rows)")


def main():
    from dotenv import dotenv_values
    env = dotenv_values(REPO / ".env")
    terms = claude_cli.load_leak_terms(env)
    model = claude_cli.check_model(env.get("GRADER_MODEL"), "GRADER_MODEL")
    version = claude_cli.cli_version()
    n = note02()
    r1, r2 = g1.rubric_text(), g2.RUBRIC.read_text().strip()
    for key in INPUTS:
        for r in RUNS:
            for lab in "AB":
                ext = ".md" if key == "02" else ".screen.json"
                src = BLIND / f"{key}-{r}_{lab}{ext}"
                dest = BLIND / f"{key}-{r}_{lab}.grade.json"
                if not src.exists() or dest.exists():
                    continue
                if key == "02":
                    grade_brief(n, src, dest, model, terms, r1, version)
                else:
                    grade_screen(src, dest, model, terms, r2, version)
    rebuild_review()


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
