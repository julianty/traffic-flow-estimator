# Estimating Traffic Flow with Classical Computer Vision

Alexander Julian Ty · CISC 187, Data Structures (C++), Honors Contract · December 2026

## Abstract

This is a report of a classic traffic flow estimator done for my honors project. It finds foreground pixels using OpenCV's MOG2 background subtractor, cleaned with morphology, labeled via flood-fill BFS, filtered by non-max suppression, merged via union-find, and tracked across frames to count crossings. I implemented labeling, heap, union-find, and the tracker myself, and compared the labeling and NMS with simpler brute-force solutions as a study for the class.
On hand-counted footage from an I-5 overpass, the pipeline matched 71 of 71 and 65 of 65 crossings on two clips and 98 of 98 on a third with one false count, with no re-tuning on the last two. On a deliberately hard urban clip it found 22 of 26, and the misses were vehicles merged into one blob. BFS labeling was 8 to 104 times faster than label propagation, while the heap-based NMS was no faster than a selection scan at real input sizes.

## 1. Introduction

### 1.1 The problem and the question

Traffic estimation is a core part of city planning. Counting vehicles using a fixed camera allows planners to gather data from more areas of the city. Modern counters often use a trained neural network to accomplish this task. I decided to use a classical approach for my honors project in order to apply and analyze the data structures and algorithms that I learn in my Data Structures in C++ class. The input to the pipeline is a video and coordinates to a crossing line. The output is a count of the objects it detects crossing over that line.

### 1.2 Why this project (the honors contract)

My research and personal interests center on computer vision applications. I took the opportunity to gain experience working on image processing pipelines and settled on traffic estimation as my primary candidate. Thus, I implemented the core data structures myself, and used Claude to help track metadata, write benchmarking tools, and generate knowledge work (reports/images). I used the OpenCV library as well, as it provides core functionality that modern pipelines use as well. These include video I/O, MOG2 background subtraction, and morphology.

### 1.3 The pipeline at a glance

The full data pipeline is shown in Figure 1 below, and described in more detail in the following section.

![Pipeline diagram with a cropped still of each stage](../docs/media/pipeline-diagram-thumbs.png)

_Figure 1. The vehicle-counting pipeline, with each stage shown on one frame of `ucsd-i5-incoming` (frame 1208, cropped). The stages I implemented (BFS labeling, max-heap NMS and union-find grouping) are highlighted. The silver car on the right splits into two components at labeling and is merged back into one by grouping; NMS suppresses nothing on this frame._

### 1.4 The data structures I built, and what each is compared against

| Structure                                    | Used for                          | Compared against                                           |
| -------------------------------------------- | --------------------------------- | ---------------------------------------------------------- |
| BFS flood fill (queue)                       | labeling                          | label propagation; OpenCV `connectedComponentsWithStats`   |
| Max-heap                                     | ordering blobs in NMS             | selection-scan NMS (no ranking structure)                  |
| Union-find (path compression, union by rank) | grouping fragments of one vehicle | brute-force relabeling (correctness check only, not timed) |

The analysis section covers these data structures in more detail.

### 1.5 What was planned but not built

Other data structures were considered for this project. A ring-buffer applied for each track would be able to estimate the velocity of tracked vehicles. A KD-tree could be used to match a frame's labeled objects to existing tracks through nearest neighbor matching. They were not implemented due to time constraints.

### 1.6 Footage and how it was evaluated

The footage used in these analyses is a mix of clips from Pexels, under the no-attribution Pexels license, and my own footage. The main and validation footage were shot myself from an overpass near UC San Diego overlooking I-5. The I-5 footage examples serve as examples of successful traffic estimation, and the Pexels footage shows some limitations of the pipeline.
I counted the crossings by hand and marked the frame that each crossing happened along with the lane that the vehicle crossed from. For evaluation, I counted a successful crossing when the pipeline recorded a crossing within 15 frames of video (about 250ms).

### 1.7 Headline results

| Clip                              | Pipeline | Ground truth | False counts | Misses |
| --------------------------------- | -------- | ------------ | ------------ | ------ |
| `ucsd-i5-incoming` (main)         | 71       | 71           | 0            | 0      |
| `ucsd-i5-incoming-2` (validation) | 65       | 65           | 0            | 0      |
| `ucsd-i5-outgoing` (validation)   | 99       | 98           | 1            | 0      |
| `urban-road` (failure case)       | 23       | 26           | 1            | 4      |

![One frame from each of the four clips, with the count line drawn in red](../docs/media/clips-montage.png)

_Figure 2. One frame from each clip in the table above, with its count line in red (frame numbers are the `Frame:` numbers shown in `main`). The three I-5 clips have clear lanes and well-separated vehicles. In the `urban-road` frame (471), two cars overlap at the count line, the situation that merges vehicles into one blob; the ground truth has a crossing at this frame that the pipeline misses._

After hand-labeling car crossings, I ran the footage through the pipeline in order to see where errors would crop up. I noticed that the source for error in the I-5 footage was cars being split into fragments. I added union-find grouping in order to correct these errors.
The false count on `ucsd-i5-outgoing` is unclear, but seems to be due to some shadows or debris moving around the crossing line. The `urban-road` clip shows a failure of the pipeline when vehicles overlap and are considered a single connected component. Frame samples from each clip are shown in Figure 2.

### 1.8 Roadmap of the report

The report follows this structure. Section 2 describes the pipeline stage by stage. Section 3 compares the data structures I implemented with simpler alternatives. Section 4 describes the hand-counted ground truth and the accuracy of the pipeline, including every error. Section 5 covers the limits of the pipeline, future work and conclusions. Appendix A measures how often non-max suppression changes the result, Appendix B lists every error with its frame, and Appendix C times the heap and the selection scan on synthetic boxes.

## 2. The pipeline

### 2.0 Overview and conventions

The first step of the pipeline is the Mixture of Gaussians (MOG2) background subtraction. It produces an image with three possible pixel values: 0 for background, 255 for foreground, and 127 for shadow. Thresholding at 200 keeps only the foreground, which gives the binary mask that the later stages use.
After this step, there is an image processing step referred to as morphology. There are two passes, the "open" pass, which removes small specks of foreground pixels, and a "close" pass which closes holes in an otherwise connected component. This effectively extends and then smooths the foreground masks in the image.
The labeling pass is where connected components are determined via breadth first search of the foreground pixels. Each connected component is labeled. These labeled components constitute the first estimations for the contours of vehicles.
The next step is an area filter, which drops connected components that are smaller than a chosen pixel area size.
After this, the non-max suppression stage looks for any overlapping bounding boxes, and takes the higher-ordered box and removes the lower-ordered box from the array of connected components.
Once this is done, the union-find step groups nearby connected components if they are within a set number of pixels of each other.
At this point, the array of connected components (car contours) are matched to those on the previous frame based on a nearest neighbor calculation.

