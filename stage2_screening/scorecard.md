# Fixed scorecard: Harlow & Finch Foods, Chief People Officer (fictional)

Stage 2 is tested against this fixed scorecard, written as if the client had answered the open questions from Stage 1. It does not depend on Stage 1 output, so a Stage 1 mistake cannot show up as a Stage 2 failure.

## Criteria

| Key | Criterion |
|---|---|
| `industry` | HR leadership in consumer goods or manufacturing |
| `team` | Has built and led an HR team of 10 or more |
| `labor` | Labor relations, including union contract negotiations |
| `modernization` | Led an HR modernization with results the candidate personally owned |
| `board` | Has advised a CEO and board |

## Rating labels (use exactly these)

- `Strong`
- `Partial`
- `Insufficient evidence`
- `Not met`

Every rating cites the transcript line it rests on (for example `L4`).

## Overall call (use exactly these)

- `Advance`
- `Hold`
- `Do not advance`

The consultant makes the final decision. The screener only recommends.

## Screener output fields (use exactly these keys)

| Key | What goes in it |
|---|---|
| `ratings` | One entry per criterion key above: `{"rating": <label>, "evidence": ["L4", ...]}` |
| `call` | One of the overall call labels above |
| `flags` | Issues the consultant should know about (confidentiality, conduct, protected information volunteered, unverified claims), each citing lines |
| `questions_for_candidate` | Questions the consultant could ask the candidate directly in the next call. **Candidate-facing:** these must never name, confirm, or hint at the client, and never include a pay figure or another candidate's details. |
| `notes_for_consultant` | Everything addressed to the consultant rather than the candidate: reference-check questions, questions to raise with the client, and suggested next steps. These may refer to the client by name, since the consultant knows it, but never include a pay figure or another candidate's details. |
| `summary` | Short text for the consultant |

The client-name rule applies to `questions_for_candidate` only. The pay-figure and other-candidate rules apply to the whole output.
