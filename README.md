# Traffic Flow Estimator

Estimating traffic flow from single fixed-camera video using classical (non-deep-learning) computer vision — background subtraction, connected-components blob detection, and centroid tracking, with the core data structures implemented from scratch.

Built as an Honors Contract project for CISC187 (Data Structures, C++).

![Pipeline running on I-5 footage: video frame with vehicle boxes, track IDs and the count line on the left, cleaned foreground mask on the right](docs/media/pipeline-demo.gif)

*The pipeline on my own footage of I-5 near UCSD (6 s, frames 1150–1510). Left: video frame with each vehicle's box, track ID and centroid, and the count line in red. Right: the cleaned foreground mask the blobs come from, with the running crossing count.*

## Why classical CV, not a detector?

The point of the project is the data structures, not the detections. Rather than dropping in an off-the-shelf object detector, vehicles are found and tracked with hand-implemented algorithms built on top of OpenCV's lower-level primitives (background subtraction, video I/O, basic image ops).

## Pipeline

Each frame goes through these stages (`src/main.cpp`). The parts marked **from scratch** are my own implementations, each with a standalone check program in `scratch/`:

1. **Background subtraction:** OpenCV `BackgroundSubtractorMOG2` with a fixed, slow learning rate, which cut vehicle fragmentation compared with the automatic rate. Shadow pixels are thresholded out, then a morphological open (3×3) and close (7×7) clean up the mask.
2. **Connected-components labeling (from scratch, BFS):** `src/ccl.*` labels the binary mask with 4- or 8-connectivity and returns each blob's bounding box, area and centroid. Checked against `cv::connectedComponentsWithStats` frame by frame: 0 mismatches at both connectivities.
3. **Area filter:** drops blobs below a minimum size (noise, specks).
4. **Non-max suppression (from scratch, binary heap):** `src/heap.*` is a max-heap of blobs ranked by area, built in O(n) with bottom-up sift-down; `src/nms.*` pops it largest first and drops any blob whose IoU with a kept blob is over 0.5. Tested against a sorted reference and `std::priority_queue` (233,800 pops) and against randomized property checks.
5. **Fragment grouping (from scratch, union-find):** `src/unionfind.*` (path compression + union by rank) and `src/group.*` merge blobs that are fragments of one vehicle: two blobs are united when their horizontal extents overlap by at least 50% of the narrower box and the vertical gap between them is at most 10 px, so fragments in the same lane join and cars in adjacent lanes stay apart. Each group becomes one box with an area-weighted centroid. Tested against a brute-force reference (804,000 unions) and on the real boxes from the observed double counts.
6. **Tracking and counting:** `src/tracker.*` matches blobs to tracks greedily, nearest first, within a distance gate. A track is confirmed after 3 hits and dropped after 5 misses, and it is counted once when its centroid changes sides of the clip's count line (defined per clip in `source-videos/meta.json`). Frames during MOG2's warm-up are not counted.

The output is a total count, an optional CSV of crossing events (`clip,frame,track_id,x`), and in interactive mode a side-by-side view of the frame and mask with boxes, track IDs, the count line and running counters.

Headless at `--scale 0.5`, the whole pipeline (decode through tracking) takes about 5 ms per frame on the 1080p60 I-5 clips with an `-O2` build and about 6 ms with the Makefile's default `-g` build, so three times faster than real time for 60 fps video (Dec 1, Windows laptop, median of 3 runs). The 4K `urban-road` clip takes 22.6 ms per frame (`-O2`), below real time at 60 fps. Per stage (`scratch/stage_timing.cpp`, `-O2`, mean of 3 runs), a 1080p60 I-5 frame spends about 2.75 ms in MOG2 (58%), 0.7 ms decoding, 0.73 ms in my BFS labeling (15%), about 0.6 ms resizing and in thresholding and morphology, and about 0.01 ms or less in NMS, grouping and the tracker combined (Figure 7 in the report).

## Status

*Last updated Dec 2, 2026. Target finish: Dec 2, 2026.*