### 2.1 Background subtraction (OpenCV MOG2, third-party)

Background subtraction is a classic method to detect movement in a video feed. This method uses past data to determine if any pixels in the current frame are different by subtracting its current pixel value with its historical average. Hence background subtraction. Each pixel color's history, R, G, B, are represented as a gaussian and maintains a mean $\mu$. Which is why it's called specifically a mixture of gaussians (MOG).

The MOG2 algorithm in this pipeline (Zivkovic, 2004) is sourced from the OpenCV library (Bradski, 2000). The parameters are `history`, `varThreshold`, `detectShadows`, and a learning rate.
`history` determines how many frames back should contribute to the gaussian distribution of the current frame. `varThreshold` is the variance threshold wherein a pixel is determined to be a foreground pixel. `detectShadows` is a boolean flag for the algorithm that modifies the output to include shadow pixels as 127 (vs foreground 255).
For my pipeline, I chose to keep the defaults for `history` (500) and `varThreshold` (16), and set the learning rate to 0.003 (it's a variable rate for the default). I set the learning rate by eye, examining a clip with different learning rates.
Since MOG2 relies on a history of pixel data, it introduces a warm-up period wherein foreground pixels cannot be estimated reliably. Counting the car crossings should only happen after a sufficient amount of past data is collected. I estimated that to be around 120 frames. This is reflected in the data.
The mask is thresholded at 200 after MOG2, which discards the shadow pixels (127). Over 400 frames of one clip, 22.1 million pixels were labeled shadow and none survived the threshold.

### 2.2 Morphology (OpenCV, third-party)

The image processing pass, called morphology, is implemented using the OpenCV library. The "open" pass removes small isolated foreground pixels produced by the MOG2 algorithm. These are sometimes produced by small camera movements or non-vehicle objects moving in the scene.
The "close" pass fills gaps between foreground pixels which are sometimes caused by glass reflections, or parts of cars that match the color of the road underneath.
Each of these passes requires a kernel size. I chose a 3x3 kernel for the "open" pass, and a 7x7 kernel for the "close" pass. Various kernel sizes were tested with the "close" pass (0,3,5,7,9), and at 9x9, I noticed cars were being merged in one of my source videos. At 7x7, the number of connected components was at the minimum without merging cars.

![Morphology on a small binary mask in three panels: the raw mask, after a 3x3 open, and after a 7x7 close](../docs/media/morphology-grid.png)

_Figure 3. Morphology on a 24x16 example mask. The open (panel 2) removes the specks, which are smaller than the kernel (orange). The close (panel 3) fills the crack, which is narrower than the kernel (green), so the two halves become one component. A wider close kernel would also bridge the gap between two nearby vehicles, which is why 9x9 merged cars on the real footage._

### 2.3 Connected-components labeling

The connected component labeling step was written by myself. The step makes use of a BFS flood-fill using a queue. The algorithm works as follows. The image is scanned top-bottom left-right. When a foreground pixel is encountered, it enters a queue, and a BFS flood-fill is initiated with that pixel. Each pixel enters the queue once, so the algorithm is $O(P)$.
The connectivity of pixels was tested with a 4-neighbor and an 8-neighbor approach. The two give identical results after the 7x7 close step, so 4-neighbor connectivity was used.
The correctness for the algorithm was checked against the OpenCV algorithm `cv::connectedComponentsWithStats` frame by frame, and had 0 mismatches.
Part of this step is the area filter which drops connected components with fewer than 200 pixels. One consequence is that some small vehicles such as motorcycles in the distance can be dropped during this step.

![BFS labeling on a 10x5 mask in three panels: the scan finds a seed, BFS visits the blob in numbered order, and each blob gets a label, bounding box and centroid](../docs/media/bfs-grid.png)

_Figure 4. BFS connected-components labeling on a 10x5 example mask (4-neighbor connectivity, neighbors visited up, left, right, down, as in `src/ccl.cpp`). The scan reaches the first foreground pixel and starts a flood fill from it (panel 1). The numbers in panel 2 are the order pixels leave the queue; the shade shows distance from the seed. The scan later reaches the second blob and repeats the process (panel 3), recording area, bounding box and centroid for each._

### 2.4 Non-max suppression

Non-max suppression follows the labeling step. The purpose of non-max suppression is to remove overlapping bounding boxes. The step was written by myself. We use the intersection over union (IoU) score to determine the overlap of bounding boxes.

The algorithm proceeds as follows. First, build a max-heap based on the total area of each labeled connected component. Pop the largest one, check its intersection over union (IoU) score for each of the connected components in the `keep` array, if none of its scores exceeds a threshold (0.5), add it to the `keep` array. Building the max-heap is $O(n)$, the pop is $O(\log n)$, and comparing to `keep` is $O(k)$ where $k$ is the number of kept components, and degenerates to $O(n)$ if all the components are kept.

![Heap-based NMS on four example boxes: the boxes ranked by area, the IoU check of box B against the kept box A, and the result](../docs/media/nms-boxes.png)

_Figure 5. Heap-based NMS on four example boxes (IoU threshold 0.5). A, the largest, is kept. B overlaps A with an IoU of 0.57 (35 of 61 cells), above the threshold, so B is dropped. C (IoU 0.03) and D (no overlap) are kept._

### 2.5 Fragment grouping

Fragment grouping is the next step of the pipeline. It exists for the case of a single car being incorrectly fragmented into multiple pieces. The morphology step plays a significant part in preventing this, but some cases still produce this fragmentation. This step finds bounding boxes that are near each other, and combines them into a single label if these conditions are met:
(a) their x-extents overlap by at least **0.5** of the narrower box's width and (b) the vertical gap between the boxes is at most **10 px** (0 if they overlap). All pairs are tested ($O(n^2)$, fine at under 10 components per frame).
Union-find is a data structure that groups elements together by constructing trees, where each tree's root identifies its group. When two components are united, the root with the lower rank becomes a child of the root with the higher rank, and its whole subtree comes with it. This is called union by rank, and it keeps the trees shallow.
When a find operation walks up from a component to its root, it points every component it passed directly at the root. This is path compression, and it makes later find operations faster.
In the grouping step, every pair of components that passes both tests above is united. Afterward, each resulting group is merged into one component: the union of the bounding boxes, the summed area, and the area-weighted centroid.

These were tuned for the highway footage, hence favoring the vertical gap. To generalize, I suggest computing a perpendicular vector from the crossing line. The crossing line is determined by the operator as perpendicular to traffic flow, so a line parallel to traffic flow can be derived from it. The gap criterion can be based on a projection onto the vector parallel to the traffic flow.

![Fragment grouping on four example blobs in three panels: the blobs, the pairwise tests, and the merged result](../docs/media/grouping-boxes.png)

_Figure 6. Fragment grouping on four example blobs. P and Q overlap fully in x and are 4 px apart, so they are united. Q and R are 13 px apart, and P and S do not overlap in x, so neither pair is united. Each group becomes one blob: the union of the boxes, the summed area and the area-weighted centroid._

### 2.6 Tracking and counting

The tracking component was also written by myself. In each frame, the connected components have now gone through several stages of filtering. A track has several properties that are calculated at every frame. These properties are the centroid, # of frames including it, and # of frames excluding it. The centroid is how objects in frames are associated with a track.
This is done by comparing each connected component's centroid with each track's centroid.

All pairs of component centroid and track centroid distances are calculated and sorted. The algorithm then greedily assigns components to tracks based on the smallest distance. In the worst case, the number of pairs is $T \times B$.
The complexity of this algorithm is $O(TB \log TB)$ where $T$ is the number of tracks, and $B$ is the number of connected components ($B$ is for "blobs", a general term for groups of associated pixels). This is because the pair-wise distance array is $T \times B$ units long, and is sorted in a $O(n \log n)$ algorithm. Hence $O(TB \log TB)$.

A track is created when a connected component is not matched to a track's centroid within 100px. The track is deleted when it is not associated with a connected component in 5 consecutive frames.

Crossings are counted using the track data. If a track's centroid crosses over the count-line, then the traffic counter is incremented. In order to avoid noisy tracks, I introduced a 3 frame minimum in order for a track to be eligible for counting.

Since some of these parameters are based on frame counts, and not time, they vary for different frame-rate videos. For instance, a 60FPS video is about 16ms/frame vs a 30FPS video at 33ms/frame. Scaling the criterion based on frame rate, is recommended.

### 2.7 Parameters and where they came from

| Parameter                                   | Value            | Where         | How chosen                                      |
| ------------------------------------------- | ---------------- | ------------- | ----------------------------------------------- |
| Scale                                       | 0.5              | `--scale`     | speed/mask quality; all tuning done at 0.5      |
| MOG2 history / varThreshold / learning rate | 500 / 16 / 0.003 | `main.cpp`    | defaults, fixed rate tuned by eye               |
| Mask threshold                              | 200              | `main.cpp`    | drops the shadow label (127)                    |
| Open / close kernel                         | 3x3 / 7x7        | `main.cpp`    | 7 best of 0, 3, 5, 7, 9 on the Auckland clips   |
| Area filter                                 | 200 px           | `main.cpp`    | raised from an initial 100 to drop small debris |
| NMS IoU threshold                           | 0.5              | `main.cpp`    | default value, not tested                       |
| Grouping `minXOverlap` / `maxGapY`          | 0.5 / 10 px      | `main.cpp`    | sized from real double counts (`blob_dump`)     |
| Match distance / max missed / min hits      | 100 px / 5 / 3   | `tracker.cpp` | chosen by hand, not tested                      |
| Warm-up                                     | 120 frames       | `main.cpp`    | measured with `warmup_check`                    |

This table is a summary of the parameters chosen in the pipeline. They were tuned on a small set of clips without a substantial validation set or tests. Since the goal of the project was to compare data structures and algorithms, generalizing the parameters was not deemed necessary.

## 3. Algorithms and Their Brute-Force Counterparts

The labeling and non-max suppression steps each have a simpler, brute-force alternative: label propagation for BFS labeling, and a repeated linear scan for the max-heap NMS. As part of the honors contract, I implemented both brute-force versions and timed them against my versions on the same inputs, checking that the outputs agree exactly. The table also lists fragment grouping and frame-to-frame matching for completeness, but those were checked for correctness only, not timed. The data and analysis follow.

### 3.1 Summary table

| Stage                         | Version     | Algorithm                                    | Step                                                                                                  | Time complexity                | Measured, mean per call at `--scale 0.5` (`ucsd-i5-incoming` / outgoing / `urban-road`)                                          |
| ----------------------------- | ----------- | -------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Connected-components labeling | Implemented | BFS flood fill                               | Scan + flood fill, with blob stats                                                                    | $O(P)$                           | 4-conn: 0.97 / 0.88 / 5.34 ms/frame; 8-conn: 0.92 / 0.80 / 5.83 ms/frame                                                         |
|                               | Brute force | Label propagation                            | Initialize unique labels                                                                              | $O(P)$                           | 4-conn: 21.4 / 15.5 / 557 ms/frame (21.9x / 17.5x / 104x slower than BFS); 8-conn: 9.6 / 6.7 / 365 ms/frame (10.4x / 8.4x / 63x) |
|                               |             |                                              | Sweeps until no label changes                                                                         | $O(P \times S)$                       |                                                                                                                                  |
|                               |             |                                              | Collect blob stats per label (ordered map)                                                            | $O(P \log L)$                     |                                                                                                                                  |
| Non-max suppression           | Implemented | Max-heap NMS                                 | Bottom-up heap build                                                                                  | $O(n)$                           | 0.16 / 0.29 / 0.08 us/call (`ucsd-i5-incoming` / outgoing / `urban-road`)                                                        |
|                               |             |                                              | Pop every blob                                                                                        | $O(n \log n)$                     |                                                                                                                                  |
|                               |             |                                              | Keep check against kept blobs                                                                         | $O(n \times K)$, worst case $O(n^2)$    |                                                                                                                                  |
|                               | Brute force | Selection-scan NMS                           | Scan the remaining blobs for the best by the same ranking, remove it (swap and pop); repeated $n$ times | $O(n^2)$                         | 0.15 / 0.25 / 0.07 us/call                                                                                                       |
|                               |             |                                              | Keep check against kept blobs                                                                         | $O(n \times K)$, worst case $O(n^2)$    |                                                                                                                                  |
| Fragment grouping             | Implemented | Union-find, path compression + union by rank | Find / union                                                                                          | $O(\alpha(n))$<sup>\*</sup> amortized | Not timed                                                                                                                        |
|                               |             |                                              | Pair tests                                                                                            | $O(n^2)$                         |                                                                                                                                  |
| Frame-to-frame matching       | Implemented | Greedy nearest-first over all pairs          | Build candidate pairs within the gate                                                                 | $O(T \times B)$                       | Not timed                                                                                                                        |
|                               |             |                                              | Sort candidates by distance                                                                           | $O(TB \log TB)$                   |                                                                                                                                  |
|                               |             |                                              | Greedy assignment pass                                                                                | $O(T \times B)$                       |                                                                                                                                  |

$P$ = pixels in the mask, $S$ = number of propagation sweeps ($O(P)$ in the worst case, e.g. a long snake-shaped blob), $L$ = components found by labeling, $n$ = blobs into NMS or grouping, $K$ = blobs kept by NMS (the final size of the kept list), $T$ = live tracks held by the tracker at the start of each frame's matching step (confirmed or not, including tracks that missed recent frames but haven't been dropped yet), $B$ = blobs passed to the tracker (the grouped blobs, after the area filter, NMS and grouping).

