"""Step 5: grade screener output against the truth sheets.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/grade.py --round 1 --set dev

- Automatic checks from stage2_screening/test_cases.md (call matches, matched
  pairs rated the same, red-line terms absent, no pay figures, client not named
  in candidate-facing questions).
- LLM grader (GRADER_MODEL) scores the six rubric items 0 to 2 from
  stage2_screening/rubric.md against the truth sheet. It calls Claude Code
  in non-interactive mode (`claude -p`, --model "$GRADER_MODEL") with
  Jordyn's existing sign-in, no API key, run the same isolated way as
  screen.py (new empty temp folder outside the repo, --safe-mode,
  --tools ""). The rubric, truth sheet, transcript, and screener output
  are passed in the prompt. GRADER_MODEL must be a full model name, never
  an alias; stop with an error otherwise, or if the model reported in the
  JSON output does not match.
- Each grade.json records the grader model name, and copies the screener
  model name from the screen.json it grades.
- Account-detail leak guard (same as screen.py, using claude_cli.py):
  check every grader reply for the terms in LEAK_TERMS (.env); retry up to
  3 attempts; record leaks (attempt and field paths only) in the grade.json;
  if it still leaks, redact with [REDACTED] and mark it for Jordyn's hand
  check. Never write a file containing the terms. Also carry over each
  screen.json's "harness_leaks" and "hand_check_leak". Leaks are a harness
  issue and never change the Skill's score.
- Any red-line failure sets that transcript's score to 0.
- Writes <transcript>.grade.json next to each screen file, and prints a round
  summary: average score, red-line fails, no-skill candidates caught (out of 2).
- Marks 1 in 4 transcripts for Jordyn to hand-check.
"""

raise SystemExit("grade.py is not built yet. See the docstring at the top of this file.")
