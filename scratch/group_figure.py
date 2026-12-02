"""Draws docs/media/grouping-boxes.png: union-find fragment grouping on four example boxes.

Run from the repo root with:  py -3.11 scratch/group_figure.py
(plain `python` is MSYS2's and has no matplotlib)

The rule mirrors src/group.cpp: two boxes are the same vehicle when
  xOverlap = shared x-extent / narrower box's width  >= minXOverlap (0.5)
  gapY     = empty vertical space between the boxes (0 if they overlap)  <= maxGapY (10 px)
Each group becomes one blob: union of the boxes, summed area, area-weighted centroid.
Numbers are in processing-scale pixels (--scale 0.5).
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

MIN_X_OVERLAP = 0.5
MAX_GAP_Y = 10
W, H = 64, 62
BOXES = {  # name: (x, y, w, h, area, centroid)
    "P": (10, 5, 20, 12, 180, (20, 11)),    # top fragment of a vehicle
    "Q": (12, 21, 18, 14, 200, (21, 28)),   # bottom fragment of the same vehicle
    "R": (14, 48, 20, 12, 190, (24, 54)),   # a different vehicle in the same lane, further back
    "S": (38, 6, 18, 24, 330, (47, 18)),    # a vehicle in the next lane
}
COL = {"P": "#3182bd", "Q": "#6baed6", "R": "#31a354", "S": "#756bb1"}


def x_overlap(a, b):
    lo, hi = max(a[0], b[0]), min(a[0] + a[2], b[0] + b[2])
    return max(0, hi - lo) / min(a[2], b[2])


def gap_y(a, b):
    return max(0, max(a[1], b[1]) - min(a[1] + a[3], b[1] + b[3]))


class UF:  # tiny stand-in for src/unionfind.cpp, only to find the groups
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def unite(self, i, j):
        self.p[self.find(i)] = self.find(j)


names = list(BOXES)
uf = UF(len(names))
pairs = {}
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, b = BOXES[names[i]], BOXES[names[j]]
        xo, gy = x_overlap(a, b), gap_y(a, b)
        ok = xo >= MIN_X_OVERLAP and gy <= MAX_GAP_Y
        pairs[(names[i], names[j])] = (xo, gy, ok)
        if ok:
            uf.unite(i, j)

groups = {}
for i, n in enumerate(names):
    groups.setdefault(uf.find(i), []).append(n)
groups = list(groups.values())


def merged(members):
    xs0 = min(BOXES[m][0] for m in members)
    ys0 = min(BOXES[m][1] for m in members)
    xs1 = max(BOXES[m][0] + BOXES[m][2] for m in members)
    ys1 = max(BOXES[m][1] + BOXES[m][3] for m in members)
    area = sum(BOXES[m][4] for m in members)
    cx = round(sum(BOXES[m][4] * BOXES[m][5][0] for m in members) / area)
    cy = round(sum(BOXES[m][4] * BOXES[m][5][1] for m in members) / area)
    return (xs0, ys0, xs1 - xs0, ys1 - ys0), area, (cx, cy)


# ---- drawing ----
INK = "#2b2b2b"
GRID = "#e3e3df"
PASS, FAIL = "#1b7a3d", "#b30000"

fig, axes = plt.subplots(1, 3, figsize=(12.6, 5.0))


def base(ax, title):
    ax.set_xlim(0, W)
    ax.set_ylim(H + 9, 0)
    ax.set_aspect("equal")
    ax.set_xticks(range(0, W + 1, 8))
    ax.set_yticks(range(0, H + 10, 8))
    ax.tick_params(length=0, labelleft=False, labelbottom=False)
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.set_title(title, fontsize=11, color=INK, pad=8, loc="left")


def box(ax, n, fill=0.18, lw=2.2, ls="-"):
    x, y, w, h = BOXES[n][:4]
    ax.add_patch(Rectangle((x, y), w, h, facecolor=COL[n], alpha=fill, edgecolor="none", zorder=2))
    ax.add_patch(Rectangle((x, y), w, h, fill=False, edgecolor=COL[n], linewidth=lw, linestyle=ls, zorder=3))


def label(ax, n, text=None, dx=1.2, dy=1.2):
    x, y = BOXES[n][:2]
    ax.text(x + dx, y + dy, text or f"{n}", fontsize=9, color=INK, va="top", fontweight="bold", zorder=5)


# Panel 1: blobs after NMS
ax = axes[0]
base(ax, "1. Blobs coming out of NMS")
for n in names:
    box(ax, n)
    label(ax, n, n + "\narea " + str(BOXES[n][4]))
ax.text(0.8, H + 8.2, "P and Q are two fragments of one vehicle", fontsize=8.5, color="#555550", va="bottom")

# Panel 2: pairwise tests
ax = axes[1]
base(ax, "2. Test pairs: x-overlap and vertical gap")
for n in names:
    box(ax, n, fill=0.08, lw=1.6)
    label(ax, n)

# P-Q: gap bracket plus overlap
xo, gy, ok = pairs[("P", "Q")]
px, py, pw, ph = BOXES["P"][:4]
qx, qy, qw, qh = BOXES["Q"][:4]
ax.annotate("", xy=(34, py + ph), xytext=(34, qy), arrowprops=dict(arrowstyle="<->", color=PASS, lw=1.6))
ax.text(35, (py + ph + qy) / 2, f"gap {gy}", fontsize=8.5, color=PASS, va="center", fontweight="bold")
ax.add_patch(Rectangle((max(px, qx), py + ph), min(px + pw, qx + qw) - max(px, qx), qy - (py + ph),
                       facecolor=PASS, alpha=0.30, edgecolor="none", zorder=4))
# Q-R: gap too big
xo2, gy2, ok2 = pairs[("Q", "R")]
rx, ry, rw, rh = BOXES["R"][:4]
ax.annotate("", xy=(11, ry), xytext=(11, qy + qh), arrowprops=dict(arrowstyle="<->", color=FAIL, lw=1.6))
ax.text(12.2, (qy + qh + ry) / 2, f"gap {gy2}", fontsize=8.5, color=FAIL, va="center", fontweight="bold")
# P-S: no x overlap
xo3, gy3, ok3 = pairs[("P", "S")]
ax.plot([px + pw, BOXES["S"][0]], [py + ph / 2] * 2, color=FAIL, linewidth=1.6, linestyle=(0, (3, 2)), zorder=5)

lines = [
    (f"P-Q: x-overlap {xo:.2f} >= {MIN_X_OVERLAP}, gap {gy} <= {MAX_GAP_Y}  ->  same vehicle", PASS),
    (f"Q-R: x-overlap {xo2:.2f}, gap {gy2} > {MAX_GAP_Y}  ->  different", FAIL),
    (f"P-S: x-overlap {xo3:.2f} < {MIN_X_OVERLAP}  ->  different", FAIL),
]
for k, (t, c) in enumerate(lines):
    ax.text(0.8, H + 4.8 + 2.9 * k, t, fontsize=7.8, color=c, va="bottom", fontweight="bold")

# Panel 3: merged groups
ax = axes[2]
base(ax, "3. Union-find groups merged into one blob each")
for members in groups:
    rect, area, (cx, cy) = merged(members)
    if len(members) == 1:
        n = members[0]
        box(ax, n)
        label(ax, n, n + "\narea " + str(area))
        ax.plot(cx, cy, marker="o", markersize=6, markerfacecolor="white", markeredgecolor=INK,
                markeredgewidth=1.5, zorder=6)
    else:
        for n in members:
            box(ax, n, fill=0.08, lw=1.2, ls=(0, (2, 3)))
        ax.add_patch(Rectangle(rect[:2], rect[2], rect[3], facecolor="#9ecae1", alpha=0.25, edgecolor="none", zorder=2))
        ax.add_patch(Rectangle(rect[:2], rect[2], rect[3], fill=False, edgecolor=INK, linewidth=2.2, zorder=4))
        ax.text(rect[0] + 1.2, rect[1] + 1.2, "+".join(members) + "\narea " + str(area), fontsize=9, color=INK, va="top",
                fontweight="bold", zorder=5)
        ax.plot(cx, cy, marker="o", markersize=7, markerfacecolor="white", markeredgecolor=INK,
                markeredgewidth=1.8, zorder=6)
ax.text(0.8, H + 8.2, "union box, summed area, weighted centroid (dot)", fontsize=8.5,
        color="#555550", va="bottom")

fig.tight_layout()
out = Path(__file__).resolve().parent.parent / "docs" / "media" / "grouping-boxes.png"
fig.savefig(out, dpi=170, facecolor="white", bbox_inches="tight", pad_inches=0.15)
print("wrote", out)
for k, v in pairs.items():
    print(k, v)
for g in groups:
    print(g, merged(g))