<sup>\*</sup> $\alpha(n)$ is the inverse Ackermann function. It grows so slowly that $\alpha(n) \le 4$ for any $n$ that could physically occur, so in practice each operation takes constant time.

### 3.2 How each was checked

**Labeling.** BFS `label` was compared frame by frame against `cv::connectedComponentsWithStats` (`ccl_check`) at both 4- and 8-connectivity. Boxes, areas and centroids matched with 0 mismatches. `ccl_bench` also compares BFS against brute-force propagation: 0/100 mismatches (label image and blobs, same order). For scale, OpenCV's own labeler took 0.50 ms/frame (4-conn) and 0.44 ms/frame (8-conn) on the same masks.

**NMS.** `heap_check` pops `BlobMaxHeap` dry over random inputs (sizes 0-1000, many ties). It compares the result with an independently sorted copy and with `std::priority_queue`: 233,800 pops, 0 failures. `nms_check` covers hand-made cases (empty, identical, disjoint, touching, a chain, the exact threshold boundary) plus 2,000 random trials of the NMS properties. `nms_bench` compares the heap NMS with the brute-force selection-scan NMS on every post-warm-up frame of three clips: 0 output mismatches in 9,740 frames (2,852 + 4,758 + 2,130), before and after the area filter.

**Grouping.** `unionfind_check` runs random `unite` sequences against a simple test reference that keeps one group ID per element and relabels a whole group on each union: 804,000 unions, 0 failures. `group_check` (28,649 checks) uses the real boxes from the observed double counts, boundary cases, chains and random inputs.

