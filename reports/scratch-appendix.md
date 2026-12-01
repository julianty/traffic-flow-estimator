# Scratch: appendix

Draft appendix items for the final report.

## Appendix A: How often NMS changes the result

**Method.** NMS removes a blob only when its box overlaps a larger kept box with IoU above 0.5. For every usable clip, I counted the frames after warm-up (frame > 120) where NMS removed at least one blob. Each clip was run twice: once with the normal pipeline, and once with the morphology pass (open 3x3, close 7x7) turned off. The area filter (area >= 200) stayed on in both runs, so small specks were removed before NMS either way. Both runs used `--scale 0.5` and `scratch/stage_stills.cpp` in `scan` mode, which runs the same stages as `main`. I left out `skyline-hwy`, because the camera moves.

### A.1 Frames where NMS removed a blob

| Clip | Frames scanned | NMS frames, normal pipeline | NMS frames, no morphology | Blobs/frame into NMS (normal -> no morphology) |
|---|---|---|---|---|
| `auckland-fwy` | 2,135 | 0 | 111 (5.2%) | 10.0 -> 19.3 |
| `auckland-hwy` | 1,380 | 1 | 56 (4.1%) | 10.5 -> 24.0 |
| `motorway-vertical` | 420 | 0 | 14 (3.3%) | 7.7 -> 9.2 |
| `urban-road` | 2,130 | 1 | 31 (1.5%) | 1.7 -> 2.8 |
| `ucsd-i5-incoming-phone` | 3,306 | 0 | 11 (0.3%) | 6.7 -> 7.0 |
| `ucsd-i5-outgoing` | 4,758 | 0 | 3 | 8.8 -> 9.2 |
| `birdseye-4way` | 626 | 0 | 2 | 1.8 -> 4.9 |
| `ucsd-i5-incoming` | 2,852 | 0 | 1 | 3.5 -> 4.0 |
| `ucsd-i5-incoming-2` | 2,852 | 0 | 1 | 3.1 -> 3.2 |
| `16th-st-2` | 1,065 | 0 | 1 | 2.8 -> 3.3 |
| `16th-st` | 955 | 0 | 0 | 3.5 -> 3.8 |
| `i5-incoming` | 975 | 0 | 0 | 2.7 -> 3.4 |
| **Total** | **23,454** | **2** | **231** | |

### A.2 How close blob pairs came to the threshold

Every pair of blobs going into NMS in a frame, counted over the whole clip. "Overlapping" means the two boxes share at least one pixel. NMS can only fire when the largest IoU is above 0.5.

| Clip | Overlapping pairs (normal -> no morphology) | Largest IoU (normal -> no morphology) |
|---|---|---|
| `auckland-fwy` | 9,179 -> 36,549 | 0.47 -> 0.64 |
| `auckland-hwy` | 5,055 -> 26,662 | 0.57 -> 0.68 |
| `motorway-vertical` | 593 -> 1,147 | 0.42 -> 0.67 |
| `urban-road` | 1,800 -> 5,337 | 0.53 -> 0.75 |
| `ucsd-i5-incoming-phone` | 214 -> 846 | 0.26 -> 0.73 |
| `ucsd-i5-outgoing` | 187 -> 2,015 | 0.28 -> 0.63 |
| `birdseye-4way` | 6 -> 200 | 0.14 -> 0.54 |
| `ucsd-i5-incoming` | 57 -> 1,239 | 0.17 -> 0.57 |
| `ucsd-i5-incoming-2` | 50 -> 296 | 0.28 -> 0.58 |
| `16th-st-2` | 77 -> 566 | 0.26 -> 0.52 |
| `16th-st` | 326 -> 1,038 | 0.28 -> 0.49 |
| `i5-incoming` | 310 -> 805 | 0.30 -> 0.46 |

### A.3 Interpretation

With morphology, the largest IoU on 10 of the 12 clips never reaches 0.5, so NMS cannot fire at all. Turning morphology off raises the blob count, the number of overlapping pairs, and the largest IoU on every clip. The likely mechanism is that the 7x7 close fuses neighbouring fragments of one vehicle into a single component. Without it, a vehicle can break into fragments whose boxes overlap heavily. I inferred this from the counts and did not confirm it by inspecting frames.

Removing small islands is not the cause. The area filter drops them in both runs. A small box inside a large one also has an IoU of roughly (small area / large area), far below 0.5, so NMS would not remove it anyway.

## Appendix B: Every error, with its frame

Section 4.5 shows one example of each kind of error. This appendix lists all of them. Frames were rendered with `make_demo` (scale 0.5, a 13-frame window around each error, left half the video with boxes, track IDs and the red count line, right half the cleaned mask). "Before grouping" frames use `group=0`. For the grade, a false count is a pipeline crossing with no ground-truth crossing within +-15 frames and a miss is the reverse (Section 4.2).

