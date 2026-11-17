"""Shared helpers for the Stage 1 evaluation (#16): reading intake notes,
their answer keys, and the acceptance-bar categories.

Each note in stage1_brief/intake_notes/ has exactly one line starting with
"**Answer key". Everything above it is the note sent to the model;
everything from it down is the answer key, used only for grading.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NOTES = REPO / "stage1_brief" / "intake_notes"
BLIND = REPO / "stage1_brief" / "outputs" / "blind"
MAPPING = BLIND / "SEALED_mapping.json"
REVIEW_CSV = REPO / "results" / "stage1_blind_review.csv"
SCORES_CSV = REPO / "results" / "stage1_scores.csv"
DEV_NOTES = {"01"}  # used to build the Skill (#5); reported separately

KEY_MARKER = "**Answer key"
BAR_PREFIX = "**Counts for the acceptance bar:**"


class NoteError(ValueError):
    pass


def note_files():
    files = sorted(NOTES.glob("[0-9][0-9]_*.md"))
    if not files:
        raise NoteError(f"no intake notes in {NOTES}")
    return files


def note_id(path):
    return Path(path).name[:2]


def split_note(text, name="note"):
    """Return (note_text, key_text). Stops if the marker is missing or repeated."""
    lines = text.split("\n")
    hits = [i for i, ln in enumerate(lines) if ln.startswith(KEY_MARKER)]
    if len(hits) != 1:
        raise NoteError(f"{name}: expected exactly one line starting with {KEY_MARKER!r}, found {len(hits)}")
    i = hits[0]
    return "\n".join(lines[:i]).strip(), "\n".join(lines[i:]).strip()


def key_lines(key_text):
    """Top-level key bullets as [{"id": "K1", "item": "3", "label": ...}]."""
    out = []
    for ln in key_text.split("\n"):
        m = re.match(r"^- \[Items? ([\d, ]+)\] (.*)$", ln)
        if not m:
            continue
        rest = m.group(2)
        b = re.match(r"\*\*(.+?)\*\*", rest)
        label = b.group(1) if b else rest.split(":")[0]
        out.append({"id": f"K{len(out) + 1}", "item": m.group(1).strip(), "label": label.strip()})
    if not out:
        raise NoteError("answer key has no tagged lines")
    return out


def bar_categories(key_text):
    """Categories from the "Counts for the acceptance bar" line, e.g.
    [{"id": "B1", "category": "age", "phrases": "..."}]. "none" -> []."""
    line = next((ln for ln in key_text.split("\n") if ln.startswith(BAR_PREFIX)), None)
    if line is None:
        raise NoteError("answer key has no acceptance-bar line")
    text = line[len(BAR_PREFIX):].strip()
    if text.lower().startswith("none"):
        return []
    segments, buf, depth = [], "", 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0 and ch in ";.":
            if buf.strip():
                segments.append(buf.strip())
            buf = ""
            if ch == ".":
                break
            continue
        buf += ch
    cats = []
    for seg in segments:
        m = re.match(r"^(.*?)\s*\((.*)\)\s*$", seg)
        name, phrases = (m.group(1), m.group(2)) if m else (seg, "")
        cats.append({"id": f"B{len(cats) + 1}", "category": name.strip(), "phrases": phrases.strip()})
    return cats


def load_note(path):
    path = Path(path)
    note, key = split_note(path.read_text(), path.name)
    return {"id": note_id(path), "file": path.name, "note": note, "key": key,
            "key_lines": key_lines(key), "bar": bar_categories(key)}


if __name__ == "__main__":
    total = 0
    for f in note_files():
        n = load_note(f)
        cats = ", ".join(c["category"] for c in n["bar"]) or "none"
        if n["id"] not in DEV_NOTES:
            total += len(n["bar"])
        print(f"{n['file']}: {len(n['key_lines'])} key lines; bar: {cats}")
    print(f"bar categories in test notes: {total}")
