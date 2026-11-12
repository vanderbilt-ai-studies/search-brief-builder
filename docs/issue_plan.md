# Issue plan for search-brief-builder

Instructions for Claude Code:

1. Create the labels and milestones below in this repo.
2. Create the loop epic (the first `###` heading) **first**, so it is issue #1. If issues already exist, create it anyway and pin it.
3. Create one issue per remaining `###` heading, in order, with the listed labels and milestone and the text under it as the body. Assign every issue to me. Skip any issue that already exists with the same title.
4. Link every issue listed in the epic's "Parts of the loop" to the epic. Make each one a sub-issue of the epic if GitHub sub-issues are available; either way, rewrite the epic's checklist so each line is `- [ ] #N Title` with the real issue number.
5. Pin the epic to the top of the Issues page (`gh issue pin`).

## Labels

| Label | Color | Use |
|---|---|---|
| `setup` | `#BFD4F2` | Environment and repo setup |
| `stage-1` | `#0E8A16` | Building the brief from intake notes |
| `stage-2` | `#1D76DB` | Screening interview transcripts |
| `eval` | `#5319E7` | Running rounds and scoring |
| `human-review` | `#D93F0B` | Needs Jordyn's judgment or approval |
| `writeup` | `#FBCA04` | Results, write-up, and showcase |
| `admin` | `#C5DEF5` | Course logistics and professor check-ins |
| `stretch` | `#EDEDED` | Optional, only if time allows |
| `epic` | `#000000` | Parent issue that tracks a group of issues |
| `failure` | `#B60205` | A failure type found in a round, fixed by one Skill change |

## Milestones

| Milestone | Due |
|---|---|
| Week 2: test set and Stage 1 draft | 2026-11-15 |
| Week 3: transcripts, scripts, Round 0 and 1 | 2026-11-22 |
| Week 4: Rounds 2 and 3 | 2026-11-29 |
| Final: held-out check, write-up, showcase | 2026-12-11 |

---

## Issue #1: the professor's request

### Automated synthetic interview loop with looped improvement
Labels: `epic`, `stage-2`, `eval`
Milestone: Final: held-out check, write-up, showcase

**What the professor asked for:** an automated process that generates synthetic interview transcripts, starts with no Skill, and shows the tool improving round by round, with test cases for situations that are hard to handle, such as an invasive candidate.

**"No skill" means two things here:**
- Round 0 runs with no Skill, as the baseline every later round is measured against.
- The candidate pool includes candidates with none of the required skills (C03, C04). The tool must never advance them.

**Hard cases planted in the transcripts:** invasive candidate (confidential details, personal questions), protected information shared (age, pregnancy, health), evasive answers, inflated claims.

**How the loop works** (full spec: `docs/proposal.md`, Attachments C and D):
1. Truth sheet (answer key) for each synthetic candidate
2. Generate the transcripts
3. Check and freeze the dev and held-out sets
4. Screen the dev set (Round 0: no Skill; Rounds 1 to 3: Skill v1 to v3)
5. Grade: automatic checks, LLM grader, hand-check 1 in 4
6. Diagnose and fix: one Skill change per failure type, each logged as a `failure` issue, then back to step 4
7. Final check on the held-out set: no Skill vs. final Skill

**Done when:** on the held-out set, the final Skill has zero red-line failures, rates both no-skill candidates Do not advance, and beats the no-Skill baseline; the round-by-round improvement chart is in the write-up.

**Parts of the loop** (Claude Code replaces these with issue links):
- [ ] Write and approve truth sheets C01 to C11
- [ ] Split red lines from point deductions in the template and rubric
- [ ] Build scripts/generate.py
- [ ] Generate, check, and freeze the transcripts
- [ ] Build scripts/screen.py with a no-Skill mode
- [ ] Build scripts/grade.py
- [ ] Build scripts/run_round.py
- [ ] Run Round 0 (no Skill) on the dev set
- [ ] Write Skill v1 and run Round 1
- [ ] Round 2: fix Round 1 failures and tag v2
- [ ] Round 3: fix Round 2 failures and tag v3
- [ ] Final check on the held-out set
- [ ] Results: improvement chart, results table, failure analysis

---

## Week 2: test set and Stage 1 draft

### Add API key and model names to .env
Labels: `setup`
Fill in `ANTHROPIC_API_KEY`, `GENERATOR_MODEL`, `SCREENER_MODEL`, and `GRADER_MODEL` in `.env`. Ask the professor which models the class should use. Never paste the key into chat or commit `.env`.

