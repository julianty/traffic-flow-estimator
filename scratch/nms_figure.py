"""Draws docs/media/nms-boxes.png: heap-based NMS on four hand-made boxes.

Run from the repo root with:  py -3.11 scratch/nms_figure.py
(plain `python` is MSYS2's and has no matplotlib)

The logic mirrors src/nms.cpp: rank blobs by area (largest first, as the max-heap
pops them), keep a blob unless some already-kept box has IoU strictly greater than
the threshold. Boxes are (x, y, w, h) on a small grid; `area` is the blob's pixel
count (a bit under the box area, like a real vehicle blob), which is the ranking key.
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

THRESHOLD = 0.5
W, H = 18, 10
HT = 13  # grid height plus a text strip below the boxes
BLOBS = {  # name: (x, y, w, h, area)
    "A": (2, 1, 8, 6, 42),
    "B": (3, 2, 8, 6, 35),
    "C": (9, 5, 5, 4, 18),
    "D": (14, 0, 3, 4, 11),
}


def inter(r1, r2):
    x0, y0 = max(r1[0], r2[0]), max(r1[1], r2[1])
    x1 = min(r1[0] + r1[2], r2[0] + r2[2])
    y1 = min(r1[1] + r1[3], r2[1] + r2[3])
    return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None


def iou(r1, r2):
    i = inter(r1, r2)
    if i is None:
        return 0.0, 0, 0
    ia = i[2] * i[3]
    ua = r1[2] * r1[3] + r2[2] * r2[3] - ia
    return ia / ua, ia, ua


# ---- NMS exactly as nms.cpp does it ----
order = sorted(BLOBS, key=lambda n: -BLOBS[n][4])
kept = []
log = []  # (name, best kept name, iou, ia, ua, kept?)
for n in order:
    worst = (0.0, 0, 0, None)
    for k in kept:
        s, ia, ua = iou(BLOBS[n][:4], BLOBS[k][:4])
        if s > worst[0]:
            worst = (s, ia, ua, k)
    keep = worst[0] <= THRESHOLD
    log.append((n, worst[3], worst[0], worst[1], worst[2], keep))
    if keep:
        kept.append(n)

# ---- drawing ----
INK = "#2b2b2b"
GRID = "#e3e3df"
COL = {"A": "#3182bd", "B": "#e6550d", "C": "#31a354", "D": "#756bb1"}
DROP = "#b30000"

fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.6))


def base(ax, title):
    ax.set_xlim(0, W)
    ax.set_ylim(HT, 0)
    ax.set_aspect("equal")
    ax.set_xticks(range(0, W + 1, 2))
    ax.set_yticks(range(0, HT + 1, 2))
    ax.tick_params(length=0, labelleft=False, labelbottom=False)
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.set_title(title, fontsize=11, color=INK, pad=8, loc="left")


def box(ax, n, fill=0.18, lw=2.2, ls="-", alpha=1.0, label=True, edge=None):
    x, y, w, h, a = BLOBS[n]
    ax.add_patch(Rectangle((x, y), w, h, facecolor=COL[n], alpha=fill, edgecolor="none", zorder=2))
    ax.add_patch(Rectangle((x, y), w, h, fill=False, edgecolor=edge or COL[n], linewidth=lw,
                           linestyle=ls, alpha=alpha, zorder=3))
    if label:
        return x, y, a


# Panel 1: input boxes, ranked by area
ax = axes[0]
base(ax, "1. Boxes, ranked by area (heap pops this order)")
LABEL = {  # where each label sits: (x, y, ha, va)
    "A": (2.25, 1.25, "left", "top"),
    "B": (3.25, 7.85, "left", "bottom"),
    "C": (13.75, 5.25, "right", "top"),
    "D": (14.25, 0.25, "left", "top"),
}
for rank, n in enumerate(order, 1):
    x, y, a = box(ax, n)
    lx, ly, ha, va = LABEL[n]
    name = f"{n}: area {a}" if n != "D" else f"{n}: {a}"
    ax.text(lx, ly, name + "\npop " + str(rank), fontsize=8.5, color=INK,
            ha=ha, va=va, fontweight="bold", linespacing=1.3, zorder=5)
ax.text(0.2, 12.7, "Heap order = largest area first:  A, B, C, D", fontsize=9, color=INK, va="bottom")

# Panel 2: pop B, compare with kept A
ax = axes[1]
base(ax, "2. Pop B: compare with the kept box A")
box(ax, "A", fill=0.10)
box(ax, "B", fill=0.10, ls=(0, (4, 2)))
nB, kA, s, ia, ua, _ = log[1]
i = inter(BLOBS["A"][:4], BLOBS["B"][:4])
ax.add_patch(Rectangle((i[0], i[1]), i[2], i[3], facecolor=DROP, alpha=0.35, edgecolor="none", zorder=4))
ax.text(2.25, 1.3, "A (kept)", fontsize=9, color=COL["A"], va="top", fontweight="bold", zorder=5)
ax.text(10.85, 7.9, "B", fontsize=9, color=COL["B"], va="bottom", ha="right", fontweight="bold", zorder=5)
ax.text(i[0] + i[2] / 2, i[1] + i[3] / 2, "overlap", fontsize=8.5, color="white", ha="center", va="center",
        fontweight="bold", zorder=6)
ax.text(0.2, 12.7, f"IoU = overlap / union = {ia} / {ua} = {s:.2f}\n{s:.2f} > {THRESHOLD}, so B is dropped",
        fontsize=9, color=DROP, va="bottom", fontweight="bold", linespacing=1.5)

# Panel 3: result
ax = axes[2]
base(ax, "3. Result: A, C, D kept; B dropped")
for n in order:
    if n in kept:
        x, y, a = box(ax, n)
        ax.text(x + 0.25, y + 0.3, n, fontsize=10, color=INK, va="top", fontweight="bold", zorder=5)
    else:
        box(ax, n, fill=0.0, lw=1.4, ls=(0, (2, 3)), edge="#999990")
x, y, w, h, a = BLOBS["B"]
ax.text(x + 0.2, y + h - 0.2, "B (dropped)", fontsize=8.5, color="#777770", ha="left", va="bottom", zorder=5)
rows = []
for n, k, sc, ia_, ua_, keep in log:
    if k is None:
        rows.append(f"{n}: nothing kept yet -> keep")
    elif keep and sc == 0:
        rows.append(f"{n}: IoU with {k} = 0.00 -> keep")
    else:
        rows.append(f"{n}: IoU with {k} = {sc:.2f} -> {'keep' if keep else 'drop'}")
ax.text(0.2, 12.7, "\n".join(rows), fontsize=8.5, color=INK, va="bottom", linespacing=1.4)

fig.tight_layout()
out = Path(__file__).resolve().parent.parent / "docs" / "media" / "nms-boxes.png"
fig.savefig(out, dpi=170, facecolor="white", bbox_inches="tight", pad_inches=0.15)
print("wrote", out)
for row in log:
    print(row)
