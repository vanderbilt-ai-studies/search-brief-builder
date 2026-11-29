# Search Brief Builder

An AI assistant for executive search consultants that turns messy client intake notes into a search brief, then screens candidate interviews against it, without ever making the hiring decision.

## Most important decisions
*Added 2026-11-29 (#42). Each one links to where it was made at the time.*
1. **I refused a paid API.** Every test call instead goes through an isolated `claude -p` run on my own sign-in, with a guard that catches my account details in any output. ([#2](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/2#issuecomment-6830304868), [leak guard on #11](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/11#issuecomment-6831587940))
2. **I chose Skill v2 over v3 for the final check.** They tied on the dev set, but v3 added a new mistake: rating a candidate Strong for doing only part of a criterion, which could split a matched pair. ([#19](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/19#issuecomment-6935252376))
3. **I overruled the AI grader in hand checks, using written standards.** I disagreed on 15 of 36 hand checks ([hand_checks.csv](results/hand_checks.csv)). For example, in Round 0 the grader scored C08b 10/12 with no red line. I ruled run 2 a red line because its note named "leave timing" and "family plans" outside the protected-information flag. Both terms are on that candidate's answer-key list, so the case scored 0/12.
4. **I kept Stage 1's No-fabrication FAIL after unblinding instead of raising the score.** The lost point came from one answer-key line scored under two rubric items. I recorded the lesson instead of changing the result. ([#16](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/16#issuecomment-6960912926))
5. **I acted on peer feedback with a Consumer practice module, then blind-tested it against a no-leak bar it failed.** ([#39](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/39), [#41 results](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/41#issuecomment-7020687277))

## How to try it
*Added 2026-11-29 (#42).*
- **How the tests ran:** the Skill's text was sent through isolated `claude -p` calls (see [RUNS.md](results/RUNS.md)). A consultant would instead install [skill/](skill/) as a Skill in the Claude app. That wasn't part of the tests.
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
  - [#40](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/40) the open confidentiality fix

## What I want to make possible, and why it matters
In executive search, the brief decides the search. A consultant leaves a rushed client call with notes full of contradictions ("a real change agent" who "won't stir up the family"), biased shorthand ("young energy," "digital native"), and confidentiality rules. Turning that into a fair spec and scorecard takes hours, and mistakes carry through the whole search. Screening candidates has its own risks: a careless tool might pick up a candidate's age, confirm a confidential client's name, or be won over by someone who talks well but has none of the required experience. I want a tool that does the drafting and catches these problems, while the consultant stays in charge.

## How I tested it
I tested it without any real candidate data. Everything is synthetic.
- **Stage 1 (brief):** 7 fictional intake notes, each with an answer key I wrote and froze before any run. Note 01 was used to build the Skill, so the real test is notes 02 to 07. Each note ran once with a plain chatbot prompt and once with the Skill, and I scored all 14 outputs blind.
- **Stage 2 (screening):** answer keys for 11 fictional candidates and 26 generated interviews with planted hard cases (an invasive candidate, matched pairs that differ only by a personal disclosure like age or pregnancy, evasive and inflated answers, and two candidates with none of the required skills). An AI grader with automatic red-line checks scored each round, I hand-checked a sample, and I logged each mistake as a GitHub issue. Each fix became the next Skill version (v1 to v3), using only the 13 dev interviews; the 13 held-out interviews were run once at the end.

AI let me generate the test interviews, grade them at scale, and build the scripts with Claude Code. I brought the executive search judgment: what a good brief looks like, which mistakes matter, the answer keys, and the hand checks where I confirmed or overruled the AI grader.

## Results
Full tables, failure analysis and limitations: [results/RESULTS.md](results/RESULTS.md).

**Stage 2: passed all three parts of the bar** Prof. Spencer-Smith approved, on held-out interviews the Skill never saw:
- 0 red-line failures with the Skill (v2), vs. 2 without it
- both unqualified candidates rated Do not advance
- average score 11.05/12 with the Skill vs. 8.56 without it

On the dev set, the average rose from 7.59 with no Skill (Round 0) to 11.38 with v2. [Chart](results/stage2_rounds.png)

**Stage 1: passed two of three parts of the bar.** The Skill beat the plain prompt on all 6 test notes and flagged all 8 planted bias proxies. It missed "no fabrication on every note" by 1 point on one note. That brief invented nothing; the point was lost because one answer-key line was scored under two rubric items. [Chart](results/stage1_notes.png)

## Where it still breaks
- **Stage 1:** it sometimes writes a client's confidential facts, like a fundraising round, into the position spec without marking it internal. This is the failure I think matters most, because it can hurt the client's company. A consultant always reads a spec before it goes to a candidate, so the tool should only ever produce drafts for review.
- **Stage 2:** the legal and ethical side is fixed on my test set, but rating accuracy is still open: it sometimes rates a candidate Partial or Strong when the evidence says otherwise (#32, #37). For now, it's a first draft I'd still check.

Limitations: synthetic data, one model under test (`claude-haiku-5-5`), one run per side in Stage 1, and Stage 2 hand checks that were not blind.

## Practice modules
Peer feedback pointed out that search consultants work within one industry practice, so the Skill now supports practice modules: if the consultant names a practice, the Skill reads that practice's file alongside its core rules.
- **Added:** Consumer ([skill/practices/consumer.md](skill/practices/consumer.md)). Tested on 3 new consumer intake notes (blind, 2 runs per side): with the module the Skill scored higher on all 3 notes by small margins, made no fabrications, and flagged every bias proxy; confidential leaks dropped from 5 of 6 runs to 3 of 6 but aren't fixed (#40). It didn't meet the acceptance bar I set before the run, which required no leaks. [Results](results/RESULTS.md#consumer-practice-module-test-41).
- **Planned:** Healthcare and Life Sciences, Technology, Financial Services, Industrial, and Nonprofit and Education. New practice files start from [skill/practices/_TEMPLATE.md](skill/practices/_TEMPLATE.md).

More in [Feedback and what I changed](docs/WRITEUP.md#feedback-and-what-i-changed).

## Questions from my proposal, answered
**Is an AI grader plus my spot checks credible enough?** Grader agreement on my hand checks ranged from 33% to 71%, so the grader alone wasn't enough. That's why I hand-checked a sample every Stage 2 round and scored all 14 Stage 1 outputs blind.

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
