#!/usr/bin/env bash
# Builds docs/media/pipeline-diagram-thumbs.svg (and a .png next to it) from the stills written by
# stage_stills. Run from the repo root in MSYS2 bash (needs ffmpeg, base64, rsvg-convert):
#   build/stage_stills.exe source-videos/ucsd-i5-incoming-stabilized-boosted-dslr.mp4 1208 300 30 460 230 0.5 build/stages/dslr1208
#   bash scratch/pipeline_figure.sh [build/stages/dslr1208]
# Thumbnails are embedded as base64 JPEGs because an SVG shown through <img> (GitHub, most
# Markdown viewers) cannot load external images.
set -euo pipefail
PREFIX=${1:-build/stages/dslr1208}
OUT=docs/media/pipeline-diagram-thumbs.svg
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

for f in 01-video 02b-mog2-threshold 03-morphology 04-labeling 05-area-filter 06-nms 07-grouping 08-tracker 09-crossings; do
    ffmpeg -loglevel error -y -i "$PREFIX-$f.png" -vf scale=460:230:flags=area -q:v 3 "$T/$f.jpg"
done

W=200; H=100; GAP=36; M=28
R1=24; R2=230
WIDTH=$((2*M + 5*W + 4*GAP)); HEIGHT=440

card() { # col y file name sub ds(0/1) pill
    local x=$((M + $1*(W+GAP))) y=$2
    local cx=$((x + W/2))
    local cls=box; [ "$6" = 1 ] && cls=ds
    echo "  <image x=\"$x\" y=\"$y\" width=\"$W\" height=\"$H\" href=\"data:image/jpeg;base64,$(base64 -w0 "$T/$3.jpg")\"/>"
    echo "  <rect class=\"$cls\" x=\"$x\" y=\"$y\" width=\"$W\" height=\"$H\" rx=\"4\"/>"
    echo "  <text class=\"name\" x=\"$cx\" y=\"$((y+H+22))\">$4</text>"
    if [ -n "$5" ]; then echo "  <text class=\"sub\" x=\"$cx\" y=\"$((y+H+40))\">$5</text>"; fi
    if [ -n "$7" ]; then
        local pw=$(( ${#7}*8 + 22 ))
        echo "  <rect class=\"pill\" x=\"$((cx-pw/2))\" y=\"$((y+H+30))\" width=\"$pw\" height=\"20\" rx=\"10\"/>"
        echo "  <text class=\"tag\" x=\"$cx\" y=\"$((y+H+44))\">$7</text>"
    fi
}
arrow() { # col y
    local x1=$((M + $1*(W+GAP) + W + 3)) y=$(( $2 + H/2 ))
    echo "  <line class=\"flow\" x1=\"$x1\" y1=\"$y\" x2=\"$((x1+GAP-8))\" y2=\"$y\"/>"
}

{
cat <<EOF
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 $WIDTH $HEIGHT" width="$WIDTH" height="$HEIGHT" font-family="Segoe UI, Helvetica, Arial, sans-serif">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="#555"/>
    </marker>
    <style>
      .box  { fill: none; stroke: #999; stroke-width: 1.5; }
      .ds   { fill: none; stroke: #2f6fd6; stroke-width: 3; }
      .name { font-size: 16px; font-weight: 600; fill: #222; text-anchor: middle; }
      .sub  { font-size: 12.5px; fill: #666; text-anchor: middle; }
      .tag  { font-size: 12.5px; font-weight: 600; fill: #2f6fd6; text-anchor: middle; }
      .pill { fill: #e3eefc; stroke: #2f6fd6; stroke-width: 1.2; }
      .flow { stroke: #555; stroke-width: 1.8; fill: none; marker-end: url(#arrow); }
      .legend { font-size: 12.5px; fill: #555; }
    </style>
  </defs>
  <rect width="$WIDTH" height="$HEIGHT" fill="#ffffff"/>
EOF
card 0 $R1 01-video           "Source video" ""                   0 ""
card 1 $R1 02b-mog2-threshold "MOG2"         "+ shadow threshold" 0 ""
card 2 $R1 03-morphology      "Morphology"   "open / close"       0 ""
card 3 $R1 04-labeling        "BFS labeling" ""                   1 "queue"
arrow 0 $R1; arrow 1 $R1; arrow 2 $R1
X3=$((M + 3*(W+GAP) + W/2)); X0=$((M + W/2))
echo "  <path class=\"flow\" d=\"M$X3,$((R1+H+58)) V$((R2-22)) H$X0 V$((R2-4))\"/>"
card 0 $R2 05-area-filter "Area filter" "" 0 ""
card 1 $R2 06-nms         "NMS"         "" 1 "max-heap"
card 2 $R2 07-grouping    "Grouping"    "" 1 "union-find"
card 3 $R2 08-tracker     "Tracker"     "" 0 ""
card 4 $R2 09-crossings   "Crossings"   "" 0 ""
arrow 0 $R2; arrow 1 $R2; arrow 2 $R2; arrow 3 $R2
cat <<EOF
  <rect x="$M" y="$((HEIGHT-30))" width="16" height="16" rx="3" fill="#e3eefc" stroke="#2f6fd6" stroke-width="2"/>
  <text class="legend" x="$((M+24))" y="$((HEIGHT-17))">honors-contract stage (key data structure in the pill)</text>
</svg>
EOF
} > "$OUT"

rsvg-convert -z 2 "$OUT" -o "${OUT%.svg}.png"
echo "wrote $OUT and ${OUT%.svg}.png"
