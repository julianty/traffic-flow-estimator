"""2x2 montage: one frame from each report clip, with its count line drawn.

Run from the repo root with the Windows Python (it has Pillow; plain `python` is MSYS2's):
    py -3.11 scratch/clip_montage.py [--out docs/media/clips-montage.png] [--frames A=N ...]
Needs ffmpeg on PATH. Frame numbers are the displayed `Frame:` numbers (1-based).
Count lines come from source-videos/meta.json (full-res) and are scaled to the tile.
"""
import argparse, json, subprocess, tempfile, os
from PIL import Image, ImageDraw, ImageFont

CLIPS = [  # (alias, caption, default frame)
    ("ucsd-i5-incoming", "ucsd-i5-incoming (main)", 1203),
    ("ucsd-i5-incoming-2", "ucsd-i5-incoming-2 (validation)", 1000),
    ("ucsd-i5-outgoing", "ucsd-i5-outgoing (validation)", 2000),
    ("urban-road", "urban-road (failure case)", 471),
]
TILE_W = 960

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="docs/media/clips-montage.png")
ap.add_argument("--frames", nargs="*", default=[], help="alias=frame overrides")
args = ap.parse_args()
frames = {k: int(v) for k, v in (s.split("=") for s in args.frames)}

meta = json.load(open("source-videos/meta.json", encoding="utf-8"))["clips"]
font = ImageFont.truetype("arial.ttf", 26)
tmp = tempfile.mkdtemp()
tiles = []
for alias, caption, default in CLIPS:
    clip = meta[alias]
    n = frames.get(alias, default)
    png = os.path.join(tmp, alias + ".png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "source-videos/" + clip["file"],
                    "-vf", f"select=eq(n\\,{n - 1}),scale={TILE_W}:-2", "-frames:v", "1", "-fps_mode", "passthrough", png],
                   check=True)
    img = Image.open(png).convert("RGB")
    s = TILE_W / clip["width"]
    (x1, y1), (x2, y2) = clip["annotations"]["count_line"]
    d = ImageDraw.Draw(img)
    d.line([(x1 * s, y1 * s), (x2 * s, y2 * s)], fill=(255, 64, 64), width=3)
    label = f"{caption}, frame {n}"
    d.rectangle([0, 0, img.width, 40], fill=(0, 0, 0))
    d.text((10, 6), label, fill=(255, 255, 255), font=font)
    tiles.append(img)

h = max(t.height for t in tiles)
gap = 8
out = Image.new("RGB", (2 * TILE_W + gap, 2 * h + gap), (255, 255, 255))
for i, t in enumerate(tiles):
    out.paste(t, ((i % 2) * (TILE_W + gap), (i // 2) * (h + gap)))
os.makedirs(os.path.dirname(args.out), exist_ok=True)
out.save(args.out)
print("wrote", args.out, out.size)
