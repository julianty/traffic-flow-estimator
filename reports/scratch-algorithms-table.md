# Scratch: algorithms and their brute-force counterparts

The labeling and non-max suppression steps each have a simpler, brute-force alternative: label propagation for BFS labeling, and a repeated linear scan for the max-heap NMS. As part of the honors contract, I implemented both brute-force versions and timed them against my versions on the same inputs, checking that the outputs agree exactly. The table also lists fragment grouping and frame-to-frame matching for completeness, but those were checked for correctness only, not timed. The data and analysis follow.

Draft section for the final report. Numbers come from `build/ccl_bench.exe` and
`build/nms_bench.exe` (both `-O2`, defaults: `ucsd-i5-incoming`, `--scale 0.5`,
960x540), re-run on Windows on Nov 25, 2026.

## Summary table

| Stage | Version | Algorithm | Step | Time complexity | Measured, mean per call at `--scale 0.5` (`ucsd-i5-incoming` / outgoing / `urban-road`) |
|---|---|---|---|---|---|
| Connected-components labeling | Implemented | BFS flood fill | Scan + flood fill, with blob stats | O(P) | 4-conn: 0.97 / 0.88 / 5.34 ms/frame; 8-conn: 0.92 / 0.80 / 5.83 ms/frame |
| | Brute force | Label propagation | Initialize unique labels | O(P) | 4-conn: 21.4 / 15.5 / 557 ms/frame (21.9x / 17.5x / 104x slower than BFS); 8-conn: 9.6 / 6.7 / 365 ms/frame (10.4x / 8.4x / 63x) |
| | | | Sweeps until no label changes | O(P x S) | |
| | | | Collect blob stats per label (ordered map) | O(P log L) | |
| Non-max suppression | Implemented | Max-heap NMS | Bottom-up heap build | O(n) | 0.16 / 0.29 / 0.08 us/call (`ucsd-i5-incoming` / outgoing / `urban-road`) |
| | | | Pop every blob | O(n log n) | |
| | | | Keep check against kept blobs | O(n x K), worst case O(n^2) | |
| | Brute force | Selection-scan NMS | Scan the remaining blobs for the best by the same ranking, remove it (swap and pop); repeated n times | O(n^2) | 0.15 / 0.25 / 0.07 us/call |
| | | | Keep check against kept blobs | O(n x K), worst case O(n^2) | |
| Fragment grouping | Implemented | Union-find, path compression + union by rank | Find / union | O(α(n))<sup>*</sup> amortized | Not timed |
| | | | Pair tests | O(n^2) | |
| Frame-to-frame matching | Implemented | Greedy nearest-first over all pairs | Build candidate pairs within the gate | O(T x B) | Not timed |
| | | | Sort candidates by distance | O(TB log TB) | |
| | | | Greedy assignment pass | O(T x B) | |

P = pixels in the mask, S = number of propagation sweeps (O(P) in the worst case, e.g. a long snake-shaped blob), L = components found by labeling, n = blobs into NMS or grouping, K = blobs kept by NMS (the final size of the kept list), T = live tracks held by the tracker at the start of each frame's matching step (confirmed or not, including tracks that missed recent frames but haven't been dropped yet), B = blobs passed to the tracker (the grouped blobs, after the area filter, NMS and grouping).

<sup>*</sup> α(n) is the inverse Ackermann function. It grows so slowly that α(n) ≤ 4 for any n that could physically occur, so in practice each operation takes constant time.

### How each was checked

**Labeling.** BFS `label` was compared frame by frame against `cv::connectedComponentsWithStats` (`ccl_check`) at both 4- and 8-connectivity. Boxes, areas and centroids matched with 0 mismatches. `ccl_bench` also compares BFS against brute-force propagation: 0/100 mismatches (label image and blobs, same order). For scale, OpenCV's own labeler took 0.50 ms/frame (4-conn) and 0.44 ms/frame (8-conn) on the same masks.

**NMS.** `heap_check` pops `BlobMaxHeap` dry over random inputs (sizes 0-1000, many ties). It compares the result with an independently sorted copy and with `std::priority_queue`: 233,800 pops, 0 failures. `nms_check` covers hand-made cases (empty, identical, disjoint, touching, a chain, the exact threshold boundary) plus 2,000 random trials of the NMS properties. `nms_bench` compares the heap NMS with the brute-force selection-scan NMS on every post-warm-up frame of three clips: 0 output mismatches in 9,740 frames (2,852 + 4,758 + 2,130), before and after the area filter, plus identical outputs on every synthetic size.

