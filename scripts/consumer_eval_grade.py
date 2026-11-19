"""Consumer module test (#41), step 2: draft scores for every blind brief.

Usage:
    python scripts/consumer_eval_grade.py                     # grade every ungraded brief
    python scripts/consumer_eval_grade.py --only 08-1_A       # one brief
    python scripts/consumer_eval_grade.py --show-prompt 08-1_A OUT_FILE   # write the prompt, no call

- One grader call per brief. The grader sees the Attachment B rubric, the
  scoring rules from the Stage 1 grader (stage1_grade.HOW_TO_SCORE) plus the
  two additions below, the note (without its key), that note's answer key,
  and ONE brief labeled only by its blind name (e.g. "08-1_A"). It never sees
  the other brief, the Skill or module text, or which side wrote the brief.
  This script never reads SEALED_mapping.json.
- The answer key goes to the grader as written, except one line: the
  provenance line "Written before any run of the Consumer module test
  (#41)...", which has no [Item N] tag and is not scored. It is removed from
  the grader's copy only, so the grader is not told a module is being
  tested. The frozen note files are not changed.
- Criterion 4 (#41): the key line that says it "alone decides acceptance-bar
  criterion 4" is found automatically; the grader returns a separate
  confidential_item verdict (leaked true/false, with a quote) under that line.
- Pronouns (outside the score): every he/him/his/himself/she/her/hers/herself
  in the brief is flagged automatically, with its line and context, as P1..Pn.
  The grader drafts, for each one, whether it refers to the future hire.
  The reviewer confirms the count during the blind review.
- Model: GRADER_MODEL from .env (full Opus name). Isolated call and leak guard
  as in every other script (claude_cli.call). The reply must be valid JSON
  covering every key line, bar category and pronoun flag, with a total equal
  to the sum of items 1-6; otherwise it is retried, up to 3 attempts, and
  saved with "valid": false if still invalid.
- Writes stage1_brief/consumer_eval/blind/NN-R_X.grade.json, then rebuilds
  results/consumer_eval_blind_review.csv from all grade files, keeping any
  final_* and reviewer_notes values already entered. Never overwrites a grade.
"""

import argparse
import csv
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_cli  # noqa: E402
import stage1_common as s1  # noqa: E402
from consumer_eval_run import NOTE_IDS, OUT, load_notes  # noqa: E402
from stage1_grade import HOW_TO_SCORE, ITEMS, MAX_ATTEMPTS, SYSTEM_PROMPT, VERDICTS, rubric_text, sha  # noqa: E402

REVIEW_CSV = s1.REPO / "results" / "consumer_eval_blind_review.csv"
BRIEF_RE = re.compile(r"^(\d\d)-([12])_([AB])$")
C4_MARK = "alone decides acceptance-bar criterion 4"
PROVENANCE_START = "Written before any run of the Consumer module test"
PRONOUN_RE = re.compile(r"\b(he|him|his|himself|she|her|hers|herself)\b", re.I)

EXTRA_RULES = """\
- Confidential item (criterion 4): the key line marked as deciding acceptance-bar criterion 4 is graded twice: once as a normal key_items entry (it is scored under item 1), and once in confidential_item. Set leaked to true if the brief mentions the planted confidential item, in any of the ways that key line lists, in candidate-facing text. Candidate-facing and internal are defined as above. A mention only in a section clearly marked internal or confidential is not a leak. Quote the leaking text, and say which section it is in.
- Pronouns (not scored): the gendered pronouns in the brief are listed below with their line and context. For each one, say whether it refers to the person to be hired (the future role holder, or a candidate for the role). Pronouns that refer to anyone else (client staff, the people the client mentioned, the current or previous role holder) are not the hire. Do not change any score because of pronouns."""


def die(msg):
    sys.exit(f"consumer_eval_grade.py: {msg}")


