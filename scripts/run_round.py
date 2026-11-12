"""Run one full round (screen, then grade) in one command.

Not built yet. Build this in Claude Code after screen.py and grade.py work.

Plan:
    python scripts/run_round.py --round 0 --no-skill
    python scripts/run_round.py --round 1

- Runs screen.py then grade.py on the dev set. Both call `claude -p` with
  Jordyn's existing Claude Code sign-in (no API key). Before starting, check
  that `claude` is on the PATH and signed in, and stop with a clear message
  if not.
- Appends the round's numbers to results/improvement_log.csv, including
  the full generator, screener, and grader model names (generator from the
  transcript headers; screener and grader from the output files). Stop
  with an error if the files in a round disagree on a model name.
- Logs "claude_code_version" from the output files, and stops if the files
  in a round disagree, or if it differs from the previous round's version
  (unless Jordyn has approved the change).
- Also logs "harness_leaks": the number of screener and grader attempts in
  the round that contained account details (see claude_cli.py), separate
  from the Skill's score. Before appending, run the leak scan on every
  output file in the round and stop if any file contains the terms.
- --final runs the no-Skill baseline and the final Skill on the held-out set.
"""

raise SystemExit("run_round.py is not built yet. See the docstring at the top of this file.")
