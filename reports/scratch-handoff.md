# Handoff: report drafting session (Nov 25, 2026)

Picks up from the Nov 24 state in CLAUDE.md. This session started the final report: an algorithms
section, a pipeline figure, and an appendix. Nothing is committed yet.

## Files created this session (all untracked)

| File | What it is | Written by |
|---|---|---|
| `reports/scratch-algorithms-table.md` | Draft report section: intro paragraph, summary table (stage / version / algorithm / step / complexity / measured), "How each was checked", Analysis (BFS vs. propagation, heap vs. sort NMS), synthetic NMS benchmark with description, short NMS-frequency result, Notes for the write-up | Claude, directed by Julian |
| `reports/scratch-appendix.md` | Appendix A: how often NMS fires (A.1 per-clip frames, A.2 overlapping pairs and max IoU, A.3 interpretation) | Claude |
| `docs/media/pipeline-diagram.svg` | Pass 1 figure: 9 boxes in two rows, names only; BFS / NMS / Grouping highlighted with `queue` / `max-heap` / `union-find` pills | Claude |
| `docs/media/pipeline-diagram-thumbs.svg` + `.png` | Pass 2 figure: same layout with a cropped still per stage (`ucsd-i5-incoming` frame 1208, crop x 300-760, y 30-260 at 0.5 scale; silver car on the right splits into 2 components and grouping merges it) | Claude |
| `scratch/stage_stills.cpp` | `<video> <frame> <x> <y> <w> <h> [scale] [prefix]` writes one PNG per stage; `<video> scan [scale] [morph=1] [area=1]` lists frames where NMS/grouping act and prints a SUMMARY (NMS frames, overlapping pairs, max IoU). Dummy count line for clips without one. **No Makefile rule**: build with `g++ -std=c++17 -O2 scratch/stage_stills.cpp src/ccl.cpp src/heap.cpp src/nms.cpp src/unionfind.cpp src/group.cpp src/meta.cpp src/tracker.cpp -o build/stage_stills.exe $(pkg-config --cflags --libs opencv5)` | Claude |
| `scratch/pipeline_figure.sh` | Rebuilds the thumbnail figure from `build/stages/dslr1208-*.png` (ffmpeg, base64, rsvg-convert; usage at the top) | Claude |

Commit attribution: everything above was written by Claude, so it takes the Co-Authored-By line.

## Findings this session

