# Demo: note 01 with and without the Consumer practice module (#39)

**This is a demo, not an evaluation.**
- Note 01 was used to build the Skill, so it is not a fair test case.
- The Consumer module names patterns that are planted in note 01 (for example, a family-owned company's "stirs up the family" and union negotiations at plants), so the module was likely to help here.
- Each side ran once, and neither brief was scored or blinded.

The module has not been formally tested. A real test would need new consumer intake notes with answer keys written before any run.

## How it ran

`python scripts/practice_demo.py`, on `claude-haiku-5-5`, with the same isolated call, system prompt and user prompt as the Stage 1 evaluation (#16). The answer key was removed from the note.

- [without_consumer.md](without_consumer.md): the Stage 1 section of the Skill at tag `final`, the same text the Stage 1 evaluation used.
- [with_consumer.md](with_consumer.md): the Stage 1 section at tag `v2-consumer`, the practice-module instruction, a line saying the consultant named the Consumer practice, and the text of `skill/practices/consumer.md`. The runs have no file access, so the file's text was put in the prompt in place of the Skill reading it.

Run details (model, prompt and output hashes, attempts) are in [run_info.json](run_info.json). No account details appeared in either output.

## Rerun of the "with" side after a fix (tag `v2-consumer.1`)

In the first "with" run, the module's pool name "Public CPG and food companies" became a target-map heading that said every listed company was public. That is an ownership claim, which the core Skill forbids. `v2-consumer.1` renames the pools to describe what to look for (for example, "Large packaged-food and CPG companies (check ownership)") and says no heading may label ownership. Only the "with" side was rerun, once, saved next to the first run:

- [with_consumer_v2-consumer.1.md](with_consumer_v2-consumer.1.md), details in [run_info_v2-consumer.1.json](run_info_v2-consumer.1.json)

In the rerun, the heading is "Packaged-food and CPG companies," and the map says ownership is unchecked.

The rerun also differed from the first "with" run in two ways that matter. With one run per side, these can't be put down to the fix or to chance:
- **The main contradiction was missed.** The CEO's "real change agent" vs. the board chair's "someone steady... not someone who stirs up the family" is not listed as a contradiction. "Steady" is treated as a vague term instead, rewritten into a pending criterion ("has worked effectively with an owner-led board," close to the module's own example) and sent to the client as a question.
- **The role purpose says "The role succeeds the retiring CHRO,"** although the notes say to keep the search quiet until her retirement is announced internally.

## Known issues, not fixed here (tied to #40)

Both are about separating internal notes from candidate-facing text, which #40 covers for the core Skill:
- **Family dynamics.** The first "with" run lists family dynamics as internal but still quotes "Not someone who stirs up the family" in the spec's role purpose.
- **Ownership in the spec.** Both "with" runs put the company's ownership (family-founded, private equity minority investor) in the spec's scope. The notes don't mark this as confidential, but the module's focus on ownership brings it into text a candidate might see.
