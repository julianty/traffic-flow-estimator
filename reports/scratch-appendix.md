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
| `ucsd-i5-incoming` | 3,306 | 0 | 11 (0.3%) | 6.7 -> 7.0 |
| `ucsd-i5-outgoing` | 4,758 | 0 | 3 | 8.8 -> 9.2 |
| `birdseye-4way` | 626 | 0 | 2 | 1.8 -> 4.9 |
| `ucsd-i5-incoming-dslr` | 2,852 | 0 | 1 | 3.5 -> 4.0 |
| `ucsd-i5-incoming-dslr2` | 2,852 | 0 | 1 | 3.1 -> 3.2 |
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
| `ucsd-i5-incoming` | 214 -> 846 | 0.26 -> 0.73 |
| `ucsd-i5-outgoing` | 187 -> 2,015 | 0.28 -> 0.63 |
| `birdseye-4way` | 6 -> 200 | 0.14 -> 0.54 |
| `ucsd-i5-incoming-dslr` | 57 -> 1,239 | 0.17 -> 0.57 |
| `ucsd-i5-incoming-dslr2` | 50 -> 296 | 0.28 -> 0.58 |
| `16th-st-2` | 77 -> 566 | 0.26 -> 0.52 |
| `16th-st` | 326 -> 1,038 | 0.28 -> 0.49 |
| `i5-incoming` | 310 -> 805 | 0.30 -> 0.46 |

### A.3 Interpretation

With morphology, the largest IoU on 10 of the 12 clips never reaches 0.5, so NMS cannot fire at all. Turning morphology off raises the blob count, the number of overlapping pairs, and the largest IoU on every clip. The likely mechanism is that the 7x7 close fuses neighbouring fragments of one vehicle into a single component. Without it, a vehicle can break into fragments whose boxes overlap heavily. I inferred this from the counts and did not confirm it by inspecting frames.

Removing small islands is not the cause. The area filter drops them in both runs. A small box inside a large one also has an IoU of roughly (small area / large area), far below 0.5, so NMS would not remove it anyway.
