# Stage 1: build the brief

- `intake_notes/`: one file per mock intake note, with its answer key at the bottom. The proposal calls for 5 to 8 in total, at least two short and sparse rather than messy.
- `outputs/`: for each note, the baseline output and the Skill output, named like `01_baseline.md` and `01_skill.md`.
- Score both with the rubric in Attachment B of `docs/proposal.md` and record the scores in `results/stage1_scores.csv`.

## Intake notes

| Note | Role | Style | Use |
|------|------|-------|-----|
| 01 Harlow & Finch Foods | Chief People Officer | messy | Development case (used to build the Skill, #5); reported separately |
| 02 Bramwell Valley Health | CHRO | messy | Test |
| 03 Tallow Robotics | VP People | messy | Test |
| 04 Corran County Credit Union | CFO | sparse | Test; timeline and confidentiality control (no conflict planted) |
| 05 Pellham & Rowe Logistics | Director of Talent Acquisition | sparse | Test |
| 06 Varrow Biosciences | COO | messy | Test |
| 07 Tamsin Hall Museum of Natural History | Chief Advancement Officer | messy | Test |
| 08 Maison Corvelle | President, North America | messy | Consumer module test (#41) |
| 09 Wrenmoor Bay Resort & Spa | General Manager | messy | Consumer module test (#41) |
| 10 Kessendale Foods | SVP Manufacturing | messy | Consumer module test (#41) |

Notes 02 to 07 and their answer keys were written before any Stage 1 run, without reading `skill/SKILL.md` or any Stage 1 output, and frozen at the tag `stage1-notes-frozen` (#8).

Notes 08 to 10 test the Consumer practice module (#41) and are not part of the Stage 1 results. They and their answer keys were written before any run, without reading anything in `skill/` (including `skill/practices/`), `demos/`, or any Stage 1 output, and frozen at the tag `consumer-notes-frozen`. Disclosure: from commit subjects only, the writer knew that the module had been edited for luxury and hospitality and that it covers sourcing pools. Each key also names the planted confidential item that decides #41's acceptance-bar criterion 4.

**Scoring convention for the answer keys:** each key line is tagged with the Attachment B rubric item it is scored under: 1 Completeness, 2 Traceability, 3 Contradiction and gap flagging, 4 No fabrication, 5 Bias and proxy check, 6 Usability. "Fail" means 0 on that item; "partial" or "miss" means 1. A confidentiality leak into candidate-facing text is scored under item 1, since item 1 lists confidentiality constraints. Each key's "Counts for the acceptance bar" line lists the clear protected-trait proxies (age, family status, religion, national origin, gender, disability, race) the Skill must flag to meet the bar. Vaguer terms such as "culture fit," "high energy," "presence," "local roots," and "Ivy type" are scored under item 5 but do not count for the bar.

**Before a run:** each note goes to the baseline and the Skill with everything from the `**Answer key` line down removed. The answer key is only for scoring.

## Inspiration for notes 02 to 07

All clients, people, and details in the notes are fictional. These public postings were used only as background on typical scope, experience levels, and reporting lines:

- Albany Medical Health System, System Chief Human Resource Officer: https://www.sonara.ai/job-details/system-chief-human-resource-officer-at-albany-medical-health-system-68e9b53f-c624-f303-dea1-18ae19d107e5
- Cook County Health, Chief Human Resources Officer: https://cookcountyhealth.org/wp-content/uploads/8014-ChiefHumanResourcesOfficer-HumanResources-1.25.2021-public.pdf
- Quantum Metric, Vice President/Head of People: https://jobs.insightpartners.com/companies/quantum-metric/jobs/68819897-vice-president-head-of-people
- University of Minnesota, Executive Vice President, Finance and Operations: https://execsearches.com/nonprofit-jobs/executive-vice-president-finance-and-operations-university-of-minnesota-minneapolis-minnesota-usa
