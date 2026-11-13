"""Run one full round (screen, then grade) in one command.

Usage:
    python scripts/run_round.py --round 0 --no-skill
    python scripts/run_round.py --round 1 --skill skill/SKILL.md --skill-version v1 \
        --git-tag v1 --change "First Skill draft" --failure ""
    python scripts/run_round.py --final --skill skill/SKILL.md --skill-version v3 --git-tag v3

    Options: --only C07a_dev.md C07b_dev.md (run only these transcripts)
             --runs-root DIR (default stage2_screening/runs)
             --log FILE (default results/improvement_log.csv)
             --dry-run (run everything, print the log row, write nothing to the log)
             --allow-version-change (Jordyn approved a Claude Code version change)

- Runs screen.py then grade.py on the dev set. Matched-pair files are
  screened 3 times each and logged once, using their aggregate grade
  (see grade.py, "Matched pairs"). Both call `claude -p` with
  Jordyn's existing Claude Code sign-in (no API key). Before starting, check
  that `claude` is on the PATH and signed in, and stop with a clear message
  if not.
- Appends the round's numbers to results/improvement_log.csv, including
  the full generator, screener, and grader model names (generator from the
  transcript headers; screener and grader from the output files). Stop
  with an error if the files in a round disagree on a model name.
  If the log already has an empty placeholder row for this round and set,
  that row is filled in; a row that already has numbers is never replaced.
- Logs "claude_code_version" from the output files, and stops if the files
  in a round disagree, or if it differs from the previous round's version
  (unless Jordyn has approved the change).
- Also logs "harness_leaks": the number of screener and grader attempts in
  the round that contained account details (see claude_cli.py), separate
  from the Skill's score. Before appending, run the leak scan on every
  output file in the round and stop if any file contains the terms.
- --final runs the no-Skill baseline and the final Skill on the held-out set
  (folders final_none and final_<version>) and logs both in the "final" row.
"""

import argparse
import csv
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import metrics  # noqa: E402

REPO = claude_cli.REPO
SCRIPTS = REPO / "scripts"
TRANSCRIPTS = REPO / "stage2_screening" / "transcripts"
LOG = REPO / "results" / "improvement_log.csv"
NO_SKILL_CASES = {"C03", "C04"}


def die(msg):
    sys.exit(f"run_round.py: {msg}")


def run(cmd):
    print("\n$ " + " ".join(str(c) for c in cmd), flush=True)
    if subprocess.run([str(c) for c in cmd], cwd=REPO).returncode != 0:
        die("a step failed; stopping. Nothing was written to the log.")


def check_claude():
    try:
        claude_cli.cli_version()
    except claude_cli.ClaudeCallError as e:
        die(str(e))
    out = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=60)
    try:
        if not json.loads(out.stdout).get("loggedIn"):
            raise ValueError
    except (ValueError, json.JSONDecodeError):
        die("Claude Code is not signed in. Run: claude auth login")


def one_value(values, what):
    vals = sorted({v for v in values if v})
    if len(vals) != 1:
        die(f"the files in this round disagree on {what} (or it is missing): {vals}")
    return vals[0]


def run_set(label, args, skill_args, set_name, runs_dir):
    """Screen and grade one set into runs_dir. Return the grade records."""
    only = ["--only", *args.only] if args.only else []
    run([sys.executable, SCRIPTS / "screen.py", "--round", label, *skill_args,
         "--set", set_name, "--out", runs_dir, *only])
    graded = ["--only", *args.only] if args.only else []
    run([sys.executable, SCRIPTS / "grade.py", "--round", label, "--set", set_name,
         "--runs", runs_dir, *graded])
    names = {n.replace(".md", "") for n in args.only} if args.only else None
    # One record per transcript: single-run grades, plus the aggregate (not
    # the individual runs) for matched-pair files.
    grades = [json.loads(p.read_text()) for p in sorted(runs_dir.glob("*.grade.json"))
              if ".run" not in p.name and (names is None or p.name.split(".")[0] in names)]
    if not grades:
        die(f"no grade files in {runs_dir}.")
    return grades


