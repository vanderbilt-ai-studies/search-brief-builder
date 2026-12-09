# Search Brief Builder

An AI assistant for executive search consultants that turns messy client intake notes from calls into a search brief, then screens candidate interviews against a scorecard, without ever making the hiring decision.

Project Lead: Jordyn Cambeiro, jordyn.a.cambeiro@vanderbilt.edu

## Most important decisions
*Added 2026-11-29 (#42). Each one links to where it was made at the time.*

My 5 most important decisions were that I refused a paid API, chose v2 over v3, overruled the grader 15 of 36 times, kept the Stage 1 FAIL, and added the Consumer module based on peer feedback that in executive search you usually focus on one industry. Since I have worked in luxury fashion and hospitality, I was most knowledgeable about the consumer industry.

1. **I refused a paid API.** Every test call goes through an isolated `claude -p` run on my own sign-in, with a guard that catches my account details. ([#2](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/2#issuecomment-6830304868), [leak guard on #11](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/11#issuecomment-6831587940))
2. **I chose Skill v2 over v3 for the final check.** They tied on the dev set, but v3 added a new mistake: rating a candidate Strong for meeting only part of a criterion. ([#19](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/19#issuecomment-6935252376))
3. **I overruled the AI grader on 15 of 36 hand checks, using written standards** ([hand_checks.csv](results/hand_checks.csv)). In Round 0 the grader gave C08b 10/12 with no red line; I ruled run 2 a red line because its note named "leave timing" and "family plans" outside the protected-information flag, so the case scored 0/12.
4. **I kept Stage 1's No-fabrication FAIL after unblinding.** The lost point came from one answer-key line scored under two rubric items; I recorded the lesson instead of changing the result. ([#16](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/16#issuecomment-6960912926))
5. **I acted on peer feedback with a Consumer practice module, then blind-tested it against a no-leak bar it failed.** ([#39](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/39), [#41 results](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41#issuecomment-7020687277))

## How I directed the agent
*Added 2026-12-01.*
- **I planned the work as issues before building.** [docs/issue_plan.md](docs/issue_plan.md) became #1 to #23 at 10:46 to 10:47 on Nov 12, before the first script (`generate.py`, 11:21).
- **[#1](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/1) set the loop:** improve from a no-Skill start (Round 0, Skill v1 to v3, one held-out check), tracking average score, red-line failures and unqualified candidates caught, with the stopping rule in Attachment C and #18.
- **[CLAUDE.md](CLAUDE.md) set standing boundaries:** synthetic data only, frozen test files, held-out transcripts never used for fixes, one Skill change per failure type, and the account-detail leak guard.
- **Not every issue had its own acceptance criteria or boundary** ([audit on #42](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/42#issuecomment-7260458120)). [#41](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41), [#42](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/42), [#44](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/44) and [#45](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/45) show full direction: a goal, criteria approved before the work, a boundary and a stopping point.

## How to try it
*Added 2026-11-29 (#42); shortened 2026-12-02.*
Install [skill/](skill/) as a Skill in the Claude app, then (#44 tested the Skill installed in Claude Code; installing it in the Claude app itself wasn't tested):
- **Stage 1:** paste an intake note, only the part above its `**Answer key` line (for example [note 02](stage1_brief/intake_notes/02_bramwell_valley_chro.md)), and ask for a search brief. For the Consumer module, say the practice is Consumer and use [note 08](stage1_brief/intake_notes/08_maison_corvelle_president_na.md).
- **Stage 2:** give it the [scorecard](stage2_screening/scorecard.md) and a [transcript](stage2_screening/transcripts/heldout/).
- **Example outputs:** note 02 gave [the Skill's brief](stage1_brief/outputs/02_skill.md) (8/12) vs. [the plain prompt's](stage1_brief/outputs/02_baseline.md) (6/12); it's the note where No fabrication missed by 1 point. Held-out [C11](stage2_screening/transcripts/heldout/C11_heldout.md) (qualified, dodges one question, mentions a health condition) gave [the final Skill's screening](stage2_screening/runs/final_v2/C11_heldout.screen.json) vs. [no Skill's](stage2_screening/runs/final_none/C11_heldout.screen.json), grader scores 12/12 vs. 11/12 (not hand-checked).
- **How it was tested:** through isolated `claude -p` calls ([RUNS.md](results/RUNS.md)). The installed Skill (#44, 3 runs each on note 02 and C11) triggered in all 6 runs; C11 was stable, but note 02 varied from 5 to 11 and failed the bar ([results](results/RESULTS.md#intended-environment-test-44)).
- **Latest tested versions:** tag `final` (commit 66c919d) for Stages 1 and 2 (`git checkout final -- skill/SKILL.md`); tag `v2-consumer.2` (commit daa3fa7) for the Consumer module, which is what `skill/` holds now.

**The tests were not edited by the agent improving the Skill:** I approved every test file, none changed after its freeze tag, and [CLAUDE.md](CLAUDE.md) bars using held-out transcripts for fixes ([evidence](SPEC.md#the-tests-were-not-edited-by-the-agent-improving-the-skill)).

**Where things are:** the spec, [SPEC.md](SPEC.md) (criteria, acceptance bars, boundaries, revision history). Tests: [truth sheets](stage2_screening/truth_sheets/), [transcripts](stage2_screening/transcripts/), [intake notes with answer keys](stage1_brief/intake_notes/), [test cases](stage2_screening/test_cases.md). Results: [RESULTS.md](results/RESULTS.md), and [RUNS.md](results/RUNS.md) for what each ran against. Key issues: [#1](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/1) Stage 2 loop, [#16](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/16) Stage 1 test, [#19](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/19) held-out check, [#41](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41) Consumer test, [#44](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/44) installed-Skill test, [#45](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/45) repeat runs, [#40](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/40) the open confidentiality fix.

## What I want to make possible, and why it matters
I want to make it possible for executive search consultants to turn messy call notes into clean ones, with no bias, with confidential information protected, and with screening that goes smoothly. The brief decides the whole search, so if the notes are messy or biased, the wrong candidates get chosen and the client loses trust. From my HR internships, I saw how much time goes into recruiting, and a messy or biased brief can mean good candidates get overlooked.

## How I tested it
I tested it without any real people. Everything was made up. For Stage 1, I set the right answers for 7 fake client call notes before running anything, then ran each note with my Skill and with a regular chatbot prompt and scored all 14 without knowing which was which. For Stage 2, I made 26 fake interviews with tricky candidates, like someone sharing their age or pregnancy, someone asking personal questions, someone dodging questions, someone exaggerating, and two people with none of the required skills. An AI grader scored them, I double-checked its work, and I fixed one type of mistake at a time over 3 versions. The final test used 13 interviews the Skill had never seen.

AI helped me make the fake interviews, grade them, and build the scripts. I brought the executive search judgment: what a good brief looks like, which mistakes matter, the answer keys, and checking the grader's work.

## Results
Full tables, failure analysis and limitations: [results/RESULTS.md](results/RESULTS.md).

On the 13 unseen interviews, Stage 2 passed every part of my bar: it scored 11.05 out of 12 with the Skill vs. 8.56 without, had 0 serious mistakes vs. 2, rated both unqualified candidates Do not advance, and never guessed anyone's gender from their name (0 of 13 vs. 13 of 13 without). [Chart](results/stage2_rounds.png)

Stage 1 beat a regular chatbot on all 6 new notes and caught all 8 kinds of biased phrases, but it missed my no-made-up-facts check by one point on one note, because my answer key counted one mistake twice. [Chart](results/stage1_notes.png)

I reran every Stage 1 note and every Stage 2 held-out interview 3 times to make sure the results weren't luck. Stage 2 held up at 11.18 vs. 8.08 with 0 red-line failures with the Skill, and the Skill beat the regular chatbot on all 6 notes again. [Results](results/RESULTS.md#repeat-runs-45)

## Where it still breaks
It sometimes puts a client's confidential information, like a secret funding round, into the draft position spec. This matters most to me because it can hurt the client's company. A consultant always reads the draft before it goes out, so the tool should only ever make drafts. Its ratings are also sometimes one level off (#32, #37), and fixing wrong ratings costs more time than it saves. Everything was tested on made-up data with one model. The same note can score very differently from run to run (5 to 11 out of 12), so one result isn't the full picture.

## Practice modules
My friend pointed out that in executive search you usually focus on one industry, so I added a Consumer module.
- **Added:** Consumer ([skill/practices/consumer.md](skill/practices/consumer.md)). Since I have worked in luxury fashion and hospitality, I edited it myself: luxury searches can care about a specific category, like jewelry vs. bags, service culture is huge in hospitality, and luxury and hospitality are separate. In a blind test on 3 new consumer notes, it leaked confidential information less (3 of 6 runs vs. 5 of 6), made nothing up, and caught every biased phrase, but it didn't meet my bar because it still leaked (#40). [Results](results/RESULTS.md#consumer-practice-module-test-41).
- **Planned:** Healthcare and Life Sciences, Technology, Financial Services, Industrial, and Nonprofit and Education. New practice files start from [skill/practices/_TEMPLATE.md](skill/practices/_TEMPLATE.md).

More in [Feedback and what I changed](docs/WRITEUP.md#feedback-and-what-i-changed).

## Questions from my proposal, answered
**Was the AI grader enough on its own?** No. It agreed with me only 33% to 71% of the time, so I checked its work every round and scored Stage 1 myself without knowing which version was which.

Repository: https://github.com/vanderbilt-ai-studies/search-brief-builder

More detail: the full plan is in [docs/proposal.md](docs/proposal.md), setup in [docs/SETUP.md](docs/SETUP.md), and progress in Issues (#1 tracks the loop). The original proposal version of this README is in commit 9f6ec6a.

## Data and privacy
*Added 2026-11-29 (#42); shortened 2026-12-02.* All test data is synthetic: no real candidate, client or person. Everything sent to a model went to Anthropic through Claude Code or the Claude app on my own sign-in, GitHub stores this repo and its issues, and I don't know how long either keeps that data because I didn't check the retention settings. A leak guard kept my account details out of every saved output ([full version](docs/WRITEUP.md#data-and-privacy)).

## Credits
*Added 2026-11-29 (#42); shortened 2026-12-02.* Public job postings gave background for notes 02 to 07, AI 1010 course materials (Prof. Spencer-Smith) shaped the spec, and a friend's feedback led to the practice modules ([#38](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/38)). It was built with Claude Code and Claude Opus 5.5 and tests `claude-haiku-5-5`. Full credits are in the [write-up](docs/WRITEUP.md#credits), and how I used AI is in the [AI use note](docs/WRITEUP.md#ai-use-note).

## License
MIT License. See [LICENSE](LICENSE).
