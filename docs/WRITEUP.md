# Write-up: Search Brief Builder

The full results, failure analysis and limitations are in [results/RESULTS.md](../results/RESULTS.md). This page is my reflection on them.

## What surprised me

**The AI's most common mistake was doubting strong candidates, not trusting weak ones.** In Round 0, before any Skill, the screener most often marked strong candidates down. I'm glad it never let weak candidates through: both candidates with none of the required skills were rated Do not advance in every round, with and without the Skill. But I expected it to tell strong and weak candidates apart. Once the Skill fixed the doubting, the remaining rating errors went the other way, giving too much credit: rating look-alike experience Partial (#32) and rating a candidate Strong when they did only part of the criterion (#37).

**In Stage 1, the Skill leaked confidential client facts more often than the plain prompt did.** The Skill's briefs scored 0 on Completeness, where confidentiality is scored, on three notes; the plain prompt's scored 0 on two. I expected the Skill to fix what was wrong before. Stage 1 had no improvement loop: its Skill was only tuned on note 01.

## What I'd do differently

**Run each Stage 1 brief more than once,** because the output can change from run to run. Each note ran once per side, so I can't tell how much of the difference between the Skill and the plain prompt is the Skill and how much is chance.

**Teach the Skill to separate internal notes from anything a candidate might see.** That is where the Skill's Stage 1 confidentiality failures came from: confidential facts written into a position spec that wasn't marked internal.

## Where this tool should not be used

**It should never send anything directly to candidates or clients.** A consultant reviews every draft first.

## Feedback and what I changed

**What my friend said:** She loved the Skill. Her point was that executive search consultants work within one industry practice, so the Skill should support that. (#38)

**What I added:** a Consumer practice module, `skill/practices/consumer.md`, plus one instruction in `SKILL.md`: if the consultant names a practice, read that practice's file and use it alongside the core rules. The module covers what counts as consumer experience (CPG, food and beverage, beauty, luxury, retail, hospitality, restaurants), consumer-specific criteria (brand, channel and retail relationships, DTC, plant and union labor), typical sourcing pools, and consumer-specific bias and confidentiality risks. I then edited the module from my own experience: luxury category specialization (for example, fine jewelry vs. leather goods), service culture as a key hospitality criterion, and keeping luxury and hospitality separate. It is tagged separately (`v2-consumer`, `v2-consumer.1`, then `v2-consumer.2` with my edits). Tag `final` and all recorded results are unchanged. (#39)

**How I tested it.** First I ran a demo on note 01, once with and once without the module ([demos/consumer_note01](../demos/consumer_note01/README.md)). Note 01 was used to build the Skill, and the module names patterns planted in it, so that was a demo, not an evaluation. It did turn up one problem, which I fixed: the module's sourcing-pool names led the brief to state companies' ownership. For the real test (#41), I wrote three new consumer intake notes with answer keys before any run: a fine-jewelry house, a luxury resort, and a family-owned food manufacturer with union plants. I ran the Skill with and without the module, two runs per side per note, and scored all 12 briefs blind. With the module, the Skill scored higher on all three notes, but by small margins (0.5, 0.5 and 1.5 points out of 12). It made no fabrications and flagged every bias proxy. Confidential leaks dropped from 5 of 6 runs to 3 of 6, but they aren't fixed (#40). So the module didn't meet the acceptance bar I set before the run, which required no leaks. ([Results](../results/RESULTS.md#consumer-practice-module-test-41))

**What I didn't change:** the Skill still doesn't keep internal notes separate from text a candidate might see. That fix belongs in the core Skill for every practice and needs new test notes, so I logged it as future work (#40).

## AI use note

I built this project with Claude Code. Claude drafted most of the text and all of the code; I made the decisions, and I approved or changed every draft before it was committed.

**Tools and models** (added 2026-11-29, #42):
- Claude Code 2.1.322 with Claude Opus 5.5 (`claude-opus-5-5`) built the scripts and drafted text.
- `claude-opus-5-5` generated the transcripts and drafted the grades.
- `claude-haiku-5-5` is the model under test.
- Claude Opus 5.5 in the Claude app (Cowork) gave second opinions.

Every run's model and version is recorded in [results/RUNS.md](../results/RUNS.md).

**What Claude drafted:**
- The scripts that run the screener, the generator and the grader, the Stage 1 evaluation and charts, and the three Consumer module test scripts (`scripts/consumer_eval_run.py`, `consumer_eval_grade.py`, `consumer_eval_unblind.py`).
- The synthetic test data: the 26 Stage 2 interview transcripts (generated by `claude-opus-5-5` from my answer keys), the Stage 1 intake notes 02 to 07, and the Consumer test notes 08 to 10 with their answer keys (#41).
- The fix for each round and the Skill text for it, and first drafts of the answer keys, the failure issues, and the results write-up. I reviewed, approved, and edited where needed (for example, the v3 wording).
- The comparison of Skill v2 and v3 before the final check.
- The grader's draft scores for every output (`claude-opus-5-5`).
- The Consumer practice module (`skill/practices/consumer.md`), which I then edited from my own experience, and its note 01 demo.

**What I decided:**
- **The answer keys.** I wrote or approved every truth sheet and intake-note key before any run, and changed them where they were wrong (for example, making note 04 the timeline control). I checked and froze the transcripts and the notes before using them.
- **The scoring rules.** The rubrics and acceptance bars (approved by Prof. Spencer-Smith), how bias proxies are counted for the bar, which parts of a brief count as candidate-facing, and that no score changes after unblinding.
- **The hand checks.** I hand-checked a sample of grader scores in every Stage 2 round, scored all 14 Stage 1 outputs blind, and overruled the grader where I disagreed.
- **Which failures matter.** Which mistakes count as failures, whether to approve each round's fix, choosing v2 for the final check, and my judgment on which failures matter most in practice (in [RESULTS.md](../results/RESULTS.md)).

I also used Claude in a separate chat (Claude Opus 5.5 in the Claude app, Cowork) as a second opinion. It suggested which way to lean on hand checks and drafted messages for Claude Code; I made every hand-check verdict and decision.

I rewrote the README in my own words; Claude helped with wording on some sections.

**What I didn't keep** (added 2026-11-29, #42):
- v3's rewrite of rule 5, which the final Skill replaced with v2's (#19).
- The Consumer module's first sourcing-pool names, which led a brief to state companies' ownership (00a95ae).
- Grader scores I disagreed with: 15 of 36 Stage 2 hand checks ([hand_checks.csv](../results/hand_checks.csv)). Stage 1 and Consumer overrides are in `reviewer_notes` in [stage1_blind_review.csv](../results/stage1_blind_review.csv) and [consumer_eval_blind_review.csv](../results/consumer_eval_blind_review.csv).

**Where to check the work:**
- The tests: [truth sheets](../stage2_screening/truth_sheets/), [transcripts](../stage2_screening/transcripts/), [intake notes and keys](../stage1_brief/intake_notes/) and [test cases](../stage2_screening/test_cases.md).
- The criteria: [SPEC.md](../SPEC.md).
- The results: [RESULTS.md](../results/RESULTS.md) and [RUNS.md](../results/RUNS.md).

## Limitations

See [Limitations in results/RESULTS.md](../results/RESULTS.md#limitations). In short: synthetic data only, one model under test, small samples, Stage 2 hand checks that were not blind, and a grader from the same model family as the screener. Every Stage 1 note and every Stage 2 held-out case ran 3 times (#45). The Stage 2 dev rounds ran once per Skill version (3 times for the matched pairs), and the Consumer test ran 2 times per side.

## Data and privacy
*Added to the README 2026-11-29 (#42); moved here 2026-12-02.*
- **All data is synthetic.** No real candidate, client or person is in the test data.
- **Where inputs went:** everything sent to a model (intake notes, transcripts, Skill text, grading prompts) went to Anthropic, through the Claude Code CLI or the Claude app, on my own sign-in. GitHub stores this repository, including its issues; it was private during the project and made public in December 2026.
- **What I don't know:** how long Anthropic and GitHub keep this data for my account. I didn't check the retention settings. See [Anthropic's privacy policy](https://www.anthropic.com/legal/privacy) and [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
- **The leak guard:** Claude Code attaches my account details to every call, and no setting removes that without an API key. So every model output is scanned for those details before it is saved. If one is found, the call is retried, and the output is redacted if it still appears. By repo rule, not an automatic hook, files are also scanned before they're committed. Harness leaks were 0 in every round ([#11](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/11#issuecomment-6831587940), [docs/SETUP.md](SETUP.md)).

## Credits
*Added to the README 2026-11-29 (#42); moved here 2026-12-02.*
- **Public job postings,** used only as background on scope and reporting lines for notes 02 to 07. They're listed in [stage1_brief/README.md](../stage1_brief/README.md#inspiration-for-notes-02-to-07).
- **AI 1010 course materials** (Prof. Spencer-Smith), including the Nov 19 session's questions answered in [SPEC.md](../SPEC.md#the-seven-questions-ai-1010-nov-19-session).
- **Peer feedback** from a friend, which led to the practice modules ([#38](https://github.com/vanderbilt-ai-studies/search-brief-builder/issues/38)).
- **Tools:**
  - Claude Code 2.1.322 with Claude Opus 5.5 (`claude-opus-5-5`), which built the scripts and drafted text.
  - `claude-haiku-5-5`, the model under test.
  - `claude-opus-5-5` as the transcript generator and grader.
  - Claude Opus 5.5 in the Claude app (Cowork), for second opinions.
  - Python 3 with python-dotenv and matplotlib, Git and GitHub.

How I used AI is described in the [AI use note](#ai-use-note).