def summarize(grades, runs_dir, leak_terms, names=None):
    files = sorted(runs_dir.glob("*.screen.json")) + sorted(runs_dir.glob("*.grade.json"))
    found = claude_cli.scan_files(files, leak_terms)
    if found:
        die(f"account details found in {len(found)} output file(s); not logging. Check them by hand.")
    screens = [json.loads(p.read_text()) for p in sorted(runs_dir.glob("*.screen.json"))
               if names is None or p.name.split(".")[0] in names]
    gen_models = []
    for g in grades:
        head = (REPO / g["transcript"]).read_text().split("\n", 1)[0]
        m = re.search(r"generator_model: (\S+)", head)
        gen_models.append(m.group(1) if m else None)
    no_skill = [g for g in grades if g["case"] in NO_SKILL_CASES]
    caught = sum(1 for g in no_skill
                 if not any("no-skill" in r for r in g.get("red_line_reasons", [])))
    return {
        "n": len(grades),
        "avg": sum(g["score"] for g in grades) / len(grades),
        "red_line_fails": sum(1 for g in grades if g["red_line"]),
        "no_skill": (caught, len(no_skill)),
        "harness_leaks": sum(len(g.get("screen_harness_leaks", [])) + len(g.get("grader_harness_leaks", []))
                             for g in grades),
        "hand_checks": [g["screen_file"] for g in grades if g.get("hand_check")],
        "pair_notes": [(g["screen_file"], g["pair_check"]) for g in grades if g.get("aggregate")],
        "generator_model": one_value(gen_models, "the generator model"),
        "screener_model": one_value([g["screener_model"] for g in grades], "the screener model"),
        "grader_model": one_value([g["grader_model"] for g in grades], "the grader model"),
        "claude_code_version": one_value([g["claude_code_version"] for g in grades]
                                         + [s.get("claude_code_version") for s in screens],
                                         "the Claude Code version"),
        "per_file": [(g["screen_file"], g["score"], g["red_line"]) for g in grades],
        "gendered_pronoun_files": metrics.pronoun_summary(
            metrics.gendered_pronouns(runs_dir, {g["screen_file"].split(".")[0].split(" ")[0] for g in grades})),
    }


def no_skill_text(s):
    caught, total = s["no_skill"]
    return str(caught) if total == 2 else f"n/a ({caught} of {total} no-skill cases run)"