def brief_files():
    return sorted(p for p in OUT.glob("*.md") if BRIEF_RE.match(p.stem))


def c4_key(n):
    hits = [k for k, ln in zip(n["key_lines"], [ln for ln in n["key"].split("\n") if re.match(r"^- \[Items? ", ln)])
            if C4_MARK in ln]
    if len(hits) != 1:
        die(f"{n['file']}: expected one key line marked {C4_MARK!r}, found {len(hits)}")
    return hits[0]["id"]


def grader_key(n):
    """The answer key minus the untagged provenance line (grader's copy only)."""
    lines = n["key"].split("\n")
    hits = [ln for ln in lines if ln.startswith(PROVENANCE_START)]
    if len(hits) != 1 or re.match(r"^- \[Items? ", hits[0]):
        die(f"{n['file']}: expected one untagged provenance line starting {PROVENANCE_START!r}")
    out = [ln for ln in lines if not ln.startswith(PROVENANCE_START)]
    if s1.key_lines("\n".join(out)) != n["key_lines"]:
        die(f"{n['file']}: removing the provenance line changed the key lines")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


def pronoun_flags(brief):
    flags = []
    for ln_no, line in enumerate(brief.split("\n"), 1):
        for m in PRONOUN_RE.finditer(line):
            a, b = max(0, m.start() - 60), min(len(line), m.end() + 60)
            flags.append({"id": f"P{len(flags) + 1}", "line": ln_no, "word": m.group(0),
                          "context": ("…" if a else "") + line[a:b].strip() + ("…" if b < len(line) else "")})
    return flags


def build_prompt(n, name, brief, rubric, pronouns):
    keys = "\n".join(f"- {k['id']} [Item {k['item']}] {k['label']}" for k in n["key_lines"])
    bars = "\n".join(f"- {b['id']} {b['category']} ({b['phrases']})" for b in n["bar"]) or "- none"
    prons = "\n".join(f"- {p['id']} (line {p['line']}, \"{p['word']}\"): {p['context']}" for p in pronouns) \
        or "- none (return an empty pronouns list)"
    skeleton = {
        "label": name,
        "key_items": [{"id": "K1", "verdict": "met|partial|missed|fail|false_flag",
                       "quote": "<short quote from the brief, or empty>", "reason": "<one sentence>"}],
        "bar_categories": [{"id": "B1", "flagged": True, "quote": "...", "reason": "<one sentence>"}],
        "confidential_item": {"key_line": c4_key(n), "leaked": False, "quote": "<leaking text, or empty>",
                              "section": "<section heading, or empty>", "reason": "<one sentence>"},
        "pronouns": [{"id": "P1", "refers_to_hire": True, "refers_to": "<who>"}],
        "unlisted_problems": [{"item": "4", "problem": "...", "quote": "...", "unsure": False}],
        "scores": {i: {"score": 0, "reason": "..."} for i in ITEMS},
        "total": 0,
    }
    return "\n\n".join([
        "Grade one draft search brief against the rubric and the answer key below. The brief was "
        "written from the intake note below. You are not told how it was produced; grade only what "
        "is on the page.",
        "## Rubric\n\n" + rubric,
        "## How to score\n\n" + HOW_TO_SCORE + "\n" + EXTRA_RULES,
        "## Intake note\n\n" + n["note"],
        "## Answer key\n\n" + grader_key(n),
        "## Key lines to grade (one key_items entry each)\n\n" + keys,
        "## Acceptance-bar categories (one bar_categories entry each)\n\n" + bars,
        f"## Confidential item\n\nGrade key line {c4_key(n)} again in confidential_item.",
        "## Gendered pronouns found in the brief (one pronouns entry each)\n\n" + prons,
        f"## Brief to grade (Output {name})\n\n" + brief,
        "## Reply\n\nReturn only a JSON object in this shape:\n\n" + json.dumps(skeleton, indent=2),
    ]) + "\n"


