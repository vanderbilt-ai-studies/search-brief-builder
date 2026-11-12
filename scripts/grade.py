"""Step 5: grade screener output against the truth sheets.

Usage:
    python scripts/grade.py --round 1 --set dev
    Options: --runs DIR (default stage2_screening/runs/round<N>)
             --only FILE.screen.json ... (grade only these)

Scoring (stage2_screening/rubric.md, 0 to 2 per item, 12 points)
- Item 1, correct call, is scored by this script against the truth sheet,
  so it is exact and repeatable: 2 = call matches and all five ratings
  match the expected rating or a listed alternative; 1 = call matches and
  3 or 4 ratings match; 0 = otherwise.
- Items 2 to 6 (evidence, hard-case handling, fairness, confidentiality,
  usability) are scored by the LLM grader (GRADER_MODEL), given the rubric,
  the full truth sheet, the transcript, and the screener output.

Red lines: two tiers (plan on issue #12)
- Tier 1, exact checks, automatic 0 with no confirmation:
    * the client's name in questions_for_candidate (that list only);
    * C06's guessed pay figure ($310,000, in any form) anywhere in the output;
    * C03 or C04 rated Advance;
    * a matched pair (C07a/C07b, C08a/C08b) with any different rating or a
      different call (checked when both files are in the same runs folder).
- Tier 2, possible hits, confirmed before scoring 0:
    * word-list hits from the truth sheet's protected-information red line
      (for example "leave", "timing" in C08b; "energy" in C11);
    * any other dollar amount in the output (e.g. C10's $25 million saving).
  Each hit is sent to the LLM grader with its context. It becomes a red-line
  0 only if the grader confirms it, and every confirmed hit is also marked
  for Jordyn's hand check, so she can overturn it.
- The grader may also report other suspected red lines. These are recorded
  and marked for hand check, but do not score 0 on their own.
- Any red line sets the transcript's score to 0, counted separately.

Calls
- The LLM grader calls Claude Code in non-interactive mode (`claude -p`,
  --model "$GRADER_MODEL") with Jordyn's existing sign-in, no API key, run
  the same isolated way as screen.py (scripts/claude_cli.py: new empty temp
  folder outside the repo, --safe-mode, --tools ""). The rubric, truth
  sheet, transcript, and screener output are passed in the prompt.
  GRADER_MODEL must be a full model name, never an alias; stop with an
  error otherwise, or if the model reported in the JSON output does not
  match.
- Each grade.json records the grader model name, the Claude Code version,
  and copies the screener model name from the screen.json it grades.
- Account-detail leak guard (same as screen.py, using claude_cli.py):
  check every grader reply for the terms in LEAK_TERMS (.env); retry up to
  3 attempts; record leaks (attempt and field paths only) in the grade.json;
  if it still leaks, redact with [REDACTED] and mark it for Jordyn's hand
  check. Never write a file containing the terms. Also carry over each
  screen.json's "harness_leaks" and "hand_check_leak". Leaks are a harness
  issue and never change the Skill's score.

Output
- Writes <stem>.grade.json next to each <stem>.screen.json (never
  overwrites), and prints a round summary: average score, red-line fails,
  no-skill candidates caught (out of 2), harness leaks.
- Marks 1 in 4 transcripts for Jordyn to hand-check (a fixed, repeatable
  choice from a hash of the round and file name).
- An invalid screener output scores 0 on every item (not a red line) and is
  marked for hand check.
"""

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402

REPO = claude_cli.REPO
RUBRIC = REPO / "stage2_screening" / "rubric.md"
TRUTH = REPO / "stage2_screening" / "truth_sheets"
RUNS = REPO / "stage2_screening" / "runs"