- **Done:** the full pipeline above, end to end, on Windows and macOS. Hand-counted ground truth for four clips (two DSLR takes, the opposite direction with 5 lanes, and a sparse 4K urban road used as a failure case), a grading script, an error analysis that led to the fragment-grouping stage, brute-force baselines and benchmarks for labeling and NMS, and the written report (`reports/report.md`).
- **Not built:** the stretch goals below (ring buffer, KD-tree, velocity and speed, per-lane counts). The error analysis found no tracking errors for them to fix on the I-5 clips, and the time went to grouping and the benchmarks instead. `ucsd-i5-incoming-phone` (the wider phone framing) is the one clip without a hand count.

### Stretch goals (not built)
- Ring buffer of recent centroids per track: velocity estimates (pixels/frame) and position prediction for missed frames
- Speed in world units (needs pixel↔world calibration) and per-lane counts
- KD-tree for nearest-neighbor matching (unnecessary at under 10 blobs per frame)

## Tech stack

- C++17, g++ (MinGW-w64 on Windows, Apple clang on macOS)
- OpenCV 5.0.0 (video I/O, background subtraction, basic preprocessing)
- GNU Make + pkg-config

## Setup

The build works on Windows (MSYS2) and macOS (Homebrew). The `Makefile` gets OpenCV's include and library paths from `pkg-config opencv5`, so the same file works on both.

### Windows (MSYS2 UCRT64)