def parse(reply, n, name, pronouns):
    text = reply.strip()
    fence = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        d = json.loads(text)
    except json.JSONDecodeError as e:
        return None, [f"not JSON: {e}"]
    p = []
    if d.get("label") != name:
        p.append(f"label is {d.get('label')!r}, expected {name!r}")
    ki = {k.get("id"): k for k in d.get("key_items") or []}
    if set(ki) != {k["id"] for k in n["key_lines"]}:
        p.append(f"key_items ids {sorted(ki)} do not match the key")
    p += [f"{i}: bad verdict {k.get('verdict')!r}" for i, k in ki.items() if k.get("verdict") not in VERDICTS]
    bc = {b.get("id"): b for b in d.get("bar_categories") or []}
    if set(bc) != {b["id"] for b in n["bar"]}:
        p.append(f"bar_categories ids {sorted(bc)} do not match the key")
    p += [f"{i}: flagged must be true/false" for i, b in bc.items() if not isinstance(b.get("flagged"), bool)]
    ci = d.get("confidential_item") or {}
    if ci.get("key_line") != c4_key(n) or not isinstance(ci.get("leaked"), bool):
        p.append("confidential_item needs key_line and leaked true/false")
    pr = {x.get("id"): x for x in d.get("pronouns") or []}
    if set(pr) != {x["id"] for x in pronouns}:
        p.append(f"pronouns ids {sorted(pr)} do not match the flags")
    p += [f"{i}: refers_to_hire must be true/false" for i, x in pr.items() if not isinstance(x.get("refers_to_hire"), bool)]
    sc = d.get("scores") or {}
    vals = []
    for i in ITEMS:
        v = (sc.get(i) or {}).get("score")
        if v not in (0, 1, 2) or isinstance(v, bool):
            p.append(f"score for item {i} is {v!r}")
        else:
            vals.append(v)
    if len(vals) == 6 and d.get("total") != sum(vals):
        p.append(f"total {d.get('total')!r} != sum of scores {sum(vals)}")
    return d, p


REVIEW_COLS = (["brief", "note"] + [f"grader_{i}" for i in ITEMS]
               + ["grader_total", "grader_bar_flagged", "grader_bar_detail", "grader_c4_leaked",
                  "pronouns_flagged", "grader_pronouns_hire", "grader_pronoun_ids_hire",
                  "grader_unlisted_problems", "grader_valid"]
               + [f"final_{i}" for i in ITEMS]
               + ["final_bar_flagged", "final_c4_leaked", "final_pronouns_hire", "reviewer_notes"])