**Grouping.** `unionfind_check` runs random `unite` sequences against a simple test reference that keeps one group ID per element and relabels a whole group on each union: 804,000 unions, 0 failures. `group_check` (28,649 checks) uses the real boxes from the observed double counts, boundary cases, chains and random inputs.

**Matching.** No unit check. It is checked end to end by grading the counts against hand-counted ground truth (`scratch/grade.py`).

## Analysis

**BFS vs. label propagation.** BFS labeling ran faster than brute-force label propagation. BFS grows from a single pixel and visits each neighbor until the full set of pixels forms a connected component. Label propagation is a raster scan (top-bottom, left-right) over the full image that sweeps a label down and right, so if a label must propagate up or to the left, it needs multiple sweeps across the full image to do so. Comparing the mean time per frame over the full length of three clips, BFS was 17.5-104x faster with 4-connectivity and 8.4-63x faster with 8-connectivity.

| Clip | Frames | Mask size | Mean foreground (px) | Connectivity | BFS (ms/frame) | Propagation (ms/frame) | Speedup | OpenCV (ms/frame) |
|---|---|---|---|---|---|---|---|---|
| `ucsd-i5-incoming` | 2,852 | 960x540 | 18,806 | 4 | 0.97 | 21.4 | 21.9x | 0.50 |
| | | | | 8 | 0.92 | 9.6 | 10.4x | 0.43 |
| `ucsd-i5-outgoing` | 4,758 | 960x540 | 12,925 | 4 | 0.88 | 15.5 | 17.5x | 0.47 |
| | | | | 8 | 0.80 | 6.7 | 8.4x | 0.41 |
| `urban-road` | 2,130 | 1920x1080 | 194,718 | 4 | 5.34 | 557 | 104x | 2.14 |
| | | | | 8 | 5.83 | 365 | 63x | 1.58 |
| `urban-road` at `--scale 0.25` | 2,130 | 960x540 | 49,456 | 4 | 1.13 | 58.0 | 51x | 0.48 |
| | | | | 8 | 1.31 | 37.5 | 29x | 0.39 |

Every post-warm-up frame of each clip (frame 121 to the end), `--scale 0.5`, `-O2`, one run per clip (`build/ccl_bench.exe`, Nov 25). BFS and propagation produced identical label images and blobs on every frame. `urban-road` is a 4K clip, so its masks at 0.5 are 4x the pixels of the others, and its cars are close to the camera (10x the foreground pixels of `ucsd-i5-incoming`). The last row reruns `urban-road` at 0.25 so its masks match the others in size: the speedup halves (104x -> 51x, 63x -> 29x) but stays above the I-5 clips, because its blobs are still much larger in pixels (about 3 blobs per frame sharing 2.6x the foreground of `ucsd-i5-incoming`).

<!-- Previous version, kept for reference: BFS labeling ran 24x faster than label propagation at 4-connectivity (0.83 vs. 20.3 ms/frame) and 8.8x faster at 8-connectivity (0.90 vs. 7.9 ms/frame). BFS visits each foreground pixel once, while propagation re-scans the whole image until a sweep changes nothing, so its cost grows with the number of sweeps. Within a sweep, the smallest label flows right and down across a blob at once but moves left or up only one pixel per sweep, so ragged or concave blobs need many sweeps. 8-connectivity adds the up-right neighbor, which is already updated in the current sweep, so labels can also flow down-left in a single pass; that cuts the sweep count enough to outweigh checking twice as many neighbors. The difference matters in the pipeline: at 4-connectivity, propagation alone takes longer than the whole 16.7 ms frame budget at 60 fps, while BFS uses about 5% of it. -->

<!-- Nov 29: the summary table's "Measured" column now uses the full-clip numbers from the table above (the old 100-frame ucsd-i5-incoming numbers, 0.83 / 20.3 / 24x and 0.90 / 7.9 / 8.8x, are superseded). -->



