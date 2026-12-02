"""Draws docs/media/timing-stacked.png: where each frame's processing time goes, per clip.

Run from the repo root with:  py -3.11 scratch/timing_figure.py
(plain `python` is MSYS2's and has no matplotlib)

Input: build/stagetiming/<clip>-<run>.csv from build/stage_timing.exe (scratch/stage_timing.cpp),
three runs per clip. Each stage's time is the mean of the three runs. Stacked horizontal bars,
one per clip, in pipeline order. OpenCV stages are cool colors; the stages I wrote (BFS labeling,
NMS, grouping, tracking) are warm.
"""
import csv
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "build" / "stagetiming"
CLIPS = [("ucsd-i5-incoming", "ucsd-i5-incoming\n1080p60"),
         ("ucsd-i5-outgoing", "ucsd-i5-outgoing\n1080p60"),
         ("urban-road", "urban-road\n4K60")]
RUNS = [1, 2, 3]

# (legend label, stages summed, color, mine?)
GROUPS = [
    ("decode", ["decode"], "#c6dbef", False),
    ("resize", ["resize"], "#9ecae1", False),
    ("MOG2", ["mog2"], "#3182bd", False),
    ("threshold + morphology", ["threshold", "open", "close"], "#08519c", False),
    ("BFS labeling", ["label"], "#fd8d3c", True),
    ("area filter, NMS, grouping, tracker", ["area filter", "nms", "grouping", "tracker"], "#a63603", True),
]


def load(clip):
    acc = {}
    for r in RUNS:
        with open(DATA / f"{clip}-{r}.csv", newline="") as f:
            for row in csv.DictReader(f):
                acc.setdefault(row["stage"], []).append(float(row["ms_per_frame"]))
    return {k: sum(v) / len(v) for k, v in acc.items()}


data = {clip: load(clip) for clip, _ in CLIPS}

INK = "#2b2b2b"
fig, ax = plt.subplots(figsize=(11.5, 3.9))
ypos = list(range(len(CLIPS)))[::-1]
for y, (clip, _) in zip(ypos, CLIPS):
    left = 0.0
    total = sum(data[clip].values())
    for label, stages, color, mine in GROUPS:
        v = sum(data[clip][s] for s in stages)
        ax.barh(y, v, left=left, color=color, edgecolor="white", linewidth=1.2, height=0.62,
                label=label if y == ypos[0] else None)
        if v / total >= 0.07:
            dark = color in ("#3182bd", "#08519c", "#a63603")
            ax.text(left + v / 2, y, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if dark else INK)
        left += v
    ax.text(left + 0.25, y, f"{total:.2f} ms\n({1000 / total:.0f} frames/s)", va="center", fontsize=9.5,
            color=INK, fontweight="bold")

ax.set_yticks(ypos)
ax.set_yticklabels([lab for _, lab in CLIPS], fontsize=10, color=INK)
ax.set_xlabel("milliseconds per frame (mean over every frame of the clip, -O2 build, --scale 0.5)", fontsize=10, color=INK)
ax.set_xlim(0, max(sum(d.values()) for d in data.values()) * 1.22)
ax.axvline(1000 / 60, color="#777770", linestyle=(0, (4, 3)), linewidth=1.2)
ax.text(1000 / 60 + 0.2, ypos[0] + 0.52, "60 fps budget (16.7 ms)", fontsize=8.5, color="#555550", va="bottom")
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(left=False)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=6, frameon=False, fontsize=9,
          handlelength=1.2, columnspacing=1.4)
fig.tight_layout()
out = ROOT / "docs" / "media" / "timing-stacked.png"
fig.savefig(out, dpi=170, facecolor="white", bbox_inches="tight", pad_inches=0.15)
print("wrote", out)
for clip, _ in CLIPS:
    d = data[clip]
    print(clip, f"total {sum(d.values()):.3f}", {k: round(v, 4) for k, v in d.items()})
