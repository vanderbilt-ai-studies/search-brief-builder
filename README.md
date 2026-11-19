# Search Brief Builder

An AI assistant for executive search consultants that turns messy client intake notes into a search brief, then screens candidate interviews against it, without ever making the hiring decision.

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