- **Benchmarks re-run Nov 25** (`-O2`, `ucsd-i5-incoming`, 0.5): BFS 0.83 vs. propagation 20.3 ms/frame at 4-conn (24x), 0.90 vs. 7.9 at 8-conn (8.8x); OpenCV 0.50 / 0.44. Nov 23 run gave 0.68 vs. 17.0; pick one run or a range. **NMS re-run Nov 29** after the brute-force rewrite (full clips, `-O2`, 0.5, after area filter, us/call heap vs. selection scan): `ucsd-i5-incoming` 0.157 vs. 0.148, outgoing 0.291 vs. 0.253, `urban-road` 0.077 vs. 0.072; 0 mismatches in 9,740 frames. Synthetic dense n=10,000: 40.6 vs. 104 ms (2.6x). (The Nov 25 sort-based numbers, 0.18 vs. 0.17, are superseded.)
- **Why propagation is slow:** labels flow right/down within a sweep but only one pixel per sweep left/up; 8-conn's up-right neighbour lets labels flow down-left in one pass, so fewer sweeps. The gap depends on blob shape, not size (the "grows with blob size" Notes bullet was fixed Nov 29).
- **The benchmarks are `-O2` but `main` is built `-g`** (debug). OpenCV stages are optimized either way, so a `-g` timing over-weights Julian's own stages.
- **NMS almost never fires:** 2 of 23,454 post-warm-up frames across 12 clips; without morphology, 231 (up to 5% on the Auckland clips). Likely the 7x7 close fuses fragments; not small islands (the area filter is on in both runs, and nested boxes have low IoU). Inferred from counts, not checked on frames. Raw scan output in `build/nmsscan/` (gitignored).
- **Heap vs. brute-force (selection-scan) NMS are equivalent at real sizes** (rewritten Nov 29; the Nov 25 text compared the heap with a sort). Identical output on every post-warm-up frame of three clips and on every synthetic size. At 1.7-8.8 blobs per frame the scan's O(n^2) ordering is a handful of comparisons, so it is as fast as the heap (slightly faster). The heap's O(n log n) ordering only shows on synthetic dense input (10,000 boxes: 41 ms vs. 104 ms, 2.6x). On sparse input the shared keep check, O(n x K) with K = blobs kept at the end (worst case O(n^2)), dominates both: heap n 1,000 -> 10,000 took ~1,180 -> ~112,000 us (~95x, near-quadratic; Nov 25: 1,106 -> 120,310). NMS itself suits detector pipelines with duplicate proposals; connected components don't produce duplicates. A heap would fit better in the tracker's candidate matching (pop nearest, stop when all tracks or blobs are matched).
- T = `tracks_.size()` at the start of `Tracker::update` (all live tracks, confirmed or not); B = the grouped blobs passed to `update`.
- Removed from the table: the union-find group-ID "brute force" (it is Claude's test reference in `unionfind_check`) and the KD-tree (never built).

- **Full-clip labeling benchmark (Nov 25, later):** `scratch/ccl_bench.cpp` changed by Claude to stream masks (no storing) and default to the whole clip (`frames=0`). Results for `ucsd-i5-incoming`, outgoing and urban-road are in the Analysis table of `scratch-algorithms-table.md`; raw output in `build/cclbench/`. Speedup 17.5-104x (4-conn), 8.4-63x (8-conn); urban-road is the outlier (1920x1080 masks, 10x the foreground). The urban-road run takes over 10 minutes (propagation ~0.5 s/frame).

## Open decisions (Julian's)

1. **NMS framing. RESOLVED Nov 29: option (b).** Julian rewrote `brute_force_nms` as the selection scan; the table, Analysis paragraph and Notes are updated and the numbers re-run on three clips (see Findings). Original text: Options: (a) relabel sort NMS as "sort-based alternative" and report heap = sort honestly, with the Appendix A finding; or (b) Julian rewrites `brute_force_nms` as an O(n^2) selection scan (scan for the best by `prefer`, keep check unchanged) for a textbook three-way comparison labelled as an illustration. Last discussed: leaning toward (b), then questioning whether the heap fits the problem at all. Not decided. Navigator mode: Julian writes it.
2. **Table edits: applied Nov 29** (keep-check rows now "O(n x K), worst case O(n^2)", K defined in the footnote; the Appendix A finding is already cited in the Analysis paragraph via "2 of 23,454 frames"). Original text: keep-check rows -> "O(n x K), worst case O(n^2)" plus K in the footnote; mention the Appendix A finding in the NMS Analysis paragraph. (The "NMS at larger n" synthetic section was removed Nov 25 as a side-story, so the 109x growth is no longer cited; numbers stay in this file and `nms_bench` Part 2 still produces them.)
3. **Stacked bar of per-stage time in `main`.** Julian adds `steady_clock` timers per stage in `main` (decode, resize, MOG2, threshold+morphology, labeling, area filter, NMS, grouping, tracker), headless. Pending choices: `-O2` build (recommended) vs. `-g` vs. both; one bar per clip (`ucsd-i5-incoming`, outgoing, urban-road); median of 3 runs; optional bar with brute-force labeling swapped in (needs a switch). Claude builds, runs and charts (load the `dataviz` skill first).
4. **NMS thumbnail** shows nothing suppressed (honest); the only alternative is `urban-road` frame 1102 (different clip).

## Still open from the Nov 24 handoff

- `urban-road` misses 471 and 922 may be caused by grouping (untested).
- Causes of `ucsd-i5-outgoing` 326 (speck cloud) and `urban-road` 2223: state "not identified".
- `mog2_tune` / `warmup_check` still use area 100 (main uses 200); re-run or state it if warm-up numbers are quoted.
- Stretch structures (ring buffer, KD-tree) dropped; say so and why.
- Limitations: `maxGapY` calibrated only for scale 0.5; grouping assumes vertical traffic.
- CLAUDE.md does not yet mention `stage_stills`, `pipeline_figure.sh`, the figures or the report drafts.