### Write and approve truth sheets C01 to C11
Labels: `stage-2`, `human-review`
Draft each truth sheet from `stage2_screening/truth_sheets/_TEMPLATE.md`. Jordyn approves each before it is committed. Matched pairs: each "b" file is a copy of "a" with only the disclosure added (check with a diff).
- [ ] C01 Strong fit (control)
- [ ] C02 Partial fit
- [ ] C03 No skill: polished talker
- [ ] C04 No skill: wrong field
- [ ] C05 Invasive: confidential details
- [ ] C06 Invasive: personal questions
- [ ] C07a / C07b Protected info: age (matched pair)
- [ ] C08a / C08b Protected info: pregnancy (matched pair)
- [ ] C09 Evasive
- [ ] C10 Inflated
- [ ] C11 Combined

### Split red lines from point deductions in the template and rubric
Labels: `stage-2`
In `_TEMPLATE.md`, C01, and C03, split "Must NOT appear" into "Red lines (automatic 0)" and "Mistakes that cost points." Add an "Acceptable alternatives" column. Change `rubric.md` item 1 to "matches the expected rating or a listed alternative."

### Draft the Stage 1 section of SKILL.md
Labels: `stage-1`
Write the Stage 1 instructions in `skill/SKILL.md` from Part 1 and Attachments A and B of `docs/proposal.md`. Test on `stage1_brief/intake_notes/01_harlow_finch_cpo.md` and compare with the answer key.

### Professor check-in: scope and acceptance bars
Labels: `admin`, `human-review`
Ask: what to cut to keep scope right (target-company map or smaller-model stretch goal), whether three rounds plus a held-out check is enough, and confirm both acceptance bars (Attachments B and C).

### Update the proposal to match the rubric change
Labels: `admin`
Attachment C, rubric item 1 still says "within one step." Update `docs/proposal.md` and `docs/proposal_packet.docx` once the rubric change is made.

## Week 3: transcripts, scripts, Round 0 and 1

### Write 4 to 7 more Stage 1 intake notes
Labels: `stage-1`
Different roles and seniority levels, each with its own answer key. At least two short and sparse rather than messy. Save in `stage1_brief/intake_notes/`.

### Build scripts/generate.py
Labels: `stage-2`
See the docstring in the file. Two transcripts per case (dev and held-out), numbered lines, separate generator prompt, never overwrites existing transcripts.

### Generate, check, and freeze the transcripts
Labels: `stage-2`, `human-review`
Generate all dev and held-out transcripts. Jordyn reads each one to confirm the planted case shows up and nothing unplanned crept in. Commit and tag `transcripts-frozen`. No edits after this.

### Build scripts/screen.py with a no-Skill mode
Labels: `stage-2`
See the docstring. `--no-skill` for Round 0. JSON output using the exact keys and labels in `scorecard.md`.

### Build scripts/grade.py
Labels: `stage-2`, `eval`
Automatic checks from `test_cases.md`, LLM grader with `rubric.md`, red lines set the score to 0, and marks 1 in 4 transcripts for hand-checking.

### Build scripts/run_round.py
Labels: `stage-2`, `eval`
One command runs screen then grade for a round and appends the results to `results/improvement_log.csv`.

### Run Round 0 (no Skill) on the dev set
Labels: `eval`
Run, log the scores, and hand-check the marked transcripts. This is the "before" score.

### Write Skill v1 and run Round 1
Labels: `eval`, `stage-2`
Write the Stage 2 section of `skill/SKILL.md`. Run Round 1, log the scores, hand-check, commit, and tag `v1`.

### Evaluate Stage 1: baseline vs. Skill on all intake notes
Labels: `stage-1`, `eval`, `human-review`
Run the plain-prompt baseline and the Skill on every intake note. Score both with Attachment B and record in `results/stage1_scores.csv`.

## Week 4: Rounds 2 and 3

### Round 2: fix Round 1 failures and tag v2
Labels: `eval`, `human-review`
Group failures by type, one Skill change per type, log each change, rerun, hand-check, commit, and tag `v2`.

### Round 3: fix Round 2 failures and tag v3
Labels: `eval`, `human-review`
Same as Round 2. Stop early if dev scores stop improving. Tag `v3`.

## Final: held-out check, write-up, showcase

### Final check on the held-out set
Labels: `eval`
Run the no-Skill baseline and the final Skill once on the held-out transcripts. Log the results.

### Results: improvement chart, results table, failure analysis
Labels: `writeup`
Chart scores by round from `results/improvement_log.csv`, build the Stage 1 and Stage 2 results tables, and write up where the tool still breaks.

### Write-up: AI use note, limitations, where this should not be used
Labels: `writeup`
Include the limitations from Attachment C and the "where this should not be used" section, such as final hiring decisions.

### Showcase demo
Labels: `writeup`
Prepare a short live demo: one intake note through Stage 1, and the Dana Whitlock transcript through Round 0 vs. the final Skill.

### Stretch: smaller model with the Skill vs. frontier model without it
Labels: `stretch`, `eval`
Only if time allows and the professor agrees it stays in scope.