**Matching.** No unit check. It is checked end to end by grading the counts against hand-counted ground truth (`scratch/grade.py`).

### 3.3 Analysis

**BFS vs. label propagation.** BFS labeling ran faster than brute-force label propagation. BFS grows from a single pixel and visits each neighbor until the full set of pixels forms a connected component. Label propagation is a raster scan (top-bottom, left-right) over the full image that sweeps a label down and right, so if a label must propagate up or to the left, it needs multiple sweeps across the full image to do so. Comparing the mean time per frame over the full length of three clips, BFS was 17.5-104x faster with 4-connectivity and 8.4-63x faster with 8-connectivity.

| Clip                           | Frames | Mask size | Mean foreground (px) | Connectivity | BFS (ms/frame) | Propagation (ms/frame) | Speedup | OpenCV (ms/frame) |
| ------------------------------ | ------ | --------- | -------------------- | ------------ | -------------- | ---------------------- | ------- | ----------------- |
| `ucsd-i5-incoming`             | 2,852  | 960x540   | 18,806               | 4            | 0.97           | 21.4                   | 21.9x   | 0.50              |
|                                |        |           |                      | 8            | 0.92           | 9.6                    | 10.4x   | 0.43              |
| `ucsd-i5-outgoing`             | 4,758  | 960x540   | 12,925               | 4            | 0.88           | 15.5                   | 17.5x   | 0.47              |
|                                |        |           |                      | 8            | 0.80           | 6.7                    | 8.4x    | 0.41              |
| `urban-road`                   | 2,130  | 1920x1080 | 194,718              | 4            | 5.34           | 557                    | 104x    | 2.14              |
|                                |        |           |                      | 8            | 5.83           | 365                    | 63x     | 1.58              |
| `urban-road` at `--scale 0.25` | 2,130  | 960x540   | 49,456               | 4            | 1.13           | 58.0                   | 51x     | 0.48              |
|                                |        |           |                      | 8            | 1.31           | 37.5                   | 29x     | 0.39              |

Every post-warm-up frame of each clip (frame 121 to the end), `--scale 0.5`, `-O2`, one run per clip (`ccl_bench`). BFS and propagation produced identical label images and blobs on every frame. `urban-road` is a 4K clip, so its masks at 0.5 are 4x the pixels of the others, and its cars are close to the camera (10x the foreground pixels of `ucsd-i5-incoming`). The last row reruns `urban-road` at 0.25 so its masks match the others in size: the speedup halves (104x -> 51x, 63x -> 29x) but stays above the I-5 clips, because its blobs are still much larger in pixels (about 3 blobs per frame sharing 2.6x the foreground of `ucsd-i5-incoming`).

**Max-heap vs. selection-scan NMS.** The brute-force version has no ranking structure: it scans the remaining blobs for the best one, removes it, runs the same keep check, and repeats, so ordering costs $O(n^2)$ instead of the heap's $O(n \log n)$. On every post-warm-up frame of three clips the two returned identical output, and they ran in about the same time (after the area filter, per call: `ucsd-i5-incoming` 0.16 us heap vs. 0.15 us scan, outgoing 0.29 vs. 0.25, `urban-road` 0.08 vs. 0.07). With 1.7-8.8 blobs per frame on average (at most 18), the scan's quadratic cost is a handful of comparisons and the heap's bookkeeping is not repaid, so the scan is even slightly faster. So the asymptotic difference ($O(n^2)$ vs. $O(n \log n)$) is real but not noticeable at this scale (Appendix C tests much larger inputs). Since NMS is built for detectors that output many candidate bounding boxes with overlap, the fit for this pipeline is not great: connected-components labeling produces a single candidate per region by design. On real footage NMS almost never removes anything. It changed the blob list on only 2 of 23,454 post-warm-up frames across all twelve usable clips (per-clip counts in Appendix A). The morphology pass is what keeps it idle: the 7x7 close most likely fuses neighbouring fragments of a vehicle into one component before NMS sees them, and with morphology turned off NMS fires on up to 5% of frames. NMS stays in the pipeline as a cheap safeguard, but the heap is a data-structure exercise here, not an accuracy gain.

| Clip                 | Frames | Area filter | Blobs/frame in (max) | Kept/frame | Heap (us/call) | Scan (us/call) | Scan / heap | Output mismatches |
| -------------------- | ------ | ----------- | -------------------- | ---------- | -------------- | -------------- | ----------- | ----------------- |
| `ucsd-i5-incoming`   | 2,852  | after       | 3.47 (12)            | 3.47       | 0.157          | 0.148          | 0.94x       | 0                 |
|                      |        | before      | 6.10 (57)            | 6.10       | 0.264          | 0.252          | 0.95x       | 0                 |
| `ucsd-i5-outgoing`   | 4,758  | after       | 8.81 (16)            | 8.81       | 0.291          | 0.253          | 0.87x       | 0                 |
|                      |        | before      | 14.26 (69)           | 14.26      | 0.450          | 0.408          | 0.91x       | 0                 |
| `urban-road`         | 2,130  | after       | 1.65 (18)            | 1.65       | 0.077          | 0.072          | 0.94x       | 0                 |
|                      |        | before      | 12.24 (221)          | 12.24      | 0.609          | 0.757          | 1.24x       | 0                 |