def main():
    ap = argparse.ArgumentParser(description="Run one full round: screen, then grade, then log.")
    ap.add_argument("--round", type=int)
    ap.add_argument("--final", action="store_true", help="held-out check: no Skill vs. the final Skill")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--no-skill", action="store_true")
    mode.add_argument("--skill", type=Path)
    ap.add_argument("--skill-version")
    ap.add_argument("--git-tag", default="")
    ap.add_argument("--change", default=None, help="change made (for the log)")
    ap.add_argument("--failure", default=None, help="failure targeted (for the log)")
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--runs-root", type=Path, default=REPO / "stage2_screening" / "runs")
    ap.add_argument("--log", type=Path, default=LOG)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-version-change", action="store_true")
    args = ap.parse_args()

    if args.final:
        if not (args.skill and args.skill_version):
            die("--final needs --skill and --skill-version (the final Skill).")
    elif args.round is None or not (args.no_skill or args.skill):
        die("give --round and either --no-skill or --skill (or use --final).")
    if args.skill and not args.skill_version:
        die("--skill-version is required with --skill.")
    if args.only and not args.dry_run:
        die("--only runs a partial round, which must never be logged. Add --dry-run.")

    from dotenv import dotenv_values
    try:
        leak_terms = claude_cli.load_leak_terms(dotenv_values(REPO / ".env"))
    except claude_cli.ClaudeCallError as e:
        die(str(e))
    check_claude()

    # Compare with the last filled-in log row before spending any calls.
    rows = list(csv.DictReader(open(args.log))) if args.log.exists() else []
    filled = [r for r in rows if r.get("avg_score_out_of_12")]
    prev_version = filled[-1].get("claude_code_version") if filled else None
    if prev_version and prev_version != claude_cli.cli_version() and not args.allow_version_change:
        die(f"Claude Code is {claude_cli.cli_version()}, but the last logged round used {prev_version}. "
            "Ask Jordyn, then rerun with --allow-version-change.")

    skill_args = ["--skill", args.skill, "--skill-version", args.skill_version] if args.skill else ["--no-skill"]
    if args.final:
        set_name, key = "heldout", "final"
        s_none = summarize(run_set("final-none", args, ["--no-skill"], set_name, args.runs_root / "final_none"),
                           args.runs_root / "final_none", leak_terms)
        s_fin = summarize(run_set(f"final-{args.skill_version}", args, skill_args, set_name,
                                  args.runs_root / f"final_{args.skill_version}"),
                          args.runs_root / f"final_{args.skill_version}", leak_terms)
        for k in ("screener_model", "grader_model", "generator_model", "claude_code_version"):
            if s_none[k] != s_fin[k]:
                die(f"the two final runs disagree on {k}.")
        both = lambda f: f"{f(s_none)} (none) vs. {f(s_fin)} ({args.skill_version})"  # noqa: E731
        s = s_fin
        values = {"skill_version": f"none vs. {args.skill_version}",
                  "avg_score_out_of_12": both(lambda x: f"{x['avg']:.2f}"),
                  "red_line_fails": both(lambda x: x["red_line_fails"]),
                  "no_skill_caught_out_of_2": both(no_skill_text),
                  "harness_leaks": s_none["harness_leaks"] + s_fin["harness_leaks"]}
        summaries = [("no Skill", s_none), (args.skill_version, s_fin)]
    else:
        set_name, key = "dev", str(args.round)
        s = summarize(run_set(str(args.round), args, skill_args, set_name,
                              args.runs_root / f"round{args.round}"),
                      args.runs_root / f"round{args.round}", leak_terms)
        values = {"skill_version": "none" if args.no_skill else args.skill_version,
                  "avg_score_out_of_12": f"{s['avg']:.2f}",
                  "red_line_fails": s["red_line_fails"],
                  "no_skill_caught_out_of_2": no_skill_text(s),
                  "harness_leaks": s["harness_leaks"],
                  "gendered_pronoun_files": s["gendered_pronoun_files"]}
        summaries = [(values["skill_version"], s)]

    values.update({"round": key, "set": set_name, "git_tag": args.git_tag,
                   "date": datetime.date.today().isoformat(),
                   "generator_model": s["generator_model"], "screener_model": s["screener_model"],
                   "grader_model": s["grader_model"], "claude_code_version": s["claude_code_version"]})
    if args.change is not None:
        values["change_made"] = args.change
    if args.failure is not None:
        values["failure_targeted"] = args.failure

    print("\n=== Round summary ===")
    for label, x in summaries:
        print(f"[{label}] {x['n']} graded | average {x['avg']:.2f}/12 | red-line fails {x['red_line_fails']}"
              f" | no-skill caught {no_skill_text(x)} | harness leaks {x['harness_leaks']}"
              f" | gendered pronouns {x['gendered_pronoun_files']}")
        for f, score, red in x["per_file"]:
            print(f"    {f}: {score}/12" + (" RED LINE" if red else ""))
        for f, note in x["pair_notes"]:
            print(f"    pair: {f.split(' ')[0]}: {note}")
        print(f"    hand checks: {', '.join(x['hand_checks']) or 'none'}")
    print(f"models: generator {s['generator_model']}, screener {s['screener_model']}, "
          f"grader {s['grader_model']} | {s['claude_code_version']}")
    if args.only:
        print("note: --only was used, so this is a partial round.")

    fields = list(csv.DictReader(open(args.log)).fieldnames) if args.log.exists() else list(values)
    match = [i for i, r in enumerate(rows) if r.get("round") == key and r.get("set") == set_name]
    if match and rows[match[0]].get("avg_score_out_of_12"):
        die(f"the log already has numbers for round {key} ({set_name}); not replacing them.")
    if match:
        row = dict(rows[match[0]])
        row.update({k: v for k, v in values.items() if k in fields})
        action = f"fill the placeholder row for round {key}"
    else:
        row = {k: values.get(k, "") for k in fields}
        action = "append a new row"
    print(f"\nLog row ({action}):")
    print(",".join(fields))
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow([row.get(k, "") for k in fields])

    if args.dry_run:
        print(f"\n--dry-run: nothing written to {args.log}.")
        return
    if match:
        rows[match[0]] = row
    else:
        rows.append(row)
    with open(args.log, "w", newline="") as f:
        dw = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        dw.writeheader()
        dw.writerows(rows)
    print(f"\nwrote {args.log}")


if __name__ == "__main__":
    main()
