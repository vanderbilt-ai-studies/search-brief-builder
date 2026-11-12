"""Run one full round (screen, then grade) in one command.

Not built yet. Build this in Claude Code after screen.py and grade.py work.

Plan:
    python scripts/run_round.py --round 0 --no-skill
    python scripts/run_round.py --round 1

- Runs screen.py then grade.py on the dev set. Both call `claude -p` with
  Jordyn's existing Claude Code sign-in (no API key). Before starting, check
  that `claude` is on the PATH and signed in, and stop with a clear message
  if not.
- Appends the round's numbers to results/improvement_log.csv.
- --final runs the no-Skill baseline and the final Skill on the held-out set.
"""

raise SystemExit("run_round.py is not built yet. See the docstring at the top of this file.")