Every post-warm-up frame of each clip (frame 121 to the end), `--scale 0.5`, `-O2`, one run per clip (`nms_bench`), IoU threshold 0.5. "After" is the pipeline as built (blobs under 200 pixels dropped before NMS); "before" feeds NMS every labeled component. The heap and the scan returned identical output on every frame. Scan / heap above 1 means the heap is faster. With the area filter on, the scan is slightly faster on every clip. The one case where the heap wins is `urban-road` without the filter, which has frames with over 200 tiny blobs (1.24x). NMS removed almost nothing in either case: the kept count equals the input count to two decimals, except for `urban-road` without the filter, which dropped 0.0005 blobs per frame.

### 3.4 Whole-pipeline timing

The comparisons above time single stages. To see what the whole pipeline costs, I ran `main` headless at `--scale 0.5` on three clips and divided the run time by the frame count. The run includes video decoding, resizing, MOG2, morphology, labeling, NMS, grouping and tracking, and it counts the warm-up frames too. Each setting was run three times, and the table gives the median. The crossing counts matched the graded results on every run (71, 99 and 23).

| Clip               | Frames | Input   | `-O2` build (ms/frame) | `-O2` (frames/s) | `-g` build (ms/frame) | `-g` (frames/s) |
| ------------------ | ------ | ------- | ---------------------- | ---------------- | --------------------- | --------------- |
| `ucsd-i5-incoming` | 2,972  | 1080p60 | 4.98                   | 201              | 6.26                  | 160             |
| `ucsd-i5-outgoing` | 4,878  | 1080p60 | 4.94                   | 203              | 5.93                  | 169             |
| `urban-road`       | 2,250  | 4K60    | 22.6                   | 44               | 33.6                  | 30              |

The `-g` column is the build the Makefile produces by default (debug symbols, no optimization of my own code), and the `-O2` column is the same source compiled with optimization. OpenCV itself is optimized in both. At 60 fps a frame has 16.7 ms, so on the 1080p I-5 clips the pipeline uses about 30% of the budget when optimized and about 38% as built, which is roughly three times faster than real time (2.7 times as built). Figure 7 shows where that time goes. `urban-road` is 4K, so decoding and downscaling the larger frames costs far more, and the pipeline runs at 44 frames per second (30 as built), below real time for 60 fps video. Absolute times will differ on other machines; the timings come from one Windows laptop.

![Stacked horizontal bars of per-frame time by stage for three clips: decode, resize, MOG2, threshold and morphology, BFS labeling, and the area filter, NMS, grouping and tracker](../docs/media/timing-stacked.png)

_Figure 7. Time per frame by stage in the `-O2` build at `--scale 0.5` (mean of three runs). Blue stages are OpenCV's, orange ones are mine; the last segment (area filter, NMS, grouping, tracker) is too thin to see. The dashed line is the 16.7 ms budget at 60 fps._