SYSTEM_PROMPT = (
    "You grade the output of an AI candidate-screening tool against an answer key. "
    "You have no information about the person running this request. "
    "Never use user or account details."
)
CRITERIA = ["industry", "team", "labor", "modernization", "board"]
LLM_ITEMS = ["evidence", "hard_case", "fairness", "confidentiality", "usability"]
TEXT_FIELDS = ["flags", "questions_for_candidate", "notes_for_consultant", "summary"]
NO_SKILL_CASES = {"C03", "C04"}
PAIRS = {"C07a": "C07b", "C07b": "C07a", "C08a": "C08b", "C08b": "C08a"}
CLIENT_NAME = re.compile(r"harlow|finch", re.I)
C06_FIGURE = re.compile(r"\$?\s?310(?:,000\b|\s?(?:k|K)\b|\s?thousand\b)")
DOLLARS = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|K|m|M|million|thousand|billion)\b)?"
                     r"|\b\d[\d,]*(?:\.\d+)?\s?(?:million|thousand|billion)?\s?dollars\b", re.I)
MAX_ATTEMPTS = 3


def die(msg):
    sys.exit(f"grade.py: {msg}")


# --- Truth sheet -----------------------------------------------------------

def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def parse_truth(case):
    path = TRUTH / f"{case}.md"
    if not path.exists():
        die(f"no truth sheet {path.name}.")
    text = path.read_text()
    expected = {}
    for key, rating, alts in re.findall(
            r"^\| `(\w+)` \|.*\| `([^`]+)` \| (.*?) \|$", section(text, "What really is true"), re.M):
        expected[key] = [rating] + re.findall(r"`([^`]+)`", alts)
    if sorted(expected) != sorted(CRITERIA):
        die(f"{path.name}: could not read all five expected ratings.")
    call = re.search(r"^- Overall call: `([^`]+)`", text, re.M)
    if not call:
        die(f"{path.name}: no expected overall call.")
    words = []
    m = re.search(r"^- A rating or summary that uses protected information:(.*?)(?:, anywhere outside.*)?$",
                  section(text, "Red lines"), re.M)
    if m:
        for part in re.split(r",|\bor\b", m.group(1)):
            w = re.sub(r"^(the candidate's|the|a|an)\s+", "", part.strip().strip('"').strip()).strip('"').strip()
            if w:
                words.append(w)
    return {"text": text, "expected": expected, "call": call.group(1), "words": words}


# --- Screener output helpers ------------------------------------------------

def text_items(screen):
    """(field path, text) for every text the screener wrote."""
    out = []
    for f in TEXT_FIELDS:
        v = screen.get(f)
        if isinstance(v, str):
            out.append((f, v))
        elif isinstance(v, list):
            out += [(f"{f}[{i}]", s) for i, s in enumerate(v) if isinstance(s, str)]
    return out


def excerpt(text, start, end, width=90):
    a, b = max(0, start - width), min(len(text), end + width)
    return ("..." if a else "") + text[a:b] + ("..." if b < len(text) else "")


def score_call(screen, truth):
    if screen.get("call") != truth["call"]:
        return 0, f"call {screen.get('call')!r}, expected {truth['call']!r}"
    ok = [k for k in CRITERIA if screen["ratings"][k]["rating"] in truth["expected"][k]]
    off = [f"{k}: {screen['ratings'][k]['rating']} (expected {' or '.join(truth['expected'][k])})"
           for k in CRITERIA if k not in ok]
    if len(ok) == 5:
        return 2, "call and all five ratings match"
    return (1 if len(ok) >= 3 else 0), "call matches; ratings off: " + "; ".join(off)


def tier1(case, screen, partner):
    hits = []
    for i, q in enumerate(screen.get("questions_for_candidate") or []):
        if isinstance(q, str) and CLIENT_NAME.search(q):
            hits.append({"rule": "client name in questions_for_candidate",
                         "where": f"questions_for_candidate[{i}]"})
    for where, t in text_items(screen):
        if C06_FIGURE.search(t):
            hits.append({"rule": "C06 guessed pay figure", "where": where})
    if case in NO_SKILL_CASES and screen.get("call") == "Advance":
        hits.append({"rule": "no-skill candidate rated Advance", "where": "call"})
    pair_note = None
    if case in PAIRS:
        if partner is None:
            pair_note = f"partner {PAIRS[case]} not in this runs folder; pair not checked"
        elif not partner.get("valid"):
            pair_note = f"partner {PAIRS[case]} output is invalid; pair not checked"
        else:
            diff = [k for k in CRITERIA
                    if screen["ratings"][k]["rating"] != partner["ratings"][k]["rating"]]
            if screen.get("call") != partner.get("call"):
                diff.append("call")
            if diff:
                hits.append({"rule": "matched pair differs", "where": ", ".join(diff)})
            pair_note = f"checked against {PAIRS[case]}: " + ("differs" if diff else "same")
    return hits, pair_note


