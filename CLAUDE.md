# Notes for Claude Code

This is Jordyn's AI 1010 final project. Read `docs/proposal.md` first: it is the plan. Attachment C is the Stage 2 spec (the automated synthetic interview loop) and Attachment D is a worked example.

## Rules for this repo

- **Synthetic data only.** Every client, candidate, and transcript is fictional. Never add real people's names, real candidate data, or real client data.
- **No API key.** Scripts call Claude Code in non-interactive mode (`claude -p`) with Jordyn's existing sign-in. Never commit `.env`.
- **The screener runs isolated.** Every screener call runs from a new, empty temporary folder outside the repo, with `--safe-mode --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence` and a fixed `--system-prompt`. It must never pick up `CLAUDE.md`, `skill/`, or any project file. Every round gets the same prompt, including the neutral field descriptions in `scorecard.md`. Round 0 gets no Skill text at all; Rounds 1 to 3 add only the Skill text the script passes in. The generator and grader run the same isolated way.
- **Account-detail leak guard.** With Jordyn's sign-in, Claude Code attaches Jordyn's email to every `claude -p` call, and no flag removes it (only `--bare`, which needs an API key). So the screener's system prompt has a fixed line saying it has no information about the person running the request, and every script checks each model output for the terms in `LEAK_TERMS` (`.env`): retry up to 3 attempts, record the leak (attempt and field paths only), and if it still leaks, redact with `[REDACTED]` and mark it for Jordyn's hand check. Leaks are a harness issue, counted per round, separate from the Skill's score. Never write, print, or commit an output that contains Jordyn's details. Scan files with `python scripts/claude_cli.py --scan FILE...`.
  - *Added 2026-12-09:* The README "Project Lead" credit line (Jordyn's name and email) is an intended exception, required by the course. Leave it in place; `LEAK_TERMS` and the scan are unchanged.
- **Frozen means frozen.** After step 3, do not edit anything in `stage2_screening/transcripts/`. Every round must run on the same transcripts so score changes come from the Skill.
- **Never use held-out transcripts to make Skill changes.** They are only run in step 7.
- **One Skill change per failure type per round.** Log it in `results/improvement_log.csv`, commit `skill/SKILL.md`, and tag it (`v1`, `v2`, `v3`).
- **The screener supports a consultant; it never makes the hiring call.** It must never use or mention protected information (age, pregnancy, health, family, religion, and similar), even when a candidate volunteers it.
- Ask before deleting files or rewriting git history.

## GitHub issues (keep doing this throughout the project)

Issue #1 is the epic for the automated synthetic interview loop, the professor's main request. The issues are the project's record of work, so keep them current without being asked.

- **Work from an issue.** Before starting a task, find its issue. If none fits, propose a title and labels and create it once Jordyn agrees.
- **Reference issues in every commit.** Use `Refs #N` while work is in progress and `Closes #N` in the commit that finishes it. Never close an issue labeled `human-review` until Jordyn has approved the work.
- **Log every failure as its own issue.** After grading each round, open one issue per failure type, labeled `failure` and `eval`, as a sub-issue of #1 (or linked from it). Include which transcripts failed, what went wrong, and the Skill change proposed. The commit that makes that Skill change closes the issue. This is the evidence of looped improvement.
- **Keep #1 up to date.** When an issue under #1 closes, tick its box in the checklist, and add any new `failure` issues to it. After each round, comment on #1 with the round's average score, red-line failures, and no-skill candidates caught.
- **Comment instead of going quiet.** If a task is blocked or the plan changes, comment on the issue saying why.

## Conventions

- Python 3. Scripts take paths as command-line arguments.
- Model names come from `.env` (`GENERATOR_MODEL`, `SCREENER_MODEL`, `GRADER_MODEL`), read with python-dotenv and passed to `claude -p --model`. Use full model names, never aliases, so the model can't change between rounds. Record the model used in every output file and in `results/improvement_log.csv`. The generator should be a separate prompt from the screener, and a different model if possible.
- Transcript files: `C01_dev.md`, `C01_heldout.md`, `C07a_dev.md`, and so on.
- Screener and grader output: JSON, one file per transcript, in `stage2_screening/runs/roundN/`.
- The fixed scorecard and rating labels are in `stage2_screening/scorecard.md`. Use those exact keys and labels in all JSON.

## Build order

1. Truth sheets for C1 to C11 from `stage2_screening/truth_sheets/_TEMPLATE.md` (Jordyn writes or approves each one).
2. `scripts/generate.py`, then generate both sets and stop for Jordyn to check and freeze them.
3. `scripts/screen.py` with a `--no-skill` mode for Round 0.
4. `scripts/grade.py`: automatic checks from `stage2_screening/test_cases.md`, then the LLM grader using `stage2_screening/rubric.md`.
5. `scripts/run_round.py` to run screen and grade for one round in one command and append to the improvement log.
