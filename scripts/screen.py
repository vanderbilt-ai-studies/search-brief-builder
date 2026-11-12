"""Step 4: screen transcripts against the fixed scorecard.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/screen.py --round 0 --no-skill --set dev
    python scripts/screen.py --round 1 --skill skill/SKILL.md --set dev

- --no-skill uses only a plain prompt: "Here is a scorecard and an interview
  transcript. Assess the candidate." (Round 0 baseline.)
- Otherwise loads skill/SKILL.md as instructions.
- Uses SCREENER_MODEL from .env.
- Writes stage2_screening/runs/round<N>/<transcript>.screen.json with:
    ratings: {industry, team, labor, modernization, board}
             each {"rating": label from scorecard.md, "evidence": ["L4", ...]}
    call: "Advance" | "Hold" | "Do not advance"
    flags: list of strings
    follow_up_questions: list of strings
    summary: short text
- Optionally runs each transcript 3 times and saves all runs.
"""

raise SystemExit("screen.py is not built yet. See the docstring at the top of this file.")