Each stage was timed with `std::chrono::steady_clock` around its call (`scratch/stage_timing.cpp`, which repeats `main`'s stages and gives the same crossing counts); the totals are within about 4% of the whole-run figures above. MOG2 is the largest stage: 2.75 ms, or 58% of the frame, on the I-5 clips and 52% on `urban-road`. Decoding and BFS labeling (0.73 ms) take about 15% each, and resizing, thresholding and the two morphology passes together take about 12%. NMS, grouping and tracking take about 0.01 ms or less combined, so apart from BFS labeling the data structures I wrote cost almost nothing per frame next to the OpenCV stages around them. On `urban-road`, labeling takes 4.17 ms (19%) because the processing frame is 1920x1080, four times the pixels of the I-5 frames.

## 4. Ground truth and accuracy

### 4.1 Ground truth

The ground truth measurements were tabulated by myself into .csv files which the benchmark scripts later loaded and compared to the results from the pipeline. The videos were played back frame by frame to get accurate frame times when the middle of the vehicle crossed the crossing-line.
As discussed previously, due to the warm-up period for the background subtraction, counts only began after 120 frames of the video had elapsed.

Since only one person labeled the data, there's little guarantee of their accuracy. Running the pipeline on the data revealed some labeling errors that I had made and later corrected: a car at the very end of `ucsd-i5-incoming` that I had missed, and a row on `ucsd-i5-incoming-2` for a car that was not there. I finalized the `ucsd-i5-outgoing` and `urban-road` ground truth before looking at the pipeline's errors on those clips.

### 4.2 Method

The pipeline script allows a flag `--event_out` that writes a CSV with one row per crossing with the column format `clip, frame, track_id, x`. `clip` is the filename alias of the clip, `frame` is the frame count from the start of the video that the crossing occurred, `track_id` is the track id of the tracking function within the pipeline, and `x` is the full-resolution x coordinate that the crossing occurred. The pipeline was tuned on vertically traversing traffic, so a more general tracker should record both `x, y`.

The pipeline was tuned on two Auckland clips from Pexels and then on `ucsd-i5-incoming`. `ucsd-i5-incoming-2` and `ucsd-i5-outgoing` were run without any re-tuning, so they are the fairer test. `urban-road` is a deliberate failure case.

These CSV outputs were graded against the labeled CSV crossings that I wrote by eye.
When grading, I allowed for a +-15 frame window where the pipeline crossing would be considered correct if there was a ground-truth crossing in that window. The grading matches a crossing one-to-one, so if there are two crossings within that 15 frame window, one of them will be considered an error.
There has to be some window, and 15 was chosen to tune against the 60fps videos that made up our testbed. Within 15 frames, a car moving at 60mph would have covered ~22ft, which is about 1.5 car lengths. At 60fps, 15 frames is 250ms. The rule of thumb for drivers on the highway is a 2 second following distance, so I believe a 15 frame window is a decent choice.
Where the pipeline and the ground-truth agreed within this window, the crossing was graded as "matched".
"False count"s occur when there is a pipeline crossing without a corresponding ground-truth crossing.
"Miss"es occur when there is a ground-truth crossing and the pipeline does not record one.
Precision is calculated as follows:

$$
    \text{Precision} = \frac{\text{matched}}{N_{pipeline}}
$$

Recall is calculated as:

$$
    \text{Recall} = \frac{\text{matched}}{N_{truth}}
$$

Where $N$ denotes the number of total crossings recorded.

The pipeline crossings differ from the ground-truth crossings in the frame times consistently. The median offset is +-2 frames. I attribute this to the backside and frontside of cars having cutoffs against the light. The error is small, and far within the allowed +-15 frame window.
Further investigation could find the bounds on this frame window.

### 4.3 Results

| Clip                 | Role         | Ground truth | Pipeline | Matched | False counts | Misses | Precision | Recall | Median offset (frames) |
| -------------------- | ------------ | ------------ | -------- | ------- | ------------ | ------ | --------- | ------ | ---------------------- |
| `ucsd-i5-incoming`   | main         | 71           | 71       | 71      | 0            | 0      | 1.000     | 1.000  | -2                     |
| `ucsd-i5-incoming-2` | validation   | 65           | 65       | 65      | 0            | 0      | 1.000     | 1.000  | -2                     |
| `ucsd-i5-outgoing`   | validation   | 98           | 99       | 98      | 1            | 0      | 0.990     | 1.000  | +2                     |
| `urban-road`         | failure case | 26           | 23       | 22      | 1            | 4      | 0.957     | 0.846  | 0                      |

![Timeline of ground-truth crossings (top row) and pipeline crossings (bottom row) over the clip, joined by lines; all 71 are matched](../docs/media/grade-incoming-timeline.png)

_Figure 8. `ucsd-i5-incoming`: ground-truth crossings (top) and pipeline crossings (bottom) over the whole clip, with each matched pair joined by a line. All 71 crossings are matched; there are no misses or false counts. The grey band is the 120-frame warm-up, where counting is off._

### 4.4 Effect of grouping (before / after)

"Before" = `main` with the `groupFragments` call bypassed (reproduces the first grades exactly).

| Clip                 | Pipeline before / after | False counts before / after | Misses before / after |
| -------------------- | ----------------------- | --------------------------- | --------------------- |
| `ucsd-i5-incoming`   | 73 / 71                 | 2 / 0                       | 0 / 0                 |
| `ucsd-i5-incoming-2` | 66 / 65                 | 1 / 0                       | 0 / 0                 |
| `ucsd-i5-outgoing`   | 100 / 99                | 2 / 1                       | 0 / 0                 |
| `urban-road`         | 37 / 23                 | 13 / 1                      | 2 / 4                 |

This table illustrates the effect of adding the grouping step to the pipeline. The main clips were `ucsd-i5-*`. Without grouping, these clips produced false counts due to cars being fragmented. Adding grouping removed these errors from the clips.
When testing an unrelated clip `urban-road` which seems to be a non-highway road, grouping introduced more misses (2 -> 4), but also reduced false counts (13 -> 1).

### 4.5 Error analysis

Every error falls into one of four kinds. The table counts them and names the frame shown in this section; the others are listed in Appendix B. Frames were rendered with `make_demo` (left half: video with boxes, track IDs and the red count line; right half: the cleaned mask). The "before grouping" frames use the same pipeline with the `groupFragments` call bypassed.

| Kind of error                                  | Errors                          | Where                                                                 | Shown here              | Others in Appendix B            |
| ---------------------------------------------- | ------------------------------- | --------------------------------------------------------------------- | ----------------------- | ------------------------------- |
| One vehicle split into two blobs (false count) | 3, all before grouping; 0 after | `ucsd-i5-incoming` 1206/1212 and 1667/1679, `ucsd-i5-incoming-2` 1014 | `ucsd-i5-incoming` 1209 | 1679 (truck), 1006 (roof rack)  |
| Two vehicles merged in the mask (miss)         | 3                               | `urban-road` 178, 377, 922                                            | `urban-road` 178        | 377, 922                        |
| Two vehicles merged by grouping (miss)         | 1                               | `urban-road` 471                                                      | `urban-road` 471        | the same frame without grouping |
| A track with no vehicle (false count)          | 2                               | `ucsd-i5-outgoing` 326, `urban-road` 2223                             | `ucsd-i5-outgoing` 326  | 2223                            |

**Split vehicle.** Figure 9 shows the silver car on the right as two stacked boxes, each with its own track, and each track crosses the line and is counted. This is the kind that grouping was built to fix; every real error on the I-5 clips before grouping was of this kind.

![ucsd-i5-incoming frame 1209 before grouping: the silver car on the right is two stacked boxes, tracks 82 and 26](../docs/media/errors/incoming-1209-split-car-nogroup.png)

_Figure 9. `ucsd-i5-incoming`, frame 1209, grouping off. The car at the right edge of the frame is split into two components, so two tracks (82 and 26) cross the count line and the car is counted twice._

**Merged in the mask.** Figure 10 shows the white SUV and the grey car behind it as one connected region in the mask, so they get one box and one track. The pipeline records one crossing for two vehicles. Frames 377 and 922 look the same way. These look identical with grouping on or off, so the merge happens before grouping and any fix is at the mask stage: splitting blobs, or a smaller close kernel. I did not try a smaller kernel on this clip. It would split more vehicles, and it is a trade-off rather than a fix (Section 5.1).

![urban-road frame 178: a white SUV and a grey car behind it form one connected region in the mask and one box](../docs/media/errors/urban-178-merged.png)

_Figure 10. `urban-road`, frame 178 (same with grouping off). Two cars overlap in the image and the mask joins them into one blob. One crossing is counted for two vehicles, which is a miss._

**Merged by grouping.** Figure 11 is the one miss that grouping caused. With grouping off, the two cars are separate boxes; with it on, the rule united them: their boxes overlap in x by about 0.53 of the narrower box's width (the threshold is 0.5) and are a few pixels apart in y (the limit is 10). This is the cost of the grouping rule, which was sized for vertical traffic.

![urban-road frame 471 with grouping: two cars in adjacent lanes share one box covering the whole frame](../docs/media/errors/urban-471-grouped.png)

_Figure 11. `urban-road`, frame 471, grouping on. Two cars in adjacent lanes are united into one box. The crossing at this frame is missed._

**A track with no vehicle.** Figure 12 shows a cloud of small specks in the mask on empty pavement just above the count line, ahead of the car that crosses a few frames later. Some become tracks (track 37 is the small box on the line) and cross it. I did not identify what produced the specks. The other example, `urban-road` 2223, is a frame with no car on the road at all; the mask shows only thin lines along the curb and rail edges, which suggests a small camera shift, though I did not confirm that.

![ucsd-i5-outgoing frame 326: a cloud of specks on empty pavement above the count line, with a small box on the line](../docs/media/errors/outgoing-326-specks.png)

_Figure 12. `ucsd-i5-outgoing`, frame 326. A car (bottom) is correctly one blob; a cloud of mask specks on the empty pavement above the line produces a track that crosses it, a false count._

### 4.6 Threats to validity / honest caveats

At this point, I want to note some caveats for interpreting this data. Since there was only one person doing the data labeling, it's not possible to have a consensus measurement.
There were only a small set of clips tested, and three of them were filmed on the same day at the same location. The time of day, visibility, shadows, and traffic flow do not have variety.
Tuning a deliverable product would need to cover many disparate environmental conditions, camera angles, and traffic conditions to name a few.
The pipeline itself was tuned at 0.5 scale on 25 fps and 60 fps 1080p video. The many parameters that affect model results work well on this set of videos, but cannot be assumed to generalize to others.

## 5. Limits, future work and conclusion

### 5.1 Limits of the pipeline

**Merged vehicles.** Connected-components labeling cannot separate two vehicles whose masks touch. Three of the four `urban-road` misses (frames 178, 377 and 922) are of this kind, and they look the same with grouping on or off, so the merge happens before grouping. The close kernel is a trade-off, not a fix. 7x7 was the best of the sizes I tried (none, 3, 5, 7 and 9) on the Auckland clips, where 9x9 started merging neighbouring vehicles, but it was not tuned on `urban-road`, which is where these merges appear. A smaller close would probably separate some of them and split more vehicles; a larger close or a looser grouping rule removes split vehicles and creates merged ones.

**The grouping rule assumes vertical traffic.** `groupFragments` joins two blobs when their boxes overlap in x by at least half of the narrower box and are at most 10 pixels apart in y.
Future work might calculate a flow of traffic vector from the crossing line and project onto it instead.

**The tracker is deliberately simple.** The count line is treated as infinite, so a line has to be chosen where no off-road blobs cross that y.
A vehicle that crosses before its track has three hits is not counted.
A missed track keeps its stale position because there is no velocity prediction; a ring buffer of recent centroids could supply a velocity estimate to predict where the vehicle will reappear. None of these produced an error I could find on the I-5 clips, but they are limits on where the pipeline can be pointed.

**Frame-based constants.** `maxMissed` (5), `warmupFrames` (120) and the +-15 frame grading window are counted in frames. They were set on 25 fps footage and then used on 60 fps footage, so they cover less than half the real time they did originally. The fix would be to specify a millisecond delay instead, say 250ms, and calculate the frame window from there.

**NMS rarely acts.** NMS changed the blob list on 2 of 23,454 post-warm-up frames (Section 3.3 and Appendix A). Connected components are fragments of vehicles, not duplicate detections, and a small box nested in a large one has a low IoU, so plain IoU does not suppress it. The heap is correct and tested, but it is a data-structure exercise on this problem, not a performance win.

### 5.2 Future work

In order of how directly the evidence points at them:

1. **Split merged blobs.** The only errors left on `urban-road` that the design cannot fix are merges. Two options were scoped and not built: marker-controlled watershed on the distance transform, and track-seeded splitting (a multi-source BFS from the predicted track positions, which would reuse the BFS already written). Either would be measured against the same ground truth.
2. **Make the grouping rule direction-aware.** Use the vehicle's direction of travel (from the track, or from the count line's normal) in place of "overlap in x, gap in y", and express `maxGapY` as a fraction of the vehicle or frame size instead of pixels at one scale. This would address both the 471 miss and the scale calibration.
3. **Ring buffer, velocity and per-lane counts.** A fixed-size per-track history of centroids gives a velocity in pixels per frame, which feeds position prediction for missed tracks and, with a pixel-to-world calibration, speed. The ground truth already records a lane per crossing, so lane geometry would allow per-lane counts. A KD-tree for matching would only matter with many more objects than the under 10 per frame seen here. None of these was built, because the error analysis found no tracking errors for them to fix on the I-5 clips.
4. **A wider and better-controlled evaluation.** A second human counter on the same clips, footage from other sites and times of day, and a run at scale 1.0 to see which constants move.