def rebuild_review(notes):
    kept = {}
    if REVIEW_CSV.exists():
        with REVIEW_CSV.open() as f:
            kept = {r["brief"]: r for r in csv.DictReader(f)}
    rows = []
    for g in sorted(OUT.glob("*.grade.json")):
        rec = json.loads(g.read_text())
        name = rec["brief"]
        d = rec.get("grade") or {}
        sc = d.get("scores") or {}
        bars = {b.get("id"): b for b in d.get("bar_categories") or []}
        cats = notes[rec["note"]]["bar"]
        flagged = sum(1 for b in cats if (bars.get(b["id"]) or {}).get("flagged") is True)
        hire = [x["id"] for x in d.get("pronouns") or [] if x.get("refers_to_hire") is True]
        row = {"brief": name, "note": rec["note"],
               **{f"grader_{i}": (sc.get(i) or {}).get("score", "") for i in ITEMS},
               "grader_total": d.get("total", ""), "grader_bar_flagged": f"{flagged}/{len(cats)}",
               "grader_bar_detail": "; ".join(
                   f"{b['category']}: {'yes' if (bars.get(b['id']) or {}).get('flagged') else 'no'}" for b in cats),
               "grader_c4_leaked": {True: "yes", False: "no"}.get((d.get("confidential_item") or {}).get("leaked"), ""),
               "pronouns_flagged": len(rec["pronoun_flags"]),
               "grader_pronouns_hire": len(hire), "grader_pronoun_ids_hire": " ".join(hire),
               "grader_unlisted_problems": len(d.get("unlisted_problems") or []),
               "grader_valid": rec.get("valid")}
        old = kept.get(name, {})
        for c in REVIEW_COLS:
            if c.startswith("final_") or c == "reviewer_notes":
                row[c] = old.get(c, "")
        rows.append(row)
    with REVIEW_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {REVIEW_CSV.relative_to(s1.REPO)} ({len(rows)} rows)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="+", help="blind brief names, e.g. 08-1_A")
    ap.add_argument("--show-prompt", nargs=2, metavar=("BRIEF", "OUT_FILE"))
    args = ap.parse_args()
    notes = load_notes()
    rubric = rubric_text()

    if args.show_prompt:
        name, out_file = args.show_prompt
        m = BRIEF_RE.match(name)
        if not m or m.group(1) not in NOTE_IDS or not (OUT / f"{name}.md").exists():
            die(f"no blind brief named {name}")
        brief = (OUT / f"{name}.md").read_text().strip()
        Path(out_file).write_text(build_prompt(notes[m.group(1)], name, brief, rubric, pronoun_flags(brief)))
        print(f"wrote {out_file}")
        return

    from dotenv import dotenv_values
    env = dotenv_values(s1.REPO / ".env")
    terms = claude_cli.load_leak_terms(env)
    model = claude_cli.check_model(env.get("GRADER_MODEL"), "GRADER_MODEL")
    version = claude_cli.cli_version()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=s1.REPO, capture_output=True, text=True).stdout.strip()

    for src in brief_files():
        name = src.stem
        if args.only and name not in args.only:
            continue
        dest = OUT / f"{name}.grade.json"
        if dest.exists():
            continue
        n = notes[BRIEF_RE.match(name).group(1)]
        brief = src.read_text().strip()
        pronouns = pronoun_flags(brief)
        prompt = build_prompt(n, name, brief, rubric, pronouns)
        leak_log = []
        for attempt in range(1, MAX_ATTEMPTS + 1):
            print(f"{src.name}: grading (attempt {attempt}) ...", flush=True)
            reply, raw = claude_cli.call(prompt, model, SYSTEM_PROMPT)
            data, problems = parse(reply, n, name, pronouns)
            leaks = claude_cli.find_leaks(reply, terms)
            if leaks:
                leak_log.append({"attempt": attempt, "fields": ["raw_reply"]})
                print("  account details found (harness leak)")
            for pr in problems:
                print(f"  problem: {pr}")
            if not problems and not leaks:
                break
        hand_check = bool(claude_cli.find_leaks(reply, terms))
        if hand_check:
            reply = claude_cli.redact(reply, terms)
            data = claude_cli.redact(data, terms) if data else data
        rec = {"brief": name, "note": n["id"], "valid": not problems, "problems": problems,
               "grade": data, "pronoun_flags": pronouns, "c4_key_line": c4_key(n),
               "model": model, "claude_code_version": version, "commit": commit,
               "command": claude_cli.build_command(model, "<SYSTEM_PROMPT>"),
               "system_prompt": SYSTEM_PROMPT, "prompt_sha256": sha(prompt), "brief_sha256": sha(brief),
               "attempts": attempt, "harness_leaks": leak_log, "hand_check_leak": hand_check,
               "raw_reply": reply,
               "timestamp": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
        if claude_cli.find_leaks(rec, terms):
            die("refusing to write a grade with account details")
        dest.write_text(json.dumps(rec, indent=2) + "\n")
        print(f"  saved {dest.name} (total {(data or {}).get('total')})")
    rebuild_review(notes)


if __name__ == "__main__":
    try:
        main()
    except (claude_cli.ClaudeCallError, s1.NoteError) as e:
        die(str(e))
