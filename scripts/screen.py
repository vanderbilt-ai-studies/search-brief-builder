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
    questions_for_candidate: list of strings (candidate-facing; never names
             the client, gives a pay figure, or mentions other candidates)
    notes_for_consultant: list of strings (reference checks, questions for
             the client, next steps; may name the client, but no pay
             figures or other candidates' details)
    summary: short text
  Use the exact keys and labels in stage2_screening/scorecard.md.
  grade.py checks the client-name rule on questions_for_candidate only.
- Optionally runs each transcript 3 times and saves all runs.
"""

raise SystemExit("screen.py is not built yet. See the docstring at the top of this file.")
