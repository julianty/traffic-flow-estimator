# Scratch: Introduction (points to hit)

Outline only; the body text is Julian's to write. Facts are from `CLAUDE.md`, `meta.json`, the Nov 24 grades and the Nov 29 NMS bench. Items in [brackets] are for you to decide or confirm.

## 1. Introduction

### 1.1 The problem and the question

- Counting vehicles from a fixed camera is a common building block for traffic studies; most current systems use a trained object detector.
- Your question: how far does a classical, non-learning pipeline get on the same task?
- Goal: estimate traffic flow from a single fixed-camera video using background subtraction and hand-built image processing, no off-the-shelf detector.
- Deliverable: the number of vehicles crossing a line drawn across the road, compared with a hand-counted ground truth on the same footage.
  Traffic estimation is a core part of city planning. Counting vehicles using a fixed camera allows planners to gather data from more areas of the city. Modern counters often use a trained neural network to accomplish this task. I decided to use a classical approach for my honors project in order to apply and analyze the data structures and algorithms that I learn in my Data Structures in C++ class. The input to the pipeline is a video and coordinates to a crossing line. The output is a count of the objects it detects crossing over that line.

### 1.2 Why this project (the honors contract)

- Honors contract for CISC 187, Data Structures (C++). [Confirm wording against the contract; name the advisor if you want.]
- The extra requirement: implement the core data structures yourself and understand them well enough to compare them with simpler alternatives.
- Third-party by design: video decode/I/O, MOG2 background subtraction, blur and morphology. Everything else is yours.
  My research and personal interests center on computer vision applications. I took the opportunity to gain experience working on image processing pipelines and settled on traffic estimation as my primary candidate. Thus, I implemented the core data structures myself, and used Claude to help track metadata, write benchmarking tools, and generate knowledge work (reports/images). I used the OpenCV library as well, as it provides core functionality that modern pipelines use as well. These include video I/O, MOG2 background subtraction, and morphology.

### 1.3 The pipeline in one paragraph (detail goes in Section 2)

Name the six stages in order, and say which are yours:

1. MOG2 background subtraction (third-party), threshold drops the shadow label
2. Morphology: open 3x3, close 7x7 (third-party)
3. Connected-components labeling: **your BFS**; area filter drops small blobs
4. Non-max suppression: **your max-heap**
5. Fragment grouping: **your union-find**
6. Tracking and counting: greedy nearest-first tracker, one count per track when its centroid changes side of the count line

- All of it runs at half scale (`--scale 0.5`).
  The full data pipeline is shown in Figure 1 below, and described in more detail in the following section.

![Pipeline diagram with a cropped still of each stage](../docs/media/pipeline-diagram-thumbs.png)

_Figure 1. The vehicle-counting pipeline, with each stage shown on one frame of `ucsd-i5-incoming` (frame 1208, cropped). The stages I implemented (BFS labeling, max-heap NMS and union-find grouping) are highlighted. The silver car on the right splits into two components at labeling and is merged back into one by grouping; NMS suppresses nothing on this frame._

### 1.4 The data structures you built, and what each is compared against

| Structure                                    | Used for                          | Compared against                                           |
| -------------------------------------------- | --------------------------------- | ---------------------------------------------------------- |
| BFS flood fill (queue)                       | labeling                          | label propagation; OpenCV `connectedComponentsWithStats`   |
| Max-heap                                     | ordering blobs in NMS             | selection-scan NMS (no ranking structure)                  |
| Union-find (path compression, union by rank) | grouping fragments of one vehicle | brute-force relabeling (correctness check only, not timed) |

- Point to make: the comparisons are in Section 3, and the honest finding is that the benefit differs by stage (labeling is the real win, 8.4x-104x; the heap is a data-structure exercise at these input sizes).
  The analysis section covers these data structures in more detail.

### 1.5 What was planned but not built

- Ring buffer (per-vehicle velocity) and KD-tree (nearest-neighbor matching) were stretch goals; speed estimation and per-lane counts depended on them.
- [Your reason. Candidates: the error analysis found no tracking errors for them to fix (every real error was a fragmented or merged blob); with fewer than 10 blobs and tracks per frame, all-pairs matching is already cheap; the time went to grouping and the benchmarks instead.]
- Say it plainly once, so a reader doesn't look for them.
  Other data structures were considered for this project. A ring-buffer applied for each track would be able to estimate the velocity of tracked vehicles. A KD-tree could be used to match a frame's labeled objects to existing tracks through nearest neighbor matching. They were not implemented due to time constraints.

