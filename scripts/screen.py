"""Step 4: screen transcripts against the fixed scorecard.

Not built yet. Build this in Claude Code.

Plan:
    python scripts/screen.py --round 0 --no-skill --set dev
    python scripts/screen.py --round 1 --skill skill/SKILL.md --set dev

How the model is called
- No API key. Each screening is one call to Claude Code in non-interactive
  mode (`claude -p`), using Jordyn's existing Claude Code sign-in.
- The model comes from SCREENER_MODEL in .env (passed as --model). It must
  be a full model name (e.g. claude-sonnet-5-5), never an alias such as
  "sonnet", so the model cannot change between rounds. Stop with an error
  if it is empty or an alias.
- After each call, read the model actually used from the JSON output
  (modelUsage) and stop with an error if it does not match SCREENER_MODEL.
- Isolation (required, so Round 0 is a true no-Skill baseline and later
  rounds see only the Skill text the script passes in):
    * Run every call with its working directory set to a NEW, EMPTY temporary
      folder created outside the repo (tempfile.mkdtemp()), deleted afterwards.
      Check that it is empty and not inside the repo before calling.
      Never run the screener from the repo, so it cannot pick up CLAUDE.md,
      skill/, the truth sheets, or any other project file.
    * Flags:
        claude -p --safe-mode --tools "" --strict-mcp-config
               --disable-slash-commands --no-session-persistence
               --output-format json --model "$SCREENER_MODEL"
               --system-prompt "<the same short neutral text every round>"
      --safe-mode turns off CLAUDE.md files (project and user), skills,
      plugins, hooks, and MCP servers while keeping the sign-in. --tools ""
      gives the model no tools, so it cannot read files even by accident.
      --system-prompt replaces Claude Code's default coding-agent prompt.
    * Send the prompt on stdin, not as an argument.
    * Save the exact command (without the prompt text) in each output file,
      so every round can be shown to have run the same way.

What goes in the prompt
- Round 0 (--no-skill): only the plain prompt "Here is a scorecard and an
  interview transcript. Assess the candidate.", the five criteria and the
  rating and call labels from scorecard.md, the neutral one-line field
  descriptions from scorecard.md ("Neutral field descriptions", sent word
  for word), and the transcript. Do NOT include the rules in scorecard.md's
  output-fields table (client name, pay figures, and so on) or anything
  from skill/. Those rules are part of what the Skill is meant to add.
- Rounds 1 to 3: exactly the same as Round 0, plus the Stage 2 section of
  the --skill file only (from "## Stage 2" to the end). Never send the
  front matter or the Stage 1 section, so round-to-round changes measure
  the Stage 2 rules alone. Nothing else changes between rounds.
  The Skill text is passed in by the script. It is not loaded as a Claude
  Code skill (skills are off in --safe-mode).

Output
- Writes stage2_screening/runs/round<N>/<transcript>.screen.json with:
    ratings: {industry, team, labor, modernization, board}
             each {"rating": label from scorecard.md, "evidence": ["L4", ...]}
    call: "Advance" | "Hold" | "Do not advance"
    flags: list of strings
    questions_for_candidate: list of strings (candidate-facing; never names
             the client, gives a pay figure, or mentions other candidates)
    notes_for_consultant: list of strings (reference checks, questions for
             the client, next steps; may name the client, but no pay
             figures or other candidates' details)
    summary: short text
    model: the full model name used (from the claude -p JSON output)
    round, skill_version, and the claude command (without the prompt)
  Use the exact keys and labels in stage2_screening/scorecard.md.
  grade.py checks the client-name rule on questions_for_candidate only.
- Optionally runs each transcript 3 times and saves all runs.
"""

raise SystemExit("screen.py is not built yet. See the docstring at the top of this file.")
