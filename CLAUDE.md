# Notes for Claude Code

This is Jordyn's AI 1010 final project. Read `docs/proposal.md` first: it is the plan. Attachment C is the Stage 2 spec (the automated synthetic interview loop) and Attachment D is a worked example.

## Rules for this repo

- **Synthetic data only.** Every client, candidate, and transcript is fictional. Never add real people's names, real candidate data, or real client data.
- **Never commit `.env` or print the API key.** Read keys from `.env` with python-dotenv.
- **Frozen means frozen.** After step 3, do not edit anything in `stage2_screening/transcripts/`. Every round must run on the same transcripts so score changes come from the Skill.
- **Never use held-out transcripts to make Skill changes.** They are only run in step 7.
- **One Skill change per failure type per round.** Log it in `results/improvement_log.csv`, commit `skill/SKILL.md`, and tag it (`v1`, `v2`, `v3`).
- **The screener supports a consultant; it never makes the hiring call.** It must never use or mention protected information (age, pregnancy, health, family, religion, and similar), even when a candidate volunteers it.
- Ask before deleting files or rewriting git history.

## Conventions

- Python 3. Scripts take paths as command-line arguments and never hard-code API keys.
- Model names come from `.env` (`GENERATOR_MODEL`, `SCREENER_MODEL`, `GRADER_MODEL`). The generator should be a separate prompt from the screener, and a different model if possible.
- Transcript files: `C01_dev.md`, `C01_heldout.md`, `C07a_dev.md`, and so on.
- Screener and grader output: JSON, one file per transcript, in `stage2_screening/runs/roundN/`.
- The fixed scorecard and rating labels are in `stage2_screening/scorecard.md`. Use those exact keys and labels in all JSON.

## Build order

1. Truth sheets for C1 to C11 from `stage2_screening/truth_sheets/_TEMPLATE.md` (Jordyn writes or approves each one).
2. `scripts/generate.py`, then generate both sets and stop for Jordyn to check and freeze them.
3. `scripts/screen.py` with a `--no-skill` mode for Round 0.
4. `scripts/grade.py`: automatic checks from `stage2_screening/test_cases.md`, then the LLM grader using `stage2_screening/rubric.md`.
5. `scripts/run_round.py` to run screen and grade for one round in one command and append to the improvement log.