### 1.6 Footage and how it was evaluated

- Footage: mostly your own, from an I-5 overpass near UCSD. Main clip `ucsd-i5-incoming` (DSLR, 4 lanes toward the camera, the one you tuned on); validation clips shot the same day and **not re-tuned** (`ucsd-i5-incoming-2`, `ucsd-i5-outgoing`); `urban-road` (Pexels, 4K, horizontal traffic, overlapping cars) as a deliberate failure case.
- Ground truth: you counted the crossings by hand, stepping through the video; one row per vehicle (frame, lane, size class). Counting rules in `CLAUDE.md` (middle of the vehicle crosses the line; only after frame 120).
- Matching: pipeline events matched one-to-one to your marks within +-15 frames; report false counts and misses, not just totals.
  The footage used in these analyses are from pexels under a no-attribution Pexels license. The main and secondary footage were shot myself from an overpass near UC San Diego overlooking I-5. The I-5 footage examples serve as examples of successful traffic estimation, and the pexels footage shows some limitations of the pipeline.
  I counted the crossings by hand and marked the frame that each crossing happened along with the lane that the vehicle crossed from. For evaluation, I counted a successful crossing when the pipeline recorded a crossing within 15 frames of video (about 250ms).

### 1.7 Headline results (after grouping; full breakdown in Section 4)

| Clip                              | Pipeline | Ground truth | False counts | Misses |
| --------------------------------- | -------- | ------------ | ------------ | ------ |
| `ucsd-i5-incoming` (main)         | 71       | 71           | 0            | 0      |
| `ucsd-i5-incoming-2` (validation) | 65       | 65           | 0            | 0      |
| `ucsd-i5-outgoing` (validation)   | 99       | 98           | 1            | 0      |
| `urban-road` (failure case)       | 23       | 26           | 1            | 4      |

![One frame from each of the four clips, with the count line drawn in red](../docs/media/clips-montage.png)

_Figure 2. One frame from each clip in the table above, with its count line in red (frame numbers are the `Frame:` numbers shown in `main`). The three I-5 clips have clear lanes and well-separated vehicles. In the `urban-road` frame (471), two cars overlap at the count line, the situation that merges vehicles into one blob; the ground truth has a crossing at this frame that the pipeline misses._

- Point to make: on the I-5 footage every real error was one vehicle split into two blobs. That is why you added grouping after the first grade. Without it: 73 / 66 / 100 / 37.
- Point to make: the `urban-road` misses are cars merged into one blob, a limit of connected components, and its horizontal flow is outside what the grouping rule assumes.
- Point to make: equal totals can hide a miss plus a false count, which is why the table reports both.
- [Decide whether `ucsd-i5-incoming-2` goes in the intro table or only in Section 4. `ucsd-i5-incoming-phone` has no ground truth and is not in the report.]
  After hand-labeling car crossings, I ran the footage through the pipeline in order to see where errors would crop up. I noticed that the source for error in the I-5 footage was cars being split into fragments. I added union-find grouping in order to correct these errors.
  The false count on `ucsd-i5-outgoing` is unclear, but seems to be due to some shadows or debris moving around the crossing line. The `urban-road` clip shows a failure of the pipeline when vehicles overlap and are considered a single connected component. Frame samples from each clip are shown in Figure 2.

### 1.8 Roadmap of the report

- One sentence per section: 2 pipeline detail, 3 data-structure comparisons, 4 ground truth and accuracy, 5 limits and future work. [Adjust to the final numbering.]
  The report follows this structure: a description of the pipeline, analysis, and conclusions.

## Open choices for you

- How much of 1.5's reasoning to give in the intro vs. Section 5.
- Whether to mention runtime (headless ~10 ms/frame at half scale on `auckland-hwy`, Oct 10; no current-clip timing, so skip it unless you re-measure).
- Whether to state a one-sentence conclusion up front (for example: "a classical pipeline reached exact counts on the main clip and failed in a predictable way on merged vehicles").