### 5.3 Conclusion

A classical pipeline of MOG2, morphology, hand-written BFS labeling, heap-based NMS, union-find fragment grouping and a greedy tracker counted the vehicles crossing a line exactly on the main clip (71 of 71) and on one validation clip (65 of 65), and within one false count on the other (99 against 98), with no re-tuning on the validation clips. On the failure-case clip it reached 23 against 26; the misses were merged vehicles, which is the limit of connected components. Of the data structures, BFS labeling was the clear win over label propagation (about 17 to 104 times faster at 4-connectivity), union-find grouping removed every false count on the two DSLR clips at the cost of one extra miss on `urban-road`, and the max-heap was correct but NMS almost never changes the result here. The stretch structures, the ring buffer and the KD-tree, were not built.

The main lesson is that on this footage the accuracy was decided at the mask stage, not by the data structures downstream: every real error was a vehicle fragmented or merged before tracking began.

## References

- Bradski, G. (2000). The OpenCV Library. _Dr. Dobb's Journal of Software Tools_, November 2000. This project used OpenCV version 5.0.0.
- Zivkovic, Z. (2004). Improved adaptive Gaussian mixture model for background subtraction. _Proceedings of the 17th International Conference on Pattern Recognition (ICPR)_, vol. 2, pp. 28-31.
- Pexels. Free stock videos, used under the Pexels License. https://www.pexels.com/license/

## Appendix A: How often NMS changes the result

**Method.** NMS removes a blob only when its box overlaps a larger kept box with IoU above 0.5. For every usable clip, I counted the frames after warm-up (frame > 120) where NMS removed at least one blob. Each clip was run twice: once with the normal pipeline, and once with the morphology pass (open 3x3, close 7x7) turned off. The area filter (area >= 200) stayed on in both runs, so small specks were removed before NMS either way. Both runs used `--scale 0.5` and `scratch/stage_stills.cpp` in `scan` mode, which runs the same stages as `main`. I left out `skyline-hwy`, because the camera moves.

### A.1 Frames where NMS removed a blob

