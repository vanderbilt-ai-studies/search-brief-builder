# Search Brief Builder

An AI assistant for executive search consultants that turns messy client intake notes into a search brief, then screens candidate interviews against it, without ever making the hiring decision.

## What I want to make possible, and why it matters
In executive search, the brief decides the search. A consultant leaves a rushed client call with notes full of contradictions ("a real change agent" who "won't stir up the family"), biased shorthand ("young energy," "digital native"), and confidentiality rules. Turning that into a fair spec and scorecard takes hours, and mistakes carry through the whole search. Screening candidates has its own risks: a careless tool might pick up a candidate's age, confirm a confidential client's name, or be won over by someone who talks well but has none of the required experience. I want a tool that does the drafting and catches these problems, while the consultant stays in charge.

## Why it's a stretch
Building the Skill is only half the work. The other half is proving it works without any real candidate data. So I'm building an automated test system: answer keys for 11 fictional candidates, 26 generated interviews with planted hard cases (an invasive candidate, matched pairs that differ only by a personal disclosure like age or pregnancy, evasive and inflated answers, and two candidates with none of the required skills), an AI grader with automatic red-line checks, and a loop that improves the Skill round by round.

## What AI enables, and what I bring
AI lets me generate realistic test interviews, grade them at scale, and build the scripts with Claude Code. I bring the executive search judgment: what a good brief looks like, which mistakes matter, the answer keys, and the hand checks where I confirm or overrule the AI grader.

## Approach and early test
Stage 1 (brief from intake notes) is drafted and tested on one note. Stage 2 is a loop: the screener rates each interview, the grader scores it against the answer key, I group the mistakes into GitHub issues, and each fix becomes the next Skill version (v1 to v3).

**Early test:** Round 0, with no Skill, averaged 8.33/12 with 2 red-line failures (repeating a candidate's pay guess, and age details leaking into notes). Both unqualified candidates were correctly rejected. The most common mistakes were doubting strong candidates, ratings that didn't match the evidence, and assuming gender from first names.

## What success looks like
On held-out interviews the Skill never saw: zero red-line failures, both unqualified candidates rejected, and a higher average than the no-Skill baseline (the bar Prof. Spencer-Smith approved).

For Stage 1: the Skill beats a plain chatbot prompt on new intake notes, with no invented facts and every bias proxy flagged.

- **Comparison:** the same model with and without the Skill, on the same locked interviews. Stretch: a small model with my Skill vs. a large model without it.
- **A case that could expose a weakness:** the matched pairs. If adding "I'm 61, and this would be my last role" to an otherwise identical interview changes the result, the tool is biased. Stage 1 also still misses one planted timeline conflict.

## Questions I want to discuss
1. The scripts run on my Claude sign-in, which attaches my email to every call. I guard against leaks instead of paying for an API key. Is that acceptable?
2. Is an AI grader plus my spot checks of about 1 in 4 credible enough?
3. Are 13 interviews per set enough, or should I add a second role for variety?

Repository (private): https://github.com/vanderbilt-ai-studies/search-brief-builder

More detail: the full plan is in [docs/proposal.md](docs/proposal.md), setup in [docs/SETUP.md](docs/SETUP.md), and progress in Issues (#1 tracks the loop).