**Max-heap vs. selection-scan NMS.** The brute-force version has no ranking structure: it scans the remaining blobs for the best one, removes it, runs the same keep check, and repeats, so ordering costs O(n^2) instead of the heap's O(n log n). On every post-warm-up frame of three clips the two returned identical output, and they ran in about the same time (after the area filter, per call: `ucsd-i5-incoming` 0.16 us heap vs. 0.15 us scan, outgoing 0.29 vs. 0.25, `urban-road` 0.08 vs. 0.07). With 1.7-8.8 blobs per frame on average (at most 18), the scan's quadratic cost is a handful of comparisons and the heap's bookkeeping is not repaid, so the scan is even slightly faster. The heap only pulls ahead on synthetic inputs far larger than any real frame: with 10,000 boxes piled on a small canvas (most suppressed) it took 41 ms vs. 104 ms for the scan (2.6x), and at 1,000 boxes 1.3 vs. 1.8 ms. With sparse boxes (most survive) the gap shrinks to 112 vs. 144 ms at 10,000, because the shared keep check, O(n x K), dominates. So the asymptotic difference is real but not noticeable at this scale. The morphology pass removes a lot of overlaps, so non-max suppression as a step produces nearly no gains. Since NMS is built for detectors that output many candidate bounding boxes with overlap, the fit for this pipeline is not great, as the connected components labeling produces a single candidate by design. My analysis found that NMS changed the result of only 2 of 23,454 frames in our source video set.

<!-- Nov 29: brute-force NMS rewritten as the O(n^2) selection scan; nms_bench re-run on all three report clips (full clips, `-O2`, 0.5, raw output in build/nmsbench/{dslr,outgoing,urban}.txt via scratch/run_nms_bench.sh). Synthetic numbers are the same on every clip (fixed seed), quoted once. Single run each; the sparse n=100 outgoing cell (33 us) is a timing outlier, the other clips show ~10 us. -->

<!-- Previous version (sort-based brute force), kept for reference: Heap NMS and sort NMS ran in the same time on the real clip (0.18 vs. 0.17 us per call), with identical output on all 300 frames. With only 4-5 blobs per frame there is almost nothing to order, so constant overheads outweigh any asymptotic difference. The two versions differ only in how they order the blobs, and since NMS pops every blob, the heap's O(n) build plus n pops costs O(n log n), the same as the sort. Both then run the same keep check against the kept blobs, which costs O(n x k) and grows faster than either ordering step. -->


## How often NMS changes the result

On real footage, NMS almost never removes anything. With the pipeline as built, it changed the blob list on 2 of 23,454 post-warm-up frames across all twelve usable clips. The morphology pass is what keeps it idle: the 7x7 close most likely fuses neighbouring fragments of a vehicle into one component before NMS sees them. With morphology turned off, NMS fires on up to 5% of frames. NMS stays in the pipeline as a cheap safeguard, but the heap is a data-structure exercise here, not an accuracy gain. The per-clip counts are in Appendix A.

## Notes for the write-up

- **Labeling is the one real win.** BFS beats propagation by 8.4-104x on real masks (full clips). The gap comes from the number of sweeps propagation needs, which depends on blob shape (labels move right/down in one sweep but left/up only one pixel per sweep), so ragged or concave blobs cost the most. `urban-road` is the outlier because its masks have 10x the foreground pixels of `ucsd-i5-incoming`. 8-connectivity needs fewer sweeps (labels spread diagonally too), which is why its ratio is smaller.
- **The heap gives no speedup for NMS on real frames, and that is expected.** The brute-force scan costs O(n^2) for ordering and the heap O(n log n), but at 1.7-8.8 blobs per frame the whole call takes well under a microsecond either way, and the scan is marginally faster. Both versions share the same O(n x K) keep check, which dominates on sparse inputs. The heap wins clearly only on synthetic dense inputs (2.6x at 10,000 boxes). A heap would also win with early stopping (for example, keep only the top m blobs), which this NMS doesn't do.
- **Union-find was checked for correctness, not timed.** At under 10 blobs per frame, the O(n^2) pair test costs more than the union-find bookkeeping.
- **The KD-tree was not built**, along with the ring buffer. With under 10 blobs and tracks per frame, all-pairs matching is cheap. The error analysis also found no tracking errors to fix: every real error was a fragmented or merged blob.
- **Timing variance:** the Nov 23 `ucsd-i5-incoming` run (100 frames) gave 0.68 ms vs. 17.0 ms for 4-connectivity labeling (25x), and the Nov 25 100-frame run gave 0.83 vs. 20.3 ms (24x). The full-clip run in the table gives 0.97 vs. 21.4 ms (21.9x), so absolute times move by about 30% between runs while the ratio stays 22-25x. Cite the full-clip table. All numbers in the summary table are means over every post-warm-up frame of each clip, from a single run each.
- Brute-force NMS is the textbook selection scan (find the best remaining blob, repeat), rewritten by Julian on Nov 29. The earlier sort-based version (Nov 23) ran at the same speed as the heap (0.17 vs. 0.18 us/call on `ucsd-i5-incoming`) and is no longer in the code.
