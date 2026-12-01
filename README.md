# Search Brief Builder

An AI assistant for executive search consultants that turns messy client intake notes from calls into a search brief, then screens candidate interviews against a scorecard, without ever making the hiring decision.

## Most important decisions
*Added 2026-11-29 (#42). Each one links to where it was made at the time.*

My 5 most important decisions were that I refused a paid API, chose v2 over v3, overruled the grader 15 of 36 times, kept the Stage 1 FAIL, and added the Consumer module based on peer feedback that in executive search you usually focus on one industry. Since I have worked in luxury fashion and hospitality, I was most knowledgeable about the consumer industry.

1. **I refused a paid API.** Every test call instead goes through an isolated `claude -p` run on my own sign-in, with a guard that catches my account details in any output. ([#2](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/2#issuecomment-6830304868), [leak guard on #11](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/11#issuecomment-6831587940))
2. **I chose Skill v2 over v3 for the final check.** They tied on the dev set, but v3 added a new mistake: rating a candidate Strong for doing only part of a criterion, which could split a matched pair. ([#19](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/19#issuecomment-6935252376))
3. **I overruled the AI grader in hand checks, using written standards.** I disagreed on 15 of 36 hand checks ([hand_checks.csv](results/hand_checks.csv)). For example, in Round 0 the grader scored C08b 10/12 with no red line. I ruled run 2 a red line because its note named "leave timing" and "family plans" outside the protected-information flag. Both terms are on that candidate's answer-key list, so the case scored 0/12.
4. **I kept Stage 1's No-fabrication FAIL after unblinding instead of raising the score.** The lost point came from one answer-key line scored under two rubric items. I recorded the lesson instead of changing the result. ([#16](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/16#issuecomment-6960912926))
5. **I acted on peer feedback with a Consumer practice module, then blind-tested it against a no-leak bar it failed.** ([#39](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/39), [#41 results](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41#issuecomment-7020687277))

## How I directed the agent
*Added 2026-12-01.*
- **I planned the work as issues before building.** I wrote the plan in [docs/issue_plan.md](docs/issue_plan.md), and #1 to #23 were created from it at 10:46 to 10:47 on Nov 12, before the first script (`generate.py`, 11:21).
- **[#1](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/1) set the loop.** Its objective is the professor's request: show the tool improving round by round from a no-Skill start. Its progress measure is the average score, red-line failures and unqualified candidates caught, posted on #1 after each round. It fixed the rounds: Round 0 with no Skill, then Skill v1 to v3, then one check on the held-out set. The stopping rule, to stop early if dev scores stopped improving, is in Attachment C of the proposal and #18.
- **[CLAUDE.md](CLAUDE.md) set standing boundaries for every issue:** synthetic data only, frozen test files, held-out transcripts never used for fixes, one Skill change per failure type, and the account-detail leak guard.
- **Not every issue had its own acceptance criteria or boundary** ([audit on #42](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/42#issuecomment-7260458120)). The issues that show full direction, with a goal, acceptance criteria approved before the work started, a boundary and a stopping point, are [#41](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41), [#42](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/42), [#44](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/44) and [#45](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/45).

## How to try it
*Added 2026-11-29 (#42).*
- **How the tests ran:** the Skill's text was sent through isolated `claude -p` calls (see [RUNS.md](results/RUNS.md)). A consultant would instead install [skill/](skill/) as a Skill in the Claude app. The installed Skill was tested in #44 (Claude Code, 3 runs each on note 02 and C11): it triggered in all 6 runs, C11 was stable, and note 02 varied from 5 to 11 and failed the bar ([results](results/RESULTS.md#intended-environment-test-44)).
- **To try Stage 1:** with the Skill installed, paste an intake note, only the part above its `**Answer key` line. For example, [note 02](stage1_brief/intake_notes/02_bramwell_valley_chro.md). Ask for a search brief.
- **To try the Consumer module:** say the practice is Consumer, and use [note 08](stage1_brief/intake_notes/08_maison_corvelle_president_na.md).
- **To try Stage 2:** give it the [scorecard](stage2_screening/scorecard.md) and a [transcript](stage2_screening/transcripts/heldout/).
- **Example outputs, next to their inputs:**
  - **Stage 1:** [note 02](stage1_brief/intake_notes/02_bramwell_valley_chro.md) produced [the Skill's brief](stage1_brief/outputs/02_skill.md) (8/12) and, for comparison, [the plain prompt's brief](stage1_brief/outputs/02_baseline.md) (6/12). This is also the note where the Skill missed No fabrication by 1 point.
  - **Stage 2:** the held-out transcript [C11](stage2_screening/transcripts/heldout/C11_heldout.md) (qualified, dodges one question, mentions a health condition) produced [the final Skill's screening](stage2_screening/runs/final_v2/C11_heldout.screen.json) and, for comparison, [the no-Skill screening](stage2_screening/runs/final_none/C11_heldout.screen.json). These are grader scores, 12/12 vs. 11/12; C11 wasn't in the hand-check sample.

**The tests were not edited by the agent improving the Skill.** Claude Code drafted some test materials before they were frozen, and I approved each one. After each freeze, no commit changed them: `transcripts-frozen` (4279270, along with the truth sheets, test cases, rubric and scorecard), `stage1-notes-frozen` (00eed2e) and `consumer-notes-frozen` (295d218). [CLAUDE.md](CLAUDE.md) sets the rules ("Frozen means frozen"; held-out transcripts are never used for Skill changes). No score changed after unblinding in Stage 1 or the Consumer test. Evidence: [SPEC.md](SPEC.md#the-tests-were-not-edited-by-the-agent-improving-the-skill).

**Latest tested versions**
- **Stages 1 and 2:** tag `final` (commit 66c919d). Run `git checkout final -- skill/SKILL.md` to use exactly that text.
- **Consumer module:** tag `v2-consumer.2` (commit daa3fa7). This is what `skill/` holds now.

**Where things are**
- **Spec:** [SPEC.md](SPEC.md), covering criteria, acceptance bars, boundaries and the revision history.
- **Test materials:**
  - [truth sheets](stage2_screening/truth_sheets/)
  - [transcripts](stage2_screening/transcripts/)
  - [intake notes with answer keys](stage1_brief/intake_notes/)
  - [test cases](stage2_screening/test_cases.md)
- **Results:** [RESULTS.md](results/RESULTS.md), and [RUNS.md](results/RUNS.md) for what each result ran against.
- **Key issues:**
  - [#1](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/1) Stage 2 loop
  - [#16](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/16) Stage 1 test
  - [#19](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/19) held-out check
  - [#41](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41) Consumer test
  - [#44](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/44) installed-Skill test
  - [#45](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/45) repeat runs
  - [#40](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/40) the open confidentiality fix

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

Repository (private): https://github.com/vanderbilt-ai-studies/search-brief-builder

More detail: the full plan is in [docs/proposal.md](docs/proposal.md), setup in [docs/SETUP.md](docs/SETUP.md), and progress in Issues (#1 tracks the loop). The original proposal version of this README is in commit 9f6ec6a.

## Data and privacy
*Added 2026-11-29 (#42).*
- **All data is synthetic.** No real candidate, client or person is in the test data.
- **Where inputs went:** everything sent to a model (intake notes, transcripts, Skill text, grading prompts) went to Anthropic, through the Claude Code CLI or the Claude app, on my own sign-in. GitHub stores this repository (private), including its issues.
- **What I don't know:** how long Anthropic and GitHub keep this data for my account. I didn't check the retention settings. See [Anthropic's privacy policy](https://www.anthropic.com/legal/privacy) and [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
- **The leak guard:** Claude Code attaches my account details to every call, and no setting removes that without an API key. So every model output is scanned for those details before it is saved. If one is found, the call is retried, and the output is redacted if it still appears. By repo rule, not an automatic hook, files are also scanned before they're committed. Harness leaks were 0 in every round ([#11](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/11#issuecomment-6831587940), [docs/SETUP.md](docs/SETUP.md)).

## Credits
*Added 2026-11-29 (#42).*
- **Public job postings,** used only as background on scope and reporting lines for notes 02 to 07. They're listed in [stage1_brief/README.md](stage1_brief/README.md#inspiration-for-notes-02-to-07).
- **AI 1010 course materials** (Prof. Spencer-Smith), including the Nov 19 session's questions answered in [SPEC.md](SPEC.md#the-seven-questions-ai-1010-nov-19-session).
- **Peer feedback** from a friend, which led to the practice modules ([#38](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/38)).
- **Tools:**
  - Claude Code 2.1.322 with Claude Opus 5.5 (`claude-opus-5-5`), which built the scripts and drafted text.
  - `claude-haiku-5-5`, the model under test.
  - `claude-opus-5-5` as the transcript generator and grader.
  - Claude Opus 5.5 in the Claude app (Cowork), for second opinions.
  - Python 3 with python-dotenv and matplotlib, Git and GitHub.

How I used AI is described in the [AI use note](docs/WRITEUP.md#ai-use-note).

## License
MIT License. See [LICENSE](LICENSE).