### B.1 The errors

| Clip | Frame | Type | What the frame shows | Cause | Figure |
|---|---|---|---|---|---|
| `ucsd-i5-incoming` | 1206/1212 (shown: 1209, before grouping) | false counts | The silver car on the right is two stacked boxes (tracks 82 and 26); each track crosses the line | One car split into two blobs | Figure 6 |
| `ucsd-i5-incoming` | 1667/1679 (shown: 1679, before grouping) | false counts | The maintenance truck's ladder rack is its own small box (track 109), separate from the cab (track 106); both cross the line | One truck split into two blobs (rack and cab) | B.1 |
| `ucsd-i5-incoming-2` | 1014 (shown: 1006, before grouping) | false count | A thin box (track 63) sits on the SUV's roof rack above the main box | SUV roof rack became a second blob | B.2 |
| `ucsd-i5-outgoing` | 326 | false count | The car at the bottom is a clean blob; just above the line is a cloud of small mask specks on empty pavement. Track 37 is a small box on the line; track 39's large box is the speck cloud grouped with the car | Specks on empty pavement become tracks that cross; **cause of the specks not identified** | Figure 9 |
| `urban-road` | 178 | miss | The white SUV and the grey car behind it are one connected region in the mask, one box; the same with grouping off | Two cars merged in the mask | Figure 7 |
| `urban-road` | 377 | miss | The red SUV and the dark car behind it are joined by a thin neck in the mask, one box; the same with grouping off | Two cars merged in the mask | B.3 |
| `urban-road` | 471 | miss | Two cars in adjacent lanes, one box covering the whole frame; with grouping off they are two separate boxes | **Caused by grouping**: the boxes overlap in x by about 0.53 of the narrower box (rule: 0.5) and are a few pixels apart in y (limit 10) | Figure 8, B.4 |
| `urban-road` | 922 | miss | The black car and the white car entering at the bottom right touch in the mask by a thin bridge, one box; the same with grouping off | Two cars merged in the mask | B.5 |
| `urban-road` | 2223 | false count | No car on the road. The mask shows only thin lines along the curb and the tram rail edges; track 103 is a small box on the curb at the line | Edges lighting up everywhere is the signature of a small camera shift; **not confirmed** | B.6 |

Reading the frames:
- Frames 178, 377 and 922 show the same single box with grouping on and off, so the merge is in the mask. Frame 471 is the only miss that grouping caused.
- At frame 922 with grouping off there are 14 crossings by that point against 10 with it, because speck tracks around the merged blob add crossings. A miss can be hidden by an unrelated false count, which is probably why 922 only appeared as a miss once grouping was added. I did not verify this by grading a run without grouping.
- Causes marked "not identified" or "not confirmed" were not run down.

### B.2 Frames not shown in Section 4.5

![ucsd-i5-incoming frame 1679 before grouping: the maintenance truck's ladder rack is a separate small box](../docs/media/errors/incoming-1679-split-truck-nogroup.png)

_Figure B.1. `ucsd-i5-incoming`, frame 1679, grouping off. The ladder rack (track 109) is a separate component from the cab (track 106), and both cross the line._

![ucsd-i5-incoming-2 frame 1006 before grouping: a thin box on the SUV's roof rack](../docs/media/errors/incoming2-1006-roofrack-nogroup.png)

_Figure B.2. `ucsd-i5-incoming-2`, frame 1006, grouping off. The roof rack of the SUV becomes its own thin box (track 63). The false count is at frame 1014._

![urban-road frame 377: a red SUV and a dark car joined in the mask, one box](../docs/media/errors/urban-377-merged.png)

_Figure B.3. `urban-road`, frame 377. The red SUV and the dark car behind it are joined by a thin neck in the mask, one box (same with grouping off)._

![urban-road frame 471 without grouping: the two cars are separate boxes](../docs/media/errors/urban-471-nogroup.png)

_Figure B.4. `urban-road`, frame 471, grouping off. The same two cars as Figure 8 are separate boxes, so grouping is what merged them._

![urban-road frame 922: a black car and a white car touching in the mask, one box](../docs/media/errors/urban-922-merged.png)

_Figure B.5. `urban-road`, frame 922 (same with grouping off). The two cars touch through a thin bridge in the mask._

![urban-road frame 2223: an empty road, with thin lines along the curb in the mask](../docs/media/errors/urban-2223-no-car.png)

_Figure B.6. `urban-road`, frame 2223. There is no car on the road; the mask shows thin lines along the curb and rail edges, and track 103 is a small box on the curb at the count line._
