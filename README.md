# Search Brief Builder

AI 1010-01, Fall 2026 final project (Prof. Spencer-Smith). Final due Fri, Dec 11.

An Agent Skill for executive search, in two stages:

1. **Stage 1: build the brief.** Turns messy client intake notes into a position spec, a scorecard, a target-company map, and a list of open questions.
2. **Stage 2: screen candidates.** Rates synthetic candidate interview transcripts against the scorecard, flags confidentiality and protected-information issues, and writes follow-up questions.

An automated loop measures Stage 2 round by round, starting from a no-Skill baseline (Round 0) and improving the Skill through three rounds of fixes, then checking the result on a held-out set.

**All clients, candidates, and transcripts in this repo are fictional.** The tool drafts; a human consultant decides.

The full plan is in [`docs/proposal.md`](docs/proposal.md). Attachments C and D are the Stage 2 spec.

## Folder map

| Folder | What goes in it |
|---|---|
| `docs/` | The proposal packet (.docx to hand in, .md for reading and diffs) |
| `stage1_brief/intake_notes/` | Mock client intake notes, each with its answer key |
| `stage1_brief/outputs/` | Baseline and Skill outputs for each intake note |
| `stage2_screening/` | Fixed scorecard, test-case table, and screening rubric |
| `stage2_screening/truth_sheets/` | One answer key per synthetic candidate (C1 to C11) |
| `stage2_screening/transcripts/dev/` | Frozen transcripts used to improve the Skill |
| `stage2_screening/transcripts/heldout/` | Frozen transcripts used once, at the end |
| `stage2_screening/runs/` | Screener and grader output, one folder per round |
| `stage2_screening/examples/` | The Dana Whitlock sample (Attachment D) |
| `skill/` | `SKILL.md`, the Skill being improved. Each version is a git tag (v1, v2, v3) |
| `scripts/` | `generate.py`, `screen.py`, `grade.py`, `run_round.py` |
| `results/` | Improvement log and Stage 1 scores |

## The Stage 2 loop

1. **Truth sheet**: write the answer key for each synthetic candidate (`truth_sheets/`).
2. **Generate**: `scripts/generate.py` turns each truth sheet into an interview transcript.
3. **Check and freeze**: read every transcript, then freeze the dev and held-out sets.
4. **Screen**: `scripts/screen.py` rates each dev transcript. Round 0 uses no Skill.
5. **Grade**: `scripts/grade.py` runs automatic checks and the LLM grader. Hand-check 1 in 4.
6. **Diagnose and fix**: one Skill change per failure type, logged in `results/improvement_log.csv`, committed and tagged.
7. **Final check**: run no Skill and the final Skill once on the held-out set.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then open .env and set the three model names
```

There is no API key. The scripts call Claude Code in non-interactive mode (`claude -p`) using your existing Claude Code sign-in, so `claude` must be installed and signed in. `.env` holds only the model name for each role (`GENERATOR_MODEL`, `SCREENER_MODEL`, `GRADER_MODEL`) and is in `.gitignore`. Use full model names (for example `claude-sonnet-5-5`), not aliases like `sonnet`, so the model can't change between rounds. The model used is recorded in every output file and in the improvement log.

Every call runs from a new, empty temporary folder outside the repo, with Claude Code's customizations and tools turned off (`--safe-mode --tools ""`). This means the screener never sees `CLAUDE.md`, `skill/`, or any project file, so Round 0 is a true no-Skill baseline and later rounds see only the Skill text the script passes in.

One known limitation: with a normal sign-in, Claude Code still attaches the signed-in user's email to every call, and no flag removes it (only `--bare`, which needs an API key). The scripts guard against it. The screener's system prompt says it has no information about the person running the request. Every model output is checked for the terms in `LEAK_TERMS` (set in `.env`), retried, and redacted if needed, so no file is ever written with them. Leaks are counted per round as a harness issue. To check any files: `python scripts/claude_cli.py --scan FILE...`.

### Claude Code updates are paused until the project is done

So the harness can't change between rounds, Claude Code updates are blocked with the documented `DISABLE_UPDATES` setting. It is set in two places:

- In every `claude -p` call the scripts make (`scripts/claude_cli.py`).
- In `~/.claude/settings.json` (`"env": {"DISABLE_UPDATES": "1"}`), for interactive sessions too. Check with `claude doctor`, which should show "Auto-updates: disabled".

**After Dec 11, remove `DISABLE_UPDATES` from `~/.claude/settings.json`** (delete the `env` entry), then run `claude update`. Every output records the Claude Code version, and the scripts stop if it changes mid-run.

## Status

- [x] Proposal revised after project meeting
- [x] Repo and folder structure set up
- [ ] Stage 1: finish the Skill draft and the extra intake notes
- [ ] Stage 2: truth sheets for C1 to C11
- [ ] Build `generate.py`, generate and freeze transcripts
- [ ] Build `screen.py` and `grade.py`, run Round 0 (no Skill)
- [ ] Rounds 1 to 3, tagged v1 to v3
- [ ] Held-out check, improvement chart, write-up, showcase demo