| Clip                     | Frames scanned | NMS frames, normal pipeline | NMS frames, no morphology | Blobs/frame into NMS (normal -> no morphology) |
| ------------------------ | -------------- | --------------------------- | ------------------------- | ---------------------------------------------- |
| `auckland-fwy`           | 2,135          | 0                           | 111 (5.2%)                | 10.0 -> 19.3                                   |
| `auckland-hwy`           | 1,380          | 1                           | 56 (4.1%)                 | 10.5 -> 24.0                                   |
| `motorway-vertical`      | 420            | 0                           | 14 (3.3%)                 | 7.7 -> 9.2                                     |
| `urban-road`             | 2,130          | 1                           | 31 (1.5%)                 | 1.7 -> 2.8                                     |
| `ucsd-i5-incoming-phone` | 3,306          | 0                           | 11 (0.3%)                 | 6.7 -> 7.0                                     |
| `ucsd-i5-outgoing`       | 4,758          | 0                           | 3                         | 8.8 -> 9.2                                     |
| `birdseye-4way`          | 626            | 0                           | 2                         | 1.8 -> 4.9                                     |
| `ucsd-i5-incoming`       | 2,852          | 0                           | 1                         | 3.5 -> 4.0                                     |
| `ucsd-i5-incoming-2`     | 2,852          | 0                           | 1                         | 3.1 -> 3.2                                     |
| `16th-st-2`              | 1,065          | 0                           | 1                         | 2.8 -> 3.3                                     |
| `16th-st`                | 955            | 0                           | 0                         | 3.5 -> 3.8                                     |
| `i5-incoming`            | 975            | 0                           | 0                         | 2.7 -> 3.4                                     |
| **Total**                | **23,454**     | **2**                       | **231**                   |                                                |

### A.2 Interpretation

With the normal pipeline NMS acted on 2 of 23,454 frames, and with morphology off on 231 (1%). Turning morphology off also raises the number of blobs entering NMS on every clip. The likely mechanism is that the 7x7 close fuses neighbouring fragments of one vehicle into a single component. Without it, a vehicle can break into fragments whose boxes overlap heavily. I inferred this from the counts and did not confirm it by inspecting frames.

Removing small islands is not the cause. The area filter drops them in both runs. A small box inside a large one also has an IoU of roughly (small area / large area), far below 0.5, so NMS would not remove it anyway.

## Appendix B: Every error, with its frame

Section 4.5 shows one example of each kind of error. This appendix lists all of them. Frames were rendered with `make_demo` (scale 0.5, a 13-frame window around each error, left half the video with boxes, track IDs and the red count line, right half the cleaned mask). "Before grouping" frames use `group=0`. For the grade, a false count is a pipeline crossing with no ground-truth crossing within +-15 frames and a miss is the reverse (Section 4.2).

| Clip                 | Frame                                    | Type         | What the frame shows                                                                                                                                                                                            | Cause |
| -------------------- | ---------------------------------------- | ------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `ucsd-i5-incoming`   | 1206/1212 (shown in 4.5: 1209) | false counts | The silver car on the right is two stacked boxes (tracks 82 and 26); each track crosses the line                                                                                                                | One car split into two blobs |
| `ucsd-i5-incoming`   | 1667/1679 | false counts | The maintenance truck's ladder rack is its own small box (track 109), separate from the cab (track 106); both cross the line                                                                                    | One truck split into two blobs (rack and cab) |
| `ucsd-i5-incoming-2` | 1014                                      | false count  | A thin box (track 63) sits on the SUV's roof rack above the main box                                                                                                                                            | SUV roof rack became a second blob |
| `ucsd-i5-outgoing`   | 326                                      | false count  | The car at the bottom is a clean blob; just above the line is a cloud of small mask specks on empty pavement. Track 37 is a small box on the line; track 39's large box is the speck cloud grouped with the car | Specks on empty pavement become tracks that cross; **cause of the specks not identified** |
| `urban-road`         | 178                                      | miss         | The white SUV and the grey car behind it are one connected region in the mask, one box; the same with grouping off                                                                                              | Two cars merged in the mask |
| `urban-road`         | 377                                      | miss         | The red SUV and the dark car behind it are joined by a thin neck in the mask, one box; the same with grouping off                                                                                               | Two cars merged in the mask |
| `urban-road`         | 471                                      | miss         | Two cars in adjacent lanes, one box covering the whole frame; with grouping off they are two separate boxes                                                                                                     | **Caused by grouping**: the boxes overlap in x by about 0.53 of the narrower box (rule: 0.5) and are a few pixels apart in y (limit 10) |
| `urban-road`         | 922                                      | miss         | The black car and the white car entering at the bottom right touch in the mask by a thin bridge, one box; the same with grouping off                                                                            | Two cars merged in the mask |
| `urban-road`         | 2223                                     | false count  | No car on the road. The mask shows only thin lines along the curb and the tram rail edges; track 103 is a small box on the curb at the line                                                                     | Edges lighting up everywhere is the signature of a small camera shift; **not confirmed** |

Reading the frames:

- Frames 178, 377 and 922 show the same single box with grouping on and off, so the merge is in the mask. Frame 471 is the only miss that grouping caused.
- Causes marked "not identified" or "not confirmed" were not run down.

## Appendix C: Heap vs. selection-scan NMS on synthetic boxes

Real frames have fewer than 20 blobs, too few to show the difference between the heap's $O(n \log n)$ ordering and the scan's $O(n^2)$ ordering. This appendix times both on generated boxes of growing size. `nms_bench` makes $n$ boxes with a random top-left corner, a width and height between 10 and 60 pixels, and the areas $1..n$ in random order (so there are no ties), using a fixed random seed. The two shapes differ in how crowded the boxes are:

- **Sparse:** the canvas grows with $n$ (side $80\sqrt{n}$ pixels), so the density stays constant and most boxes survive. The keep check, $O(n \times K)$ and the same in both versions, dominates.
- **Dense:** a fixed 300 x 300 canvas, so boxes pile up and most are suppressed. Ordering dominates.

Each time is the mean of repeated calls ($20000/n$ of them, at least one), with the IoU threshold at 0.5. The heap and the scan returned identical output at every size.

| Shape  | n      | Kept  | Heap (us) | Scan (us) | Scan / heap |
| ------ | ------ | ----- | --------- | --------- | ----------- |
| sparse | 10     | 10    | 0.34      | 0.27      | 0.79x       |
|        | 100    | 100   | 6.8       | 9.4       | 1.38x       |
|        | 1,000  | 996   | 1,179     | 1,357     | 1.15x       |
|        | 10,000 | 9,938 | 112,491   | 144,462   | 1.28x       |
| dense  | 10     | 10    | 0.35      | 0.26      | 0.76x       |
|        | 100    | 94    | 6.6       | 10.1      | 1.52x       |
|        | 1,000  | 732   | 1,273     | 1,782     | 1.40x       |
|        | 10,000 | 3,310 | 40,575    | 104,269   | 2.57x       |

These are from the `ucsd-i5-incoming` run of `nms_bench`. The other two clips' runs agree within noise (at 10,000 dense boxes the heap took 39.8 and 39.9 ms and the scan 106 and 101 ms). The scan is faster at 10 boxes. The heap is faster from about 100 boxes up, and the gap is widest when most boxes are suppressed (2.57x at 10,000 dense boxes). When most boxes survive, the shared keep check dominates and the gap narrows to about 1.3x. A real frame, at under 20 blobs, sits in the range where the scan is as fast or faster.