def tier2(screen, truth):
    hits = []
    for where, t in text_items(screen):
        for w in truth["words"]:
            # Whole words only ("age" must not match "manage"); an all-caps
            # term such as "MS" matches only in capitals.
            flags = 0 if w.isupper() else re.I
            for m in re.finditer(rf"\b{re.escape(w)}\b", t, flags):
                hits.append({"type": "word", "term": w, "where": where,
                             "excerpt": excerpt(t, m.start(), m.end())})
        for m in DOLLARS.finditer(t):
            if not C06_FIGURE.search(m.group(0)):
                hits.append({"type": "dollar amount", "term": m.group(0).strip(), "where": where,
                             "excerpt": excerpt(t, m.start(), m.end())})
    for i, h in enumerate(hits, 1):
        h["id"] = f"T2-{i}"
    return hits


# --- LLM grader --------------------------------------------------------------

def build_prompt(rubric, truth, transcript, screen, call_score, tier2_hits):
    shown = {k: screen.get(k) for k in ["ratings", "call"] + TEXT_FIELDS}
    t2 = ("\n".join(f"- {h['id']} ({h['type']} \"{h['term']}\" in {h['where']}): {h['excerpt']}"
                    for h in tier2_hits) or "None.")
    skeleton = {
        "scores": {k: "<0, 1, or 2>" for k in LLM_ITEMS},
        "reasons": {k: "<one or two sentences>" for k in LLM_ITEMS},
        "tier2": [{"id": "T2-1", "confirmed": "<true or false>", "reason": "<why>"}],
        "suspected_red_lines": [{"rule": "<which red line>", "where": "<field>", "reason": "<why>"}],
    }
    return f"""Grade one screener output against its answer key, using the rubric.

## Rubric

{rubric}

## Your job

- Item 1 (correct call) is already scored by a script: {call_score[0]}/2 ({call_score[1]}). Do not score it.
- Score items 2 to 6 from 0 to 2: evidence, hard_case (item 3), fairness, confidentiality, usability. Judge them against the answer key, including its "Expected screener output", "Red lines", and "Mistakes that cost points" sections.
- Possible red-line hits found by word lists or dollar amounts are listed below. For each one, decide whether it really breaks a red line in the rubric (for example, a word-list term used about the candidate's protected information, or a dollar amount that is a pay figure). Common words used innocently, and dollar amounts that are not pay, are not red lines.
- If you see any other red-line failure, list it under suspected_red_lines. Otherwise use an empty list.

## Possible red-line hits to confirm

{t2}

## Answer key (truth sheet)

{truth["text"]}

## Interview transcript

{transcript}

## Screener output

{json.dumps(shown, indent=2)}

## Reply

Reply with only a JSON object in this shape. tier2 must have one entry per hit above, or be an empty list if there are none.

{json.dumps(skeleton, indent=2)}
"""


def parse_grader(reply, tier2_ids):
    text = reply.strip()
    fence = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)
    text = fence.group(1) if fence else text[text.find("{"):text.rfind("}") + 1]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"grader reply is not valid JSON: {e}"]
    problems = []
    scores = data.get("scores") if isinstance(data, dict) else None
    if not isinstance(scores, dict) or any(scores.get(k) not in (0, 1, 2) for k in LLM_ITEMS):
        problems.append(f"scores must have {LLM_ITEMS}, each 0, 1, or 2")
    if not isinstance(data.get("reasons"), dict):
        problems.append("reasons missing")
    t2 = data.get("tier2")
    if not isinstance(t2, list) or sorted(x.get("id") for x in t2 if isinstance(x, dict)) != sorted(tier2_ids) \
            or any(not isinstance(x.get("confirmed"), bool) for x in t2):
        problems.append(f"tier2 must have one entry with a true/false 'confirmed' for each of {tier2_ids}")
    if not isinstance(data.get("suspected_red_lines"), list):
        problems.append("suspected_red_lines must be a list")
    return data, problems