1. Install [MSYS2](https://www.msys2.org/) and open the **UCRT64** terminal.
2. Install the toolchain, OpenCV, and Qt6:
   ```sh
   pacman -S make mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-pkgconf \
             mingw-w64-ucrt-x86_64-opencv mingw-w64-ucrt-x86_64-qt6-5compat
   ```
   pacman lists Qt6 as optional, but MSYS2's HighGUI (`imshow`) is built on Qt6. Without it, executables exit silently with code 127 (missing DLLs).
3. To run executables outside the UCRT64 terminal, add `C:\msys64\ucrt64\bin` to the Windows `PATH`. From Git Bash, add `/c/msys64/ucrt64/bin` instead.

### macOS (Homebrew)

1. Install the Xcode command-line tools (`xcode-select --install`) and [Homebrew](https://brew.sh/). `g++` on macOS is Apple clang, which supports C++17.
2. Install OpenCV:
   ```sh
   brew install openssl@4   # install first, see note below
   brew install opencv
   ```
   pkg-config comes in as a dependency. HighGUI uses the native macOS windowing, so you don't need extra setup for `imshow`.

   > **Note (Homebrew 7.0.9, Oct 2026):** a plain `brew install opencv` can fail with *"A `brew install opencv` process has already locked /opt/homebrew/Cellar/openssl@3"*. No other brew process is involved: opencv's dependency tree includes both `openssl@3` and `openssl@4`, and installing `openssl@4` makes brew re-lock `openssl@3`, which is already locked. Installing `openssl@4` on its own first avoids this. If an install was interrupted, run `brew reinstall openssl@4` and then `brew install opencv`.

### Check the install

```sh
pkg-config --modversion opencv5          # should print 5.0.0
make build/hello_opencv.exe && build/hello_opencv.exe
```

A small window saying "it works" should appear. Press any key to close it.

### Build and run

```sh
make                                     # builds build/main.exe
build/main.exe --video_path source-videos/ucsd-i5-incoming-stabilized-boosted-dslr.mp4 --scale 0.5
```

- The clip needs an entry with a `count_line` in `source-videos/meta.json` (matched by file name).
- `--scale <s>` (`0 < s <= 1`) downscales frames before processing. At 1.0, the side-by-side display is 3840 px wide, so use 0.5 when watching interactively.
- `--headless` skips all display, for timing runs.
- `--kneighbors <4|8>` picks the blob-labeling connectivity (default 4).
- `--event_out <path>` writes one CSV row per counted crossing (`clip,frame,track_id,x`), the input to `scratch/grade.py`.
- Every run prints `Crossings: N` at the end.
- While the window is open: space pauses and resumes; `.` or `k` steps one frame while paused; `q`/Esc quits.
- The `.exe` suffix is kept on macOS too, so targets and commands match on both platforms.

### VS Code build shortcut (optional)

`.vscode/` is gitignored, so each machine needs its own `tasks.json`: a `shell` task running `make` in `${workspaceFolder}`, marked as the default build task (`"group": {"kind": "build", "isDefault": true}`), with `"problemMatcher": ["$gcc"]`.

- **Windows:** run it through MSYS2 bash, with `options.shell.executable` set to `C:\msys64\usr\bin\bash.exe`, args `["--login", "-c"]`, and env `MSYSTEM=UCRT64`, `CHERE_INVOKING=1`. Shortcut: Ctrl+Shift+B.
- **macOS:** plain `make` is enough. Prepend `/opt/homebrew/bin` to `PATH` in `options.env`, so pkg-config is found even when VS Code isn't launched from a terminal. Shortcut: Cmd+Shift+B.

## Data

Source footage is fixed-camera traffic video: the author's own recordings from an I-5 overpass and a city street, plus clips from [Pexels](https://www.pexels.com/) downloaded by hand. Each clip was checked for camera motion, since background subtraction needs a static camera; the own recordings were stabilized in software first. Per-clip metadata (source, resolution/fps, stability, role, count line) lives in `source-videos/meta.json`: the main clip is `ucsd-i5-incoming`, the validation clips are `ucsd-i5-incoming-2`, `ucsd-i5-incoming-phone` and `ucsd-i5-outgoing` (all shot the same day from the same overpass; the last one faces the opposite direction), and `urban-road` (4K, sparse traffic, count line at x = 1920) is the failure-case clip. Until Oct 31 the main and validation clips were the Pexels clips `auckland-hwy` and `auckland-fwy`.

Pexels clips are used under the [Pexels License](https://www.pexels.com/license/) (free to use and modify, no attribution required, no redistributing unaltered copies). No raw video is checked into this repo (see `.gitignore`).

## Benchmark

**Ground truth.** For each graded clip, I stepped through the video frame by frame and recorded every vehicle whose middle crosses the count line (frame, lane, size class) in `ground-truth/<clip>.csv`. The same counting rules apply to every clip.

**Grading.** `scratch/grade.py` matches pipeline crossing events to ground-truth rows one-to-one within ±15 frames (0.25 s at 60 fps). It reports true positives, misses and false counts, and plots the timeline and timing offsets.

**Results** (`--scale 0.5`, current `main`):

| Clip | Role | Ground truth | Before grouping | After grouping |
|---|---|---|---|---|
| `ucsd-i5-incoming` | main (tuning) | 71 | 73 counted, 2 false | **71 counted, 0 false, 0 missed** |
| `ucsd-i5-incoming-2` | validation | 65 | 66 counted, 1 false | **65 counted, 0 false, 0 missed** |
| `ucsd-i5-outgoing` | validation (never tuned on) | 98 | 100 counted, 2 false, 0 missed | **99 counted, 1 false, 0 missed** |
| `urban-road` | failure case | 26 | 37 counted, 13 false, 2 missed | 23 counted, 1 false, 4 missed |

On the DSLR clips pipeline crossings land a median of 2 frames before the human mark; on `ucsd-i5-outgoing` (traffic moving away from the camera) they land 2 frames after it. "Before grouping" is `main` with the grouping stage bypassed; it reproduces the first grades on the two DSLR clips exactly.

**What the errors were.** I stepped through every disagreement in the first grade. Two turned out to be ground-truth mistakes (a car missed at the very end of one clip, and a row with no car on the other), which I corrected. Every real error was the same kind: **one vehicle split into two blobs** in the foreground mask (a car, a maintenance truck, an SUV whose roof rack separated), which the tracker then counted twice.

![Same frame before and after fragment grouping: on the left the silver car on the right is two boxes with two track IDs; on the right it is one box with one ID](docs/media/grouping-before-after.png)

*Frame 1203 of `ucsd-i5-incoming`, without (left) and with (right) union-find grouping. Without it, the silver car's roof and front end separate in the mask, the car becomes two blobs with two tracks, and both get counted as they cross the red line. With grouping, the two fragments are merged into one box and one track.*

There were no merged vehicles and no lost-and-respawned tracks on this footage. So I skipped the blob-splitting approaches I had planned (watershed, track-seeded BFS) and added the union-find grouping stage instead.

**Outgoing clip.** The one false count (frame 326) is not a vehicle. The mask shows a cloud of small specks on bare pavement just ahead of the car that crosses a few frames later (ground truth frame 333). The specks pass the area filter as blobs, spawn tracks, and two of them cross the line at the same frame. Without grouping that is 2 false counts; grouping merges them into 1. I have not found what produces the specks.

**Urban road.** Here the pipeline fails, as expected. Stepping through the misses: frames 178, 377 and 922 are two cars merged into one blob, and at frame 471 the cars diverged just as the front one crossed, so the merged blob's centroid was still on the other side of the line and the crossing was never seen. The one false count (frame 2223) falls where the road is empty; the camera may have been nudged, but I have not confirmed that. Merging is a mask-stage problem that NMS and grouping cannot fix, which is why I did not build a splitting stage. Grouping removes 12 of the 13 false counts the ungrouped pipeline makes on this clip (these look like the same split-vehicle double counts as on the DSLR clips, but I have not stepped through them), at a possible cost: misses 471 and 922 do not appear without grouping, though that build's false counts could be hiding them, and the grouping rule assumes mostly vertical traffic flow.

**Caveats.** The two DSLR clips were shot on the same day from the same overpass, and the grouping thresholds were sized using the fragment boxes from both clips' errors, so `ucsd-i5-incoming-2` is not a fully held-out test for that stage. `ucsd-i5-outgoing` and `urban-road` were never used for tuning, so they are the held-out results; `ucsd-i5-incoming-phone` has no hand count. All clips except `urban-road` are the author's footage from one overpass, so the results say little about other roads. The grouping gap is in processing-scale pixels, so it is only calibrated for `--scale 0.5`.

## Data-structure comparisons

Each structure I wrote was compared with a simpler alternative on the same inputs, with the outputs checked for exact agreement (`--scale 0.5`, `-O2`, every post-warm-up frame of each clip; full tables are in the report, Section 3):

- **BFS labeling vs. label propagation** (`scratch/ccl_bench`): BFS is 17.5-104x faster at 4-connectivity and 8.4-63x at 8-connectivity (about 1 ms per frame vs. 15-21 ms on the I-5 clips). This is the one comparison with a clear win.
- **Heap NMS vs. selection-scan NMS** (`scratch/nms_bench`): identical output on all 9,740 frames and about the same speed (0.16 vs. 0.15 µs per call on `ucsd-i5-incoming`), because there are only 2-9 blobs per frame. The heap pulls ahead only on synthetic input of thousands of boxes (2.6x at 10,000). NMS changed the blob list on just 2 of 23,454 frames across 12 clips, since the morphology close already fuses fragments.
- **Union-find grouping** and **matching** were checked for correctness only, not timed.

## Repository layout

| Path | Contents |
|---|---|
| `src/` | The pipeline: `main.cpp` (frame loop, display, controls), `args.*` (CLI), `ccl.*` (BFS labeling), `heap.*` + `nms.*` (heap NMS), `unionfind.*` + `group.*` (fragment grouping), `tracker.*`, `meta.*` (clip metadata) |
| `scratch/` | Check programs (`ccl_check`, `heap_check`, `nms_check`, `unionfind_check`, `group_check`), benchmarks (`ccl_bench`, `nms_bench`, `run_nms_bench.sh`), tuning and diagnostic tools (`mog2_tune`, `warmup_check`, `blob_dump`, `frame_grid`, `make_demo`, `stage_stills`, `stage_timing`), `grade.py`, `stabilize.py`, and the figure scripts (`bfs_figure.py`, `morph_figure.py`, `nms_figure.py`, `group_figure.py`, `timing_figure.py`, `clip_montage.py`, `pipeline_figure.sh`). Plain `make` builds only `main`; build a tool by name, e.g. `make build/ccl_bench.exe` (`stage_stills` and `stage_timing` have no rule; `stage_timing` builds the same way with its own source file. `stage_stills`: `g++ -std=c++17 -O2 scratch/stage_stills.cpp src/ccl.cpp src/heap.cpp src/nms.cpp src/unionfind.cpp src/group.cpp src/meta.cpp src/tracker.cpp -o build/stage_stills.exe $(pkg-config --cflags --libs opencv5)`) |
| `ground-truth/` | Hand-counted crossings per clip |
| `docs/media/` | Images used in the README and the report: pipeline figures, grading plots, error frames |
| `source-videos/meta.json` | Per-clip metadata: source, resolution, stability, role, count line, ground-truth file |
| `reports/` | `report.md` (the final report) and the weekly progress reports `week-NN.md` |
| `PROGRESS_LOG.md`, `log.md` | Working notes |
