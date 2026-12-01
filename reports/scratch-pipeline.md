# Scratch: Section 2, The Pipeline (points to hit)

Outline only; the body text is Julian's to write. Facts were checked against `src/main.cpp`, `src/tracker.cpp` and `CLAUDE.md` on Nov 30. Items in [brackets] are for you to decide or confirm. Numbers in other sections (benchmarks, grades) are not repeated here; cross-reference them.

## 2. The pipeline

### 2.0 Overview and conventions (short, before the stages)

- Refer back to Figure 1 (pipeline diagram with stills); one sentence per stage is enough here, the detail follows below.
- Input: a video plus a two-point count line per clip, stored in `source-videos/meta.json` (full-resolution coordinates). Output: a crossing count, and optionally one CSV row per crossing (`--event_out`).
- Everything runs at `--scale 0.5` (frames shrunk with `INTER_AREA` before MOG2); every pixel constant below is in half-scale pixels. State this once so each stage doesn't repeat it.
- Per-frame order, one line: resize -> MOG2 -> threshold -> open -> close -> label -> area filter -> NMS -> grouping -> tracker.
- Convention for each stage subsection (suggested, keeps the section parallel): what goes in, what comes out, the parameters, why that choice, who wrote it (yours vs. OpenCV).
- [Decide whether to also describe the warm-up: counting is switched off for the first 120 frames because MOG2 has not learned the background yet (ghosts of frame 1's vehicles). Fits best as a note under 2.1.]

The first step of the pipeline is the Mixture of Gaussians (MOG2) background subtraction. It produces an image that has two possible pixel values (0, 255) which represent pixels that the algorithm marks as background, 0, and foreground, 255.
After this step, there is an image processing step referred to as morphology. There are two passes, the "open" pass, which removes small specks of foreground pixels, and a "close" pass which closes holes in an otherwise connected component. This effectively extends and then smooths the foreground masks in the image.
The labeling pass is where connected components are determined via breadth first search of the foreground pixels. Each connected component is labeled. These labeled components constitute the first estimations for the contours of vehicles.
The next step is an area filter, which drops connected components that are smaller than a chosen pixel area size.
After this, the non-max suppression stage looks for any overlapping bounding boxes, and takes the higher-ordered box and removes the lower-ordered box from the array of connected components.
Once this is done, the union-find step groups nearby connected components if they are within a set number of pixels of each other.
At this point, the array of connected components (car contours) are matched to those on the previous frame based on a nearest neighbor calculation.

### 2.1 Background subtraction (OpenCV MOG2, third-party)

- Why background subtraction: the camera is fixed, so anything that moves relative to the learned background is a vehicle candidate; no training data needed.
- MOG2 models each pixel as a mixture of Gaussians and flags pixels that don't fit. Say that much and no more; it isn't yours.
- Parameters in `main.cpp`: `history` 500, `varThreshold` 16 (both the OpenCV defaults), `detectShadows = true`, and a **fixed learning rate of 0.003** passed to `apply`.
- Why the fixed rate: the automatic rate is very fast early and then settles near 1/history; the slow fixed rate cut vehicle fragments on `auckland-hwy` (Oct 17, judged by eye on 2-4 frames per clip, no ground-truth masks). `varThreshold`, blur and `history` made little difference. [Say "tuned by eye on the Auckland clips" honestly.]
- Shadows: with `detectShadows` on, MOG2 labels shadows 127 and foreground 255. The binary threshold at 200 keeps only 255, so shadow pixels are dropped (confirmed: 22.1M shadow pixels over 400 frames, 0 after the threshold).
- Warm-up: with a fixed low rate the first frames contain ghosts of whatever was in frame 1 (170k foreground pixels at frame 10 vs. 10k with the auto rate). Measured with `warmup_check`: settles at ~97 / 70 frames on the Auckland clips, plus a 15-frame margin, so `warmupFrames` = 120. Tracker counting is disabled until frame 121. This is also why ground truth only counts vehicles after frame 120. [The I-5 clips settle sooner, ~16-69 frames; 120 still covers them.]

Background subtraction is a classic method to detect movement in a video feed. This method uses past data to determine if any pixels in the current frame are different by subtracting its current pixel value with its historical average. Hence background subtraction. Each pixel color's history, R, G, B, are represented as a gaussian and maintains a mean $\mu$. Which is why it's called specifically a mixture of gaussians (MOG).

The MOG2 algorithm in this pipeline is sourced from OpenCV. The parameters are `history`, `varThreshold`, `detectShadows`, and a learning rate.
`history` determines how many frames back should contribute to the gaussian distribution of the current frame. `varThreshold` is the variance threshold wherein a pixel is determined to be a foreground pixel. `detectShadows` is a boolean flag for the algorithm that modifies the output to include shadow pixels as 127 (vs foreground 255).
For my pipeline, I chose to keep the defaults for `history` (500) and `varThreshold` (16), and set the learning rate to 0.003 (it's a variable rate for the default). I set the learning rate by eye, examining a clip with different learning rates.
Since MOG2 relies on a history of pixel data, it introduces a warm-up period wherein foreground pixels cannot be estimated reliably. Counting the car crossings should only happen after a sufficient amount of past data is collected. I estimated that to be around 120 frames. This is reflected in the data.

### 2.2 Morphology (OpenCV, third-party)

- Input: the binary mask. Output: a cleaned mask.
- Open with a 3x3 rectangle first (removes isolated specks), then close with a 7x7 rectangle (fills gaps so one vehicle becomes one connected region). Order matters: opening first so the close doesn't grow noise.
- Why 7: of none/3/5/7/9 on `auckland-hwy`, 7 gave the fewest fragments; 9 started merging neighbouring cars.
- Two consequences you already measured, worth one sentence each: the close is what keeps NMS nearly idle (Appendix A), and it can fuse two close vehicles (the merged-vehicle failure on `urban-road`).

The image processing pass, called morphology, is implemented using the OpenCV library. The "open" pass removes small isolated foreground pixels produced by the MOG2 algorithm. These are sometimes produced by small camera movements or non-vehicle objects moving in the scene.
The "close" pass fills gaps between foreground pixels which are sometimes caused by glass reflections, or parts of cars that match the color of the road underneath.
Each of these passes requires a kernel size. I chose a 3x3 kernel for the "open" pass, and a 7x7 kernel for the "close" pass. Various kernel sizes were tested with the "close" pass (0,3,5,7,9), and at 9x9, I noticed cars were being merged in one of my source videos. At 7x7, the number of connected components was at the minimum without merging cars.

### 2.3 Connected-components labeling (**your BFS**)

- Input: binary mask. Output: a label image (0 = background) and a list of `Blob {bounding_box, area, centroid}`, numbered in scan order.
- Algorithm in plain words: scan the mask; at each unlabeled foreground pixel start a BFS flood fill with a queue, labelling every reachable pixel and accumulating area, bounding box and centroid sum on the way. Each pixel enters the queue once, so O(P).
- Connectivity: 4 by default (`--kneighbors`); 4 vs. 8 gave identical results after the 7x7 close, so 4 is used.
- Correctness: matches `cv::connectedComponentsWithStats` frame for frame at both connectivities (0 mismatches) and has a debug check that blob areas sum to the foreground count. Point to Section 3 for the comparison with label propagation; don't repeat numbers here.
- Area filter (a pipeline stage in `main`, erase-remove): blobs under **200 px** are dropped (raised from 100 on Oct 24). It removes specks, small occluders and debris. [Mention that motorcycles could fall under it; `urban-road` has two in the ground truth.]
- [Optional: Figure with BFS on a small grid, if you planned a "BFS grid" figure per the Nov 23 plan.]

The connected component labeling step was written by myself. The step makes use of a BFS flood-fill using a queue. The algorithm works as follows. The image is scanned top-bottom left-right. When a foreground pixel is encountered, it enters a queue, and a BFS flood-fill is initiated with that pixel. Each pixel enters the queue once, so the algorithm is O(P).
The connectivity of pixels was tested with a 4-neighbor and an 8-neighbor approach. The two give identical results after the 7x7 close step, so 4-neighbor connectivity was used.
The correctness for the algorithm was checked against the OpenCV algorithm `cv::connectedComponentsWithStats` frame by frame, and had 0 mismatches.
Part of this step is the area filter which drops connected components with fewer than 200 pixels. One consequence is that some small vehicles such as motorcycles in the distance can be dropped during this step.

![BFS labeling on a 10x5 mask in three panels: the scan finds a seed, BFS visits the blob in numbered order, and each blob gets a label, bounding box and centroid](../docs/media/bfs-grid.png)

_Figure 3. BFS connected-components labeling on a 10x5 example mask (4-neighbor connectivity, neighbors visited up, left, right, down, as in `src/ccl.cpp`). The scan reaches the first foreground pixel and starts a flood fill from it (panel 1). The numbers in panel 2 are the order pixels leave the queue; the shade shows distance from the seed. The scan later reaches the second blob and repeats the process (panel 3), recording area, bounding box and centroid for each._

### 2.4 Non-max suppression (**your max-heap**)

- Input: the filtered blob list. Output: the blobs with overlapping duplicates removed.
- Algorithm: build a max-heap on blob area (O(n) bottom-up build), pop the largest, keep it unless its IoU with an already kept blob is **strictly greater than 0.5**, repeat. Ties in area go to the smaller y, then the smaller x so the output is deterministic.
- Honest framing, already in the Section 3 draft: NMS is designed for detectors that emit many overlapping proposals; connected components don't produce duplicates, so it changed the blob list on only 2 of 23,454 frames. It stays as a cheap safeguard.
- Known limit: IoU is intersection over union, so a small box nested in a big one scores near 0 and survives. Decided Oct 21 to keep plain IoU rather than an intersection-over-smaller rule (non-standard).
- One sentence pointing to Section 3 and Appendix A for the numbers.

Non-max suppression follows the labeling step. The purpose of non-max suppression is to remove overlapping bounding boxes. The step was written by myself. We use the intersection over union (IoU) score to determine the overlap of bounding boxes.

The algorithm proceeds as follows. First, build a max-heap based on the total area of each labeled connected component. Pop the largest one, check it's intersection over union (IoU) score for each of the connected components in the `keep` array, if none of its scores exceeds a threshold (0.5), add it to the `keep` array. Building the max-heap is O(n), the pop is O(log n), and comparing to `keep` is O(k) where k is the number of kept components, and degenerates to O(n) if all the components are kept.

### 2.5 Fragment grouping (**your union-find**)

- Why it exists: after the first grade (Nov 4-6) every real false count on the I-5 clips was one vehicle split into two blobs (a car, a maintenance truck, an SUV's roof rack). Grouping was added before the tracker to merge those. It was not in the original plan.
- Rule: two blobs belong to the same vehicle when (a) their x-extents overlap by at least **0.5** of the narrower box's width and (b) the vertical gap between the boxes is at most **10 px** (0 if they overlap). All pairs are tested (O(n^2), fine at under 10 blobs per frame).
- Union-find holds the groups: `unite` for each passing pair, `find` to read the group of each blob; path compression and union by rank. Each group becomes one `Blob`: union of the boxes, summed area, area-weighted centroid.
- Why the x-overlap test: keeps cars in adjacent lanes apart. Why a y gap: fragments of one vehicle are stacked in y.
- Effects (cross-reference Section 4): first-grade false counts 2 -> 0 and 1 -> 0 on the two DSLR clips.
- **Limits to state**: `maxGapY` is only calibrated at scale 0.5; the rule assumes traffic that flows mostly vertically in frame (fragments stacked in y), so it doesn't suit `urban-road`'s horizontal flow; a possible cost on `urban-road` (misses 2 -> 4, causes at 471 and 922 not checked; see the Nov 24 notes).
- [Figure: `docs/media/grouping-before-after.png` (frame 1203) fits here.]

Fragment grouping is the next step of the pipeline. It exists for the case of a single car being incorrectly fragmented into multiple pieces. The morphology step plays a significant part in preventing this, but some cases still produce this fragmentation. This step finds bounding boxes that are near each other, and combines them into a single label if these conditions are met:
(a) their x-extents overlap by at least **0.5** of the narrower box's width and (b) the vertical gap between the boxes is at most **10 px** (0 if they overlap). All pairs are tested (O(n^2), fine at under 10 components per frame).
Union-find is a data structure that groups elements together by constructing trees, where each tree's root identifies its group. When two components are united, the root with the lower rank becomes a child of the root with the higher rank, and its whole subtree comes with it. This is called union by rank, and it keeps the trees shallow.
When a find operation walks up from a component to its root, it points every component it passed directly at the root. This is path compression, and it makes later find operations faster.
In the grouping step, every pair of components that passes both tests above is united. Afterward, each resulting group is merged into one component: the union of the bounding boxes, the summed area, and the area-weighted centroid.

These were tuned for the highway footage, hence favoring the vertical gap. To generalize, I suggest computing a perpendicular vector from the crossing line. The crossing line is determined by the operator as perpendicular to traffic flow, so a line parallel to traffic flow can be derived from it. The gap criterian can be based on a projection onto the vector parallel to the traffic flow.

### 2.6 Tracking and counting (greedy nearest-first; the tracker is yours, no special structure)

- Input: grouped blobs plus the count line. Output: the list of crossing events on that frame and a running count.
- Tracks: each has an ID, centroid, previous centroid, `missed`, `hits`, `counted`.
- Matching: build all (track, blob) pairs whose centroid distance is under **100 px**, sort by distance, then walk nearest-first assigning each track and each blob at most once (greedy). Complexity O(T x B) pairs, O(TB log TB) for the sort.
- Life cycle: matched -> update centroid, `hits++`; unmatched track -> `missed++`, erased at **5** misses; unmatched blob -> new track. A track is **confirmed after 3 hits**; only confirmed tracks can be counted.
- Counting: a track counts once, on the frame when the sign of the centroid's side of the count line changes (cross product with the line's two points) and counting is enabled (frame > 120).
- Ground-truth rule for the same event: the middle of the vehicle crosses the line (that is why the centroid is used and why the pipeline's crossings lead the human marks by ~2 frames).
- **Limits to state**: the line is treated as infinite, so the line must sit where no off-road blobs cross that y; a crossing before confirmation is lost; a missed track keeps its stale position (no velocity prediction, which is where the unbuilt ring buffer would have helped); the 5-frame and 120-frame constants are in frames, so they cover less than half the time at 60 fps than they did at the 25 fps they were first tuned on.
- [Optional sentence: a KD-tree would speed up the nearest-neighbour search; at under 10 tracks per frame the all-pairs search is not the bottleneck. Already in the Section 1.5 text, so cross-reference rather than repeat.]

The tracking component was also written by myself. In each frame, the connected components have now gone through several stages of filtering. A track has several properties that are calculated at every frame. These properties are the centroid, # of frames including it, and # of frames excluding it. The centroid is how objects in frames are associated with a track.
This is done by comparing each connected component's centroid with each track's centroid.

<!-- The nearest neighbor to every connected component is found, and if the L2 distance is within a threshold (100px in our case), the associated track counts that connected component as the same object as it had been tracking.  -->

All pairs of component centroid and track centroid distances are calculated and sorted. The algorithm then greedily assigns components to tracks based on the smallest distance. In the worst case, the number of pairs is T\*B.
The complexity of this algorithm is O(TB log TB) where T is the number of tracks, and B is the number of connected components (b is for "blobs", a general term for groups of associated pixels). This is because the pair-wise distance array is TB units long, and is sorted in a O(n log n) algorithm. Hence O(TB log TB).

A track is created when a connected component is not matched to a track's centroid within 100px. The track is deleted when it is not associated with a connected component in 5 consecutive frames.

Crossings are counted using the track data. If a track's centroid crosses over the count-line, then the traffic counter is incremented. In order to avoid noisy tracks, I introduced a 3 frame minimum in order for a track to be eligible for counting.

Since some of these parameters are based on frame counts, and not time, they vary for different frame-rate videos. For instance, a 60FPS video is about 16ms/frame vs a 30FPS video at 33ms/frame. Scaling the criterion based on frame rate, is recommended.

### 2.7 Parameters and where they came from (optional table, would shorten the stage text)

| Parameter                                   | Value            | Where         | How chosen                                   |
| ------------------------------------------- | ---------------- | ------------- | -------------------------------------------- |
| Scale                                       | 0.5              | `--scale`     | speed/mask quality; all tuning done at 0.5   |
| MOG2 history / varThreshold / learning rate | 500 / 16 / 0.003 | `main.cpp`    | defaults, fixed rate tuned by eye            |
| Mask threshold                              | 200              | `main.cpp`    | drops the shadow label (127)                 |
| Open / close kernel                         | 3x3 / 7x7        | `main.cpp`    | 7 best of 3-9 on `auckland-hwy`              |
| Area filter                                 | 200 px           | `main.cpp`    | raised from 100 on Oct 24                    |
| NMS IoU threshold                           | 0.5              | `main.cpp`    | [no sweep; say "default"?]                   |
| Grouping `minXOverlap` / `maxGapY`          | 0.5 / 10 px      | `main.cpp`    | sized from real double counts (`blob_dump`)  |
| Match distance / max missed / min hits      | 100 px / 5 / 3   | `tracker.cpp` | [chosen by hand on `auckland-hwy`; no sweep] |
| Warm-up                                     | 120 frames       | `main.cpp`    | measured with `warmup_check`                 |

- Point to make once: **tuned on the Auckland clips (Weeks 2-5) and then `ucsd-i5-incoming`; the validation clips were not re-tuned.** That is the fairness statement the results in Section 4 rest on. [Confirm: the pipeline constants did not change after Nov 1 except grouping, which was built from the main clip's errors.]
- [Decide: table in the body, or in an appendix with the stage text citing values inline.]

This table is a summary of the parameters chosen in the pipeline. They were tuned on a small set of clips without a substantial validation set or tests. Since the goal of the project was to compare data structures and algorithms, generalizing the parameters was not deemed necessary.

## Things I could not verify from the repo

- `iouThreshold` 0.5, `maxMatchDistance` 100, `maxMissed` 5, `minHits` 3: no record of how they were chosen. Say so, or describe them as hand-picked.
  > They were arbitrary choices and not tested.
- A runtime figure for `main` as built: the only timings are Oct 10 (`auckland-hwy`, ~10.6 ms/frame) and the per-stage bar chart in the handoff's open decision 3 was never made. Decide whether the pipeline section carries any timing, or leaves it to Section 3.
  > Let's leave the timing for section 3.

## Open choices for you

- Stage order of the subsections: follows the data (as above), or the "yours vs. third-party" split from the intro table.
  > This ordering is fine.
- How much BFS/heap/union-find mechanics to put here vs. Section 3 (suggestion: here = what the stage does and why it's there; Section 3 = how it compares with the simple alternative).
  > I think I covered it in enough detail for this section. Let me know if you disagree.
- Whether the tracker gets its own subsection or folds into a short "Tracking" paragraph (it is not one of your three committed structures, so it can be shorter).
  > commented on the tracker already here.
- Figures: reuse Figure 1; add `grouping-before-after.png` under 2.5; optional BFS grid under 2.3.
  > Let's reuse the figure. Add the BFS grid.
