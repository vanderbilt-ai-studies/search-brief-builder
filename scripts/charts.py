"""Results charts for the write-up (#20).

Usage:
    python scripts/charts.py

Reads results/improvement_log.csv and results/stage1_scores.csv and writes:
- results/stage2_rounds.png: Stage 2 average score after hand checks by
  round on the dev set (Round 0 no Skill, Rounds 1-3 Skill v1-v3), then the
  held-out check (no Skill vs. v2), with red-line counts labeled.
- results/stage1_notes.png: Stage 1 baseline vs. Skill total per note,
  notes 02-07, with note 01 shown separately as the development case.

Colors: palette slot 1 (blue) = Skill, slot 2 (orange) = no Skill /
baseline, the same in both charts. Text stays in ink colors.
"""

import csv
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
RESULTS = REPO / "results"

SKILL = "#2a78d6"
NONE = "#eb6834"
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e4e3df"
SHORT = {"01": "Harlow & Finch", "02": "Bramwell", "03": "Tallow", "04": "Corran CU",
         "05": "Pellham & Rowe", "06": "Varrow", "07": "Tamsin Hall"}

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
})


def style(ax, ymax=12, top=12):
    ax.set_ylim(0, top)
    ax.set_yticks(range(0, ymax + 1, 2))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)


def bar(ax, x, h, color, width):
    b = ax.bar(x, h, width=width, color=color, edgecolor=SURFACE, linewidth=2)
    ax.text(x, h + 0.2, f"{h:.2f}" if isinstance(h, float) else str(h),
            ha="center", va="bottom", fontsize=9, color=INK)
    return b


def split(v):
    """'8.56 (none) vs. 11.05 (v2)' -> (8.56, 11.05)."""
    a, b = re.findall(r"[\d.]+(?= \()", v)
    return float(a), float(b)


def stage2():
    rows = {r["round"]: r for r in csv.DictReader((RESULTS / "improvement_log.csv").open())}
    dev = [(f"Round {k}\n{'no Skill' if k == '0' else rows[k]['skill_version']}",
            float(rows[k]["avg_score_after_hand_checks"]), int(rows[k]["red_line_fails_after_hand_checks"]),
            NONE if k == "0" else SKILL) for k in ("0", "1", "2", "3")]
    f = rows["final"]
    (hn, hv), (rn, rv) = split(f["avg_score_after_hand_checks"]), split(f["red_line_fails_after_hand_checks"])
    held = [("Held-out\nno Skill", hn, int(rn), NONE), ("Held-out\nv2", hv, int(rv), SKILL)]

    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
    xs = [0, 1, 2, 3, 4.6, 5.6]
    style(ax, top=13.2)
    for x, (label, h, red, color) in zip(xs, dev + held):
        bar(ax, x, h, color, 0.62)
    ax.set_xticks(xs, [f"{d[0]}\n{d[2]} red line{'s' if d[2] != 1 else ''}" for d in dev + held])
    ax.axvline(3.8, color=GRID, linewidth=1)
    ax.text(1.5, 12.7, "Dev set (used for fixes)", ha="center", fontsize=9, color=INK2)
    ax.text(5.1, 12.7, "Held-out set (final check)", ha="center", fontsize=9, color=INK2)
    ax.set_ylabel("Average score (out of 12), after hand checks")
    ax.set_title("Stage 2 screening: average score by round", loc="left", fontsize=12, pad=26, color=INK)
    ax.legend(handles=[Patch(color=NONE, label="No Skill"), Patch(color=SKILL, label="Skill")],
              loc="upper right", bbox_to_anchor=(1, 1.1), ncol=2, frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "13 transcripts per set. Red lines: red-line failures after hand checks.",
             fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(RESULTS / "stage2_rounds.png")
    print("wrote results/stage2_rounds.png")


def stage1():
    rows = list(csv.DictReader((RESULTS / "stage1_scores.csv").open()))
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
    style(ax)
    w, labels, xs = 0.36, [], []
    for i, r in enumerate(rows):
        nid = r["test_case"][:2]
        x = i + (0.6 if nid != "01" else 0)
        bar(ax, x - w / 2 - 0.01, int(r["baseline_out_of_12"]), NONE, w)
        bar(ax, x + w / 2 + 0.01, int(r["skill_out_of_12"]), SKILL, w)
        name = SHORT[nid]
        labels.append(f"{nid}\n{name}" + ("\n(dev case)" if nid == "01" else ""))
        xs.append(x)
    ax.set_xticks(xs, labels, fontsize=8)
    ax.axvline(0.8, color=GRID, linewidth=1)
    ax.set_ylabel("Total score (out of 12)")
    ax.set_title("Stage 1 briefs: baseline vs. Skill by intake note", loc="left", fontsize=12, pad=26, color=INK)
    ax.legend(handles=[Patch(color=NONE, label="Baseline (plain prompt)"), Patch(color=SKILL, label="Skill")],
              loc="upper right", bbox_to_anchor=(1, 1.1), ncol=2, frameon=False, fontsize=9)
    fig.text(0.01, 0.01, "One run per side per note, scored blind. Note 01 was used to build the Skill "
             "and is reported separately.", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(RESULTS / "stage1_notes.png")
    print("wrote results/stage1_notes.png")


if __name__ == "__main__":
    stage2()
    stage1()
