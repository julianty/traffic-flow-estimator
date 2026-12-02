"""Draws docs/media/morphology-grid.png: open 3x3 then close 7x7 on a small binary mask.

Run from the repo root with:  py -3.11 scratch/morph_figure.py
(plain `python` is MSYS2's and has no matplotlib)

The mask is hand-made: one vehicle body with a 1-pixel crack through it (a glass reflection
or a body part that matches the road) plus a few isolated specks. Erosion/dilation use a full
rectangular kernel with OpenCV's default border handling (outside the image counts as
foreground for erosion and background for dilation). Components are counted with 4-connectivity,
as `main` does by default.
"""
from collections import deque
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

W, H = 24, 16
mask = np.zeros((H, W), dtype=bool)
mask[5:11, 6:18] = True     # vehicle body, x 6..17, y 5..10
mask[5:11, 11] = False      # 1-pixel crack through the body
for (x, y) in [(1, 1), (21, 2), (2, 13), (21, 8), (22, 8), (21, 9), (22, 9)]:
    mask[y, x] = True       # isolated specks (the last four are one 2x2 speck)
mask[14, 17] = True


def erode(m, k):
    r = k // 2
    p = np.pad(m, r, constant_values=True)
    out = np.ones_like(m)
    for dy in range(k):
        for dx in range(k):
            out &= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def dilate(m, k):
    r = k // 2
    p = np.pad(m, r, constant_values=False)
    out = np.zeros_like(m)
    for dy in range(k):
        for dx in range(k):
            out |= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def opening(m, k):
    return dilate(erode(m, k), k)


def closing(m, k):
    return erode(dilate(m, k), k)


def components(m):
    seen = np.zeros_like(m)
    n = 0
    for y in range(H):
        for x in range(W):
            if m[y, x] and not seen[y, x]:
                n += 1
                q = deque([(x, y)])
                seen[y, x] = True
                while q:
                    px, py = q.popleft()
                    for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
                        nx, ny = px + dx, py + dy
                        if 0 <= nx < W and 0 <= ny < H and m[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((nx, ny))
    return n


opened = opening(mask, 3)
closed = closing(opened, 7)
removed = mask & ~opened
added = closed & ~opened

# ---- drawing ----
INK = "#2b2b2b"
EMPTY = "#f4f4f2"
GRID = "#c9c9c4"
FG = "#4d4d4d"
REMOVED = "#d95f02"
ADDED = "#1b9e77"

fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.4))


def base(ax, title):
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, fontsize=11, color=INK, pad=8, loc="left")


def cell(ax, x, y, face, edge=GRID, lw=0.8, z=1):
    ax.add_patch(Rectangle((x, y), 1, 1, facecolor=face, edgecolor=edge, linewidth=lw, zorder=z))


def draw(ax, m, extra=None, extra_color=None):
    for y in range(H):
        for x in range(W):
            if extra is not None and extra[y, x]:
                cell(ax, x, y, extra_color, edge=extra_color, lw=0.8, z=2)
            else:
                cell(ax, x, y, FG if m[y, x] else EMPTY)


ax = axes[0]
base(ax, f"1. Thresholded MOG2 mask  ({components(mask)} components)")
draw(ax, mask)
ax.text(0.0, H + 0.9, "specks and a 1-pixel crack through the vehicle", fontsize=8.5, color="#555550", va="top")

ax = axes[1]
base(ax, f"2. Open 3x3  ({components(opened)} components)")
draw(ax, opened, removed, REMOVED)
ax.text(0.0, H + 0.9, "orange = removed: blobs smaller than the kernel disappear", fontsize=8.5, color=REMOVED, va="top")

ax = axes[2]
base(ax, f"3. Close 7x7  ({components(closed)} component)")
draw(ax, closed, added, ADDED)
ax.text(0.0, H + 0.9, "green = added: gaps narrower than the kernel are filled", fontsize=8.5, color=ADDED, va="top")

fig.tight_layout()
out = Path(__file__).resolve().parent.parent / "docs" / "media" / "morphology-grid.png"
fig.savefig(out, dpi=170, facecolor="white", bbox_inches="tight", pad_inches=0.15)
print("wrote", out)
print("components:", components(mask), components(opened), components(closed))
