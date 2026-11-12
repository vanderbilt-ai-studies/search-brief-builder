"""Step 2: generate synthetic interview transcripts from truth sheets.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/generate.py --truth-sheets stage2_screening/truth_sheets \
                               --out stage2_screening/transcripts

- Reads each truth sheet (skips _TEMPLATE.md).
- Writes two transcripts per case, one dev and one held-out, with different
  names and wording: C01_dev.md and C01_heldout.md.
- Numbers every line (L1, L2, ...) so the screener can cite evidence.
- Uses GENERATOR_MODEL from .env, with its own prompt, separate from the screener.
- Never overwrites an existing transcript. The sets are frozen after step 3.
"""

raise SystemExit("generate.py is not built yet. See the docstring at the top of this file.")
