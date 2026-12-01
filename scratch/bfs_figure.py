"""Draws docs/media/bfs-grid.png: BFS connected-components labeling on a tiny mask.

Run from the repo root with:  py -3.11 scratch/bfs_figure.py
(plain `python` is MSYS2's and has no matplotlib)

The BFS below mirrors src/ccl.cpp: scan top-bottom, left-right; at each unlabeled
foreground pixel start a flood fill; neighbors are visited in the order
up, left, right, down (4-connectivity); a pixel is labeled when it is enqueued.
Centroids use integer division, as in ccl.cpp.
"""
from collections import deque
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

MASK = [
    "..XX......",
    ".XXXX.XX..",
    ".XXX..XXX.",
    "..X....X..",
    "..........",
]
H, W = len(MASK), len(MASK[0])
OFFSETS = [(0, -1), (-1, 0), (1, 0), (0, 1)]  # (dx, dy): up, left, right, down

# ---- BFS labeling (same structure as ccl.cpp) ----
labels = [[0] * W for _ in range(H)]
order = {}   # (x, y) -> dequeue order within its blob, starting at 1
depth = {}   # (x, y) -> BFS depth from its seed
blobs = []   # dicts: id, seed, box, area, centroid
next_id = 1
for y in range(H):
    for x in range(W):
        if MASK[y][x] != "X" or labels[y][x] != 0:
            continue
        lid = next_id
        next_id += 1
        labels[y][x] = lid
        depth[(x, y)] = 0
        q = deque([(x, y)])
        count = 0
        sx = sy = 0
        xs, ys = [], []
        while q:
            px, py = q.popleft()
            count += 1
            order[(px, py)] = count
            sx += px
            sy += py
            xs.append(px)
            ys.append(py)
            for dx, dy in OFFSETS:
                nx, ny = px + dx, py + dy
                if 0 <= nx < W and 0 <= ny < H and MASK[ny][nx] == "X" and labels[ny][nx] == 0:
                    labels[ny][nx] = lid
                    depth[(nx, ny)] = depth[(px, py)] + 1
                    q.append((nx, ny))
        blobs.append(dict(id=lid, seed=(x, y), box=(min(xs), min(ys), max(xs), max(ys)),
                          area=count, centroid=(sx // count, sy // count)))

# ---- drawing ----
INK = "#2b2b2b"
EMPTY = "#f4f4f2"
GRID = "#c9c9c4"
BLOB_COLORS = {1: "#9ecae1", 2: "#fdd0a2"}          # final labels
DEPTH_COLORS = ["#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"]  # blob 1 BFS depth
SEED_EDGE = "#b30000"

fig, axes = plt.subplots(1, 3, figsize=(12.6, 3.7))


def base(ax, title):
    ax.set_xlim(0, W)
    ax.set_ylim(H + 0.9, 0)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, fontsize=11, color=INK, pad=8, loc="left")


def cell(ax, x, y, face, edge=GRID, lw=1.0, z=1):
    ax.add_patch(Rectangle((x, y), 1, 1, facecolor=face, edgecolor=edge, linewidth=lw, zorder=z))


# Panel 1: the mask and the scan
ax = axes[0]
base(ax, "1. Scan finds an unlabeled pixel")
for y in range(H):
    for x in range(W):
        fg = MASK[y][x] == "X"
        cell(ax, x, y, "#4d4d4d" if fg else EMPTY)
for b in blobs:
    sx, sy = b["seed"]
    cell(ax, sx, sy, "#4d4d4d", edge=SEED_EDGE, lw=2.6, z=3)
    ax.text(sx + 0.5, sy + 0.5, "seed", ha="center", va="center", fontsize=7.5, color="white", zorder=4)
ax.annotate("", xy=(1.9, 0.5), xytext=(-0.55, 0.5),
            arrowprops=dict(arrowstyle="->", color=SEED_EDGE, lw=1.4), annotation_clip=False)

# Panel 2: BFS from the first seed
ax = axes[1]
base(ax, "2. BFS from the seed (numbers = visit order)")
for y in range(H):
    for x in range(W):
        if MASK[y][x] != "X":
            cell(ax, x, y, EMPTY)
        elif labels[y][x] == 1:
            d = min(depth[(x, y)], len(DEPTH_COLORS) - 1)
            cell(ax, x, y, DEPTH_COLORS[d])
            ax.text(x + 0.5, y + 0.5, str(order[(x, y)]), ha="center", va="center",
                    fontsize=11, color="white" if d >= 3 else INK, fontweight="bold", zorder=4)
        else:
            cell(ax, x, y, "#e3e3df")
sx, sy = blobs[0]["seed"]
cell(ax, sx, sy, DEPTH_COLORS[0], edge=SEED_EDGE, lw=2.6, z=3)
ax.text(sx + 0.5, sy + 0.5, "1", ha="center", va="center", fontsize=11, color=INK, fontweight="bold", zorder=4)
ax.text(7.5, 4.55, "waits for the scan", ha="center", va="center", fontsize=7.5, color="#777770")

# Panel 3: labels, boxes, stats
ax = axes[2]
base(ax, "3. Every blob labeled, with its stats")
for y in range(H):
    for x in range(W):
        lid = labels[y][x]
        if lid:
            cell(ax, x, y, BLOB_COLORS[lid])
            ax.text(x + 0.38, y + 0.42, str(lid), ha="center", va="center", fontsize=11, color=INK, zorder=4)
        else:
            cell(ax, x, y, EMPTY)
for b in blobs:
    x0, y0, x1, y1 = b["box"]
    ax.add_patch(Rectangle((x0, y0), x1 - x0 + 1, y1 - y0 + 1, fill=False, edgecolor=INK,
                           linewidth=1.8, linestyle=(0, (4, 2)), zorder=5))
    cx, cy = b["centroid"]
    ax.plot(cx + 0.78, cy + 0.78, marker="o", markersize=6, markerfacecolor="white",
            markeredgecolor=INK, markeredgewidth=1.6, zorder=6)
b1, b2 = blobs
ax.text(0.0, 6.0, "dashed box = bounding box, white dot = centroid", fontsize=8, color="#777770", va="top")
ax.text(0.0, 5.45, f"blob 1: area {b1['area']}, box {b1['box'][2]-b1['box'][0]+1}x{b1['box'][3]-b1['box'][1]+1}",
        fontsize=8.5, color=INK, va="top")
ax.text(5.0, 5.45, f"blob 2: area {b2['area']}, box {b2['box'][2]-b2['box'][0]+1}x{b2['box'][3]-b2['box'][1]+1}",
        fontsize=8.5, color=INK, va="top")

fig.tight_layout()
out = Path(__file__).resolve().parent.parent / "docs" / "media" / "bfs-grid.png"
fig.savefig(out, dpi=170, facecolor="white")
print("wrote", out)
for b in blobs:
    print(b)
