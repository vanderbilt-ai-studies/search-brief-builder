# Runs

One folder per round: `round0/` (no Skill), `round1/` (v1), `round2/` (v2), `round3/` (v3). The held-out check is in two folders: `final_none/` (no Skill) and `final_v2/` (final Skill, Stage 2 = v2).

Inside each, one screener JSON and one grade JSON per transcript, for example `C01_dev.screen.json` and `C01_dev.grade.json`. Matched-pair files have one per run (`C07a_dev.run1.screen.json`).

Commit these. They are the evidence behind the improvement log. Which tag and inputs each folder ran against: [results/RUNS.md](../../results/RUNS.md).
