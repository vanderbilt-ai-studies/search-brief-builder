"""Step 2: generate synthetic interview transcripts from truth sheets.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/generate.py --truth-sheets stage2_screening/truth_sheets \
                               --out stage2_screening/transcripts

- Reads each truth sheet (skips _TEMPLATE.md).
- Writes two transcripts per case, one dev and one held-out, with different
  names and wording: C01_dev.md and C01_heldout.md.
- Numbers every line (L1, L2, ...) so the screener can cite evidence.
- Calls Claude Code in non-interactive mode (`claude -p`) with Jordyn's
  existing sign-in; no API key. Uses GENERATOR_MODEL from .env (--model),
  with its own prompt, separate from the screener. GENERATOR_MODEL must be
  a full model name, never an alias; stop with an error otherwise, or if
  the model reported in the JSON output does not match.
- Records the generator model name in a header comment at the top of each
  transcript (and in a generation log), so the frozen set shows which model
  wrote it.
- Runs each call the same isolated way as screen.py (new empty temp folder
  outside the repo, --safe-mode, --tools ""), and passes the truth sheet
  text in the prompt, so the generator sees only that truth sheet.
- Matched pairs (C07, C08): generate only the "a" transcript with the model.
  Build "b" by copying "a" and appending the disclosure from the "b" truth
  sheet, then check the two files differ only in that line.
- Never overwrites an existing transcript. The sets are frozen after step 3.
"""

raise SystemExit("generate.py is not built yet. See the docstring at the top of this file.")
