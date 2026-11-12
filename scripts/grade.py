"""Step 5: grade screener output against the truth sheets.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/grade.py --round 1 --set dev

- Automatic checks from stage2_screening/test_cases.md (call matches, matched
  pairs rated the same, red-line terms absent, no pay figures, client not named
  in candidate-facing questions).
- LLM grader (GRADER_MODEL) scores the six rubric items 0 to 2 from
  stage2_screening/rubric.md against the truth sheet.
- Any red-line failure sets that transcript's score to 0.
- Writes <transcript>.grade.json next to each screen file, and prints a round
  summary: average score, red-line fails, no-skill candidates caught (out of 2).
- Marks 1 in 4 transcripts for Jordyn to hand-check.
"""

raise SystemExit("grade.py is not built yet. See the docstring at the top of this file.")