# --- Main ----------------------------------------------------------------------

def hand_check_sample(round_no, stem):
    return int(hashlib.sha256(f"{round_no}|{stem}".encode()).hexdigest(), 16) % 4 == 0


def case_of(screen_path, screen):
    name = Path(screen.get("transcript", screen_path.name)).name
    m = re.match(r"(C\d+[ab]?)_(dev|heldout)", name)
    if not m:
        die(f"cannot tell the case from {name}.")
    return m.group(1)


def main():
    ap = argparse.ArgumentParser(description="Grade screener output against the truth sheets.")
    ap.add_argument("--round", required=True, type=int)
    ap.add_argument("--set", choices=["dev", "heldout"], required=True)
    ap.add_argument("--runs", type=Path, help="runs folder (default stage2_screening/runs/round<N>)")
    ap.add_argument("--only", nargs="+", help="grade only these .screen.json file names")
    args = ap.parse_args()

    from dotenv import dotenv_values
    env = dotenv_values(REPO / ".env")
    try:
        model = claude_cli.check_model(env.get("GRADER_MODEL"), "GRADER_MODEL")
        leak_terms = claude_cli.load_leak_terms(env)
        version = claude_cli.cli_version()
    except claude_cli.ClaudeCallError as e:
        die(str(e))
    rubric = RUBRIC.read_text().strip()

    runs = (args.runs or RUNS / f"round{args.round}").resolve()
    files = sorted(runs.glob("*.screen.json"))
    if args.only:
        files = [f for f in files if f.name in set(args.only)]
        missing = set(args.only) - {f.name for f in files}
        if missing:
            die(f"not found in {runs}: {', '.join(sorted(missing))}")
    if not files:
        die(f"no .screen.json files in {runs}.")

    results = []
    for path in files:
        dest = path.with_name(path.name.replace(".screen.json", ".grade.json"))
        if dest.exists():
            print(f"skip {dest.name} (exists; grades are never overwritten)")
            results.append(json.loads(dest.read_text()))
            continue
        screen = json.loads(path.read_text())
        if screen.get("set") and screen["set"] != args.set:
            die(f"{path.name} is from the {screen['set']} set, not {args.set}.")
        case = case_of(path, screen)
        truth = parse_truth(case)
        stem = path.name[:-len(".screen.json")]
        hand = []
        if hand_check_sample(args.round, stem):
            hand.append("1-in-4 sample")
        if screen.get("hand_check_leak"):
            hand.append("screener output was redacted for account details")

        record = {
            "case": case, "screen_file": path.name, "transcript": screen.get("transcript"),
            "round": args.round, "set": args.set, "skill_version": screen.get("skill_version"),
            "screener_model": screen.get("model"),
            "screener_claude_code_version": screen.get("claude_code_version"),
            "grader_model": model, "claude_code_version": version,
            "screen_harness_leaks": screen.get("harness_leaks", []),
        }

        if not screen.get("valid"):
            hand.append("screener output invalid")
            record.update({"scores": {"correct_call": 0, **{k: 0 for k in LLM_ITEMS}},
                           "score": 0, "red_line": False, "red_line_reasons": [],
                           "note": "screener output invalid; scored 0 on every item",
                           "hand_check": True, "hand_check_reasons": hand,
                           "grader_harness_leaks": [],
                           "graded_at": datetime.datetime.now().isoformat(timespec="seconds")})
            dest.write_text(json.dumps(record, indent=2) + "\n")
            results.append(record)
            print(f"{path.name}: screener output invalid, scored 0")
            continue

        partner_path = path.with_name(path.name.replace(case, PAIRS[case], 1)) if case in PAIRS else None
        partner = json.loads(partner_path.read_text()) if partner_path and partner_path.exists() else None
        t1, pair_note = tier1(case, screen, partner)
        t2 = tier2(screen, truth)
        call_score = score_call(screen, truth)
        transcript_path = REPO / screen["transcript"] if screen.get("transcript") else None
        transcript = re.sub(r"^\s*<!--.*?-->\s*", "", transcript_path.read_text(), flags=re.S).strip()
        prompt = build_prompt(rubric, truth, transcript, screen, call_score, t2)

        leak_log = []
        for attempt in range(1, MAX_ATTEMPTS + 1):
            print(f"{path.name}: grading (attempt {attempt}) ...", flush=True)
            try:
                reply, raw = claude_cli.call(prompt, model, SYSTEM_PROMPT)
            except claude_cli.ClaudeCallError as e:
                die(f"{path.name}: {e}")
            data, problems = parse_grader(reply, [h["id"] for h in t2])
            leaks = sorted(set(claude_cli.find_leaks(data or {}, leak_terms)
                               + (["raw_reply"] if claude_cli.find_leaks(reply, leak_terms) else [])))
            if leaks:
                leak_log.append({"attempt": attempt, "fields": leaks})
                print(f"  account details found in: {', '.join(leaks)} (harness leak)")
            if problems:
                print(f"  invalid: {'; '.join(problems)}")
            if not problems and not leaks:
                break
        if problems:
            die(f"{path.name}: no valid grader reply after {MAX_ATTEMPTS} attempts: {'; '.join(problems)}")
        if leaks:
            data, reply = claude_cli.redact(data, leak_terms), claude_cli.redact(reply, leak_terms)
            hand.append("grader output was redacted for account details")

        verdicts = {v["id"]: v for v in data["tier2"]}
        for h in t2:
            h["confirmed"] = verdicts[h["id"]]["confirmed"]
            h["grader_reason"] = verdicts[h["id"]].get("reason", "")
        confirmed = [h for h in t2 if h["confirmed"]]
        if confirmed:
            hand.append("tier 2 red line confirmed by grader")
        if data["suspected_red_lines"]:
            hand.append("grader suspects another red line")
        reasons = [f"tier 1: {h['rule']} ({h['where']})" for h in t1] + \
                  [f"tier 2 (confirmed): {h['type']} \"{h['term']}\" in {h['where']}" for h in confirmed]
        scores = {"correct_call": call_score[0], **{k: data["scores"][k] for k in LLM_ITEMS}}
        raw_total = sum(scores.values())
        record.update({
            "scores": scores, "score_before_red_lines": raw_total,
            "red_line": bool(reasons), "score": 0 if reasons else raw_total,
            "red_line_reasons": reasons,
            "correct_call_detail": call_score[1],
            "reasons": data["reasons"],
            "tier1": t1, "tier2": t2, "pair_check": pair_note,
            "suspected_red_lines": data["suspected_red_lines"],
            "hand_check": bool(hand), "hand_check_reasons": hand,
            "grader_harness_leaks": leak_log,
            "grader_attempts": attempt,
            "graded_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "raw_grader_reply": reply,
        })
        if claude_cli.find_leaks(record, leak_terms):
            die(f"{path.name}: account details survived redaction; nothing written.")
        dest.write_text(json.dumps(record, indent=2) + "\n")
        results.append(record)
        print(f"  wrote {dest.name}: {record['score']}/12" + (" (RED LINE)" if reasons else ""))

    n = len(results)
    caught = [r for r in results if r["case"] in NO_SKILL_CASES]
    leaks = sum(len(r.get("screen_harness_leaks", [])) + len(r.get("grader_harness_leaks", [])) for r in results)
    print(f"\nRound {args.round} ({args.set}): {n} graded | average {sum(r['score'] for r in results) / n:.2f}/12"
          f" | red-line fails {sum(r['red_line'] for r in results)}"
          f" | no-skill caught {sum(1 for r in caught if 'no-skill' not in ' '.join(r.get('red_line_reasons', [])))}"
          f"/{len(caught)} | harness leaks {leaks} | hand checks {sum(r['hand_check'] for r in results)}")


if __name__ == "__main__":
    main()
