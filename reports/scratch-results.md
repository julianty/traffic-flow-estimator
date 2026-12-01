# Scratch: Section 4, Ground Truth and Accuracy (points to hit)

Outline only; the body text is Julian's to write. Numbers are from `py -3.11 scratch/grade.py --tol 15` re-run Dec 1 (identical to the Nov 24 grades). Items in [brackets] are for you to decide or confirm. Plots are in `build/grade/` (gitignored; copy the ones you use into `docs/media/`).

## 4. Ground truth and accuracy

### 4.1 Ground truth

- One CSV per clip in `ground-truth/<alias>.csv`: `clip, frame, lane, type, notes`, one row per vehicle crossing. You counted by stepping through `main` with `.` / `k`, so the frame numbers are the `Frame:` numbers on screen.
- Counting rules (same for every clip): the frame is when the vehicle's **middle** crosses the count line (matches the tracker's centroid side change); only frames after 120 (the warm-up); a vehicle already past the line at frame 120 is not counted; lanes numbered left to right; `type` is a size class (car / truck / motorcycle), not body style.
- Counts: `ucsd-i5-incoming` 71 (lanes 16/21/18/16), `ucsd-i5-incoming-2` 65 (21/15/17/12, one truck), `ucsd-i5-outgoing` 98 (19/23/13/21/22, all cars), `urban-road` 26 (23 car / 2 motorcycle / 1 truck; lanes 9/12/5).
- Say honestly: one counter (you), no second count to measure agreement. The first count had two mistakes that the grade exposed (a missed lane 3 car at frame 2970 on `ucsd-i5-incoming`, a phantom lane 2 row at 769 on `ucsd-i5-incoming-2`); both were corrected after stepping through the disagreement. [Say whether you recounted `ucsd-i5-outgoing` / `urban-road` independently of the pipeline output. If the pipeline's errors were looked at before finalizing those counts, say so.]
- `ucsd-i5-incoming-phone` has no ground truth and is not in the report.

The ground truth measurements were tabulated by myself into .csv files which the benchmark scripts later loaded and compared to the results from the pipeline. The videos were played back frame by frame to get accurate frame times when the middle of the vehicle crossed the crossing-line.
As discussed previously, due to the warm-up period for the background subtraction, counts only began after 120 frames of the video had elapsed.

Since only one person labeled the data, there's little guarantee of their accuracy. Running the pipeline on the data revealed some labeling errors that I had made and later corrected.

### 4.2 Method

- Pipeline output: `--event_out` writes one CSV row per crossing (`clip, frame, track_id, x`).
- Matching (`scratch/grade.py`): greedy one-to-one match between pipeline crossings and your marks, within **+-15 frames** (about 250 ms at 60 fps, 0.6 s at 25 fps); lanes are ignored in matching.
- Terms to define once: matched (true positive), **false count** (pipeline crossing with no mark), **miss** (mark with no crossing), precision = matched / pipeline, recall = matched / truth. Report false counts and misses separately, not just totals, because equal totals can hide one of each.
- [Why +-15: a car crosses the line in a few frames, and the pipeline leads the human mark by about 2 frames (the offset plots), so 15 is generous but still far smaller than the gap between consecutive vehicles in the same lane. Confirm you are happy with that reasoning.]
- Tuning protocol (the fairness statement, repeat from 2.7 in one sentence): tuned on the Auckland clips and then `ucsd-i5-incoming`; `ucsd-i5-incoming-2` and `ucsd-i5-outgoing` were run without re-tuning; `urban-road` is a deliberate failure case. One caveat: grouping was designed from the main clip's errors, so the main clip's 71/71 is partly fitted. The validation clips are the honest test.

The pipeline script allows a flag `--event_out` that writes a CSV with one row per crossing with the column format `clip, frame, track_id, x`. `clip` is the filename alias of the clip, `frame` is the frame count from the start of the video that the crossing occurred, `track_id` is the track id of the tracking function within the pipeline, and `x` is the full-resolution x coordinate that the crossing occurred. The pipeline was tuned on vertically traversing traffic, so a more general tracker should record both `x, y`.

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

### 4.3 Results (`--scale 0.5`, after grouping)

| Clip                 | Role         | Ground truth | Pipeline | Matched | False counts | Misses | Precision | Recall | Median offset (frames) |
| -------------------- | ------------ | ------------ | -------- | ------- | ------------ | ------ | --------- | ------ | ---------------------- |
| `ucsd-i5-incoming`   | main         | 71           | 71       | 71      | 0            | 0      | 1.000     | 1.000  | -2                     |
| `ucsd-i5-incoming-2` | validation   | 65           | 65       | 65      | 0            | 0      | 1.000     | 1.000  | -2                     |
| `ucsd-i5-outgoing`   | validation   | 98           | 99       | 98      | 1            | 0      | 0.990     | 1.000  | +2                     |
| `urban-road`         | failure case | 26           | 23       | 22      | 1            | 4      | 0.957     | 0.846  | 0                      |

- Point to make: the intro table (1.7) already shows this; here, add the precision / recall and offset columns and the per-error explanations in 4.5. Avoid repeating the 1.7 prose.
- Offset: on the DSLR clips the pipeline crossing leads your mark by about 2 frames (median -2; a human marks when the car visibly passes the line, the centroid of the blob can reach it slightly earlier). On `ucsd-i5-outgoing` the sign flips (+2): the cars drive away from the camera, so the visible middle of the car and the blob centroid are offset the other way. [This is a plausible reading, not checked. Say "likely" or check the `offset` plots.]

![Timeline of ground-truth crossings (top row) and pipeline crossings (bottom row) over the clip, joined by lines; all 71 are matched](../docs/media/grade-incoming-timeline.png)

_Figure 4. `ucsd-i5-incoming`: ground-truth crossings (top) and pipeline crossings (bottom) over the whole clip, with each matched pair joined by a line. All 71 crossings are matched; there are no misses or false counts. The grey band is the 120-frame warm-up, where counting is off._

![Histogram of pipeline minus ground-truth frame for the 71 matched crossings, centred on -2](../docs/media/grade-incoming-offset-hist.png)

_Figure 5. `ucsd-i5-incoming`: pipeline frame minus ground-truth frame for the 71 matched crossings. The median is -2 frames and 62 of 71 are within 3 frames, far inside the +-15 window. A negative offset means the pipeline crossed before the human mark._

[Optional, `docs/media/grade-outgoing-offset-hist.png`: the same histogram for `ucsd-i5-outgoing`. It has the opposite sign (all 98 offsets between 0 and +4, median +2, 94 within 3 frames) and is much tighter, which is the evidence for the sign-flip sentence above. Add it as a Figure 5b if you keep that sentence.]

### 4.4 Effect of grouping (before / after)

"Before" = `main` with the `groupFragments` call bypassed (reproduces the Nov 6 grades exactly).

| Clip                 | Pipeline before / after | False counts before / after | Misses before / after |
| -------------------- | ----------------------- | --------------------------- | --------------------- |
| `ucsd-i5-incoming`   | 73 / 71                 | 2 / 0                       | 0 / 0                 |
| `ucsd-i5-incoming-2` | 66 / 65                 | 1 / 0                       | 0 / 0                 |
| `ucsd-i5-outgoing`   | 100 / 99                | 2 / 1                       | 0 / 0                 |
| `urban-road`         | 37 / 23                 | 13 / 1                      | 2 / 4                 |

- Point to make: grouping removed every false count on the two DSLR clips and cut `urban-road`'s from 13 to 1, but `urban-road` misses went from 2 to 4.
- Be careful: the I-5 clips were what grouping was designed on (the errors were stepped through on the main and `-2` clips), so the "before" numbers there are the motivation, not an independent test. `ucsd-i5-outgoing` and `urban-road` improved without being used to size the rule.
- Checked Dec 1 by rendering frames 471 and 922 with and without grouping (see 4.5): **471 is caused by grouping** (two cars in adjacent lanes united by the x-overlap / y-gap rule); **922 is a mask-level merge**, the same with grouping off. So of the two extra misses, one is grouping's fault and one is not. Net cost of grouping on `urban-road`: one extra miss, against 12 fewer false counts.

This table illustrates the effect of adding the grouping step to the pipeline. The main clips were `ucsd-i5-*`. Without grouping, these clips produced false counts due to cars being fragmented. Adding grouping removed these errors from the clips.
When testing an unrelated clip `urban-road` which seems to be a non-highway road, grouping introduced more misses (2 -> 4), but also reduced false counts (13 -> 1).

### 4.5 Error analysis (one example of each kind; all errors in Appendix B)

Every error falls into one of four kinds. The table counts them and names the frame shown in this section; the other frames are in Appendix B. Frames were rendered with `make_demo` (left half: video with boxes, track IDs and the red count line; right half: the cleaned mask). The "before grouping" frames use the same pipeline with the `groupFragments` call bypassed.

| Kind of error                                  | Errors                          | Where                                                                 | Shown here              | Others in Appendix B            |
| ---------------------------------------------- | ------------------------------- | --------------------------------------------------------------------- | ----------------------- | ------------------------------- |
| One vehicle split into two blobs (false count) | 3, all before grouping; 0 after | `ucsd-i5-incoming` 1206/1212 and 1667/1679, `ucsd-i5-incoming-2` 1014 | `ucsd-i5-incoming` 1209 | 1679 (truck), 1006 (roof rack)  |
| Two vehicles merged in the mask (miss)         | 3                               | `urban-road` 178, 377, 922                                            | `urban-road` 178        | 377, 922                        |
| Two vehicles merged by grouping (miss)         | 1                               | `urban-road` 471                                                      | `urban-road` 471        | the same frame without grouping |
| A track with no vehicle (false count)          | 2                               | `ucsd-i5-outgoing` 326, `urban-road` 2223                             | `ucsd-i5-outgoing` 326  | 2223                            |

**Split vehicle.** [Figure 6] shows the silver car on the right as two stacked boxes, each with its own track, and each track crosses the line and is counted. This is the kind that grouping was built to fix; every real error on the I-5 clips before grouping was of this kind.

![ucsd-i5-incoming frame 1209 before grouping: the silver car on the right is two stacked boxes, tracks 82 and 26](../docs/media/errors/incoming-1209-split-car-nogroup.png)

_Figure 6. `ucsd-i5-incoming`, frame 1209, grouping off. The car at the right edge of the frame is split into two components, so two tracks (82 and 26) cross the count line and the car is counted twice._

**Merged in the mask.** [Figure 7] shows the white SUV and the grey car behind it as one connected region in the mask, so they get one box and one track. The pipeline records one crossing for two vehicles. Frames 377 and 922 look the same way. These look identical with grouping on or off, so the merge happens before grouping and the only fixes are at the mask stage (a smaller close kernel, or splitting blobs).

![urban-road frame 178: a white SUV and a grey car behind it form one connected region in the mask and one box](../docs/media/errors/urban-178-merged.png)

_Figure 7. `urban-road`, frame 178 (same with grouping off). Two cars overlap in the image and the mask joins them into one blob. One crossing is counted for two vehicles, which is a miss._

**Merged by grouping.** [Figure 8] is the one miss that grouping caused. With grouping off, the two cars are separate boxes (Appendix B shows that frame); with it on, the rule united them: their boxes overlap in x by about 0.53 of the narrower box's width (the threshold is 0.5) and are a few pixels apart in y (the limit is 10). This is the cost of the grouping rule, which was sized for vertical traffic.

![urban-road frame 471 with grouping: two cars in adjacent lanes share one box covering the whole frame](../docs/media/errors/urban-471-grouped.png)

_Figure 8. `urban-road`, frame 471, grouping on. Two cars in adjacent lanes are united into one box. The crossing at this frame is missed._

**A track with no vehicle.** [Figure 9] shows a cloud of small specks in the mask on empty pavement just above the count line, ahead of the car that crosses a few frames later. Some become tracks (track 37 is the small box on the line) and cross it. I did not identify what produced the specks. The other example, `urban-road` 2223, is a frame with no car on the road at all; the mask shows only thin lines along the curb and rail edges, which suggests a small camera shift, though I did not confirm that.

![ucsd-i5-outgoing frame 326: a cloud of specks on empty pavement above the count line, with a small box on the line](../docs/media/errors/outgoing-326-specks.png)

_Figure 9. `ucsd-i5-outgoing`, frame 326. A car (bottom) is correctly one blob; a cloud of mask specks on the empty pavement above the line produces a track that crosses it, a false count._

- Point to make: **on the I-5 footage every real error was one vehicle fragmented into two blobs**, and none were merged vehicles or lost / re-spawned tracks. That is a finding about the mask stage (MOG2 + morphology), not the data structures; it is why the ring buffer would not have fixed anything observed.
- The `urban-road` misses are the opposite failure: **merging** (two vehicles, one blob). Connected components cannot separate touching vehicles; the options (marker-controlled watershed on the distance transform, track-seeded splitting) were scoped in the Roadmap but not built. Cross-reference Section 5.
- Grouping and merging pull in opposite directions: fixing fragments (grouping, a bigger close kernel) raises the risk of merging neighbours (the 9x9 close merged cars on `auckland-hwy`; grouping caused the 471 miss, confirmed on the frame). A good sentence for the discussion; it is also the argument for a stricter x-overlap or a lower `maxGapY`, which was not tried.
- Say plainly which causes are unidentified (outgoing 326's specks, urban-road 2223) rather than guessing.

### 4.6 Threats to validity / honest caveats (short)

- One human counter; counts finished after seeing pipeline output on some clips [confirm, see 4.1].
- Few clips, one location (I-5 overpass) for three of four; same day, same camera spot, so the validation is across takes and cameras (DSLR vs. phone), not across sites. `urban-road` is the only different scene.
- Totals are small (65-99 vehicles); a single error moves recall by 1-1.5%. Report counts of errors, not just percentages.
- Constants counted in frames (`maxMissed` 5, `warmupFrames` 120, the +-15 tolerance) cover different real time at 25 vs. 60 fps; the I-5 clips are 60 fps.
- Scale: everything was tuned and graded at 0.5; `maxGapY` is only calibrated for 0.5.

At this point, I want to note some caveats for interpreting this data. Since there was only one person doing the data labeling, it's not possible to have a consensus measurement.
There were only a small set of clips tested, and three of them were filmed on the same day at the same location. The time of day, visibility, shadows, and traffic flow do not have variety.
Tuning a deliverable product would need to cover many disparate environmental conditions, camera angles, and traffic conditions to name a few.
The pipeline itself was tuned to 60fps 1080p video at 0.5 scale. The many parameters that affect model results work well on this set of videos, but cannot be assumed to generalize to others.

## Things I could not verify from the repo

- Whether the `ucsd-i5-outgoing` and `urban-road` ground truth was finalized before looking at the pipeline's errors (affects 4.6).
  > It was finalized
- The explanation of the +2 vs. -2 offset sign (4.3).
  > I believe it was partially due to pieces of the shadow extending one way or the other on outgoing or incoming traffic
- (Resolved Dec 1) grouping caused `urban-road` 471 but not 922 (4.4, 4.5). Still unverified: that 922 was "not missed" without grouping only because of an unrelated false count.

## Open choices for you

- Whether `ucsd-i5-incoming-2` gets its own rows (this outline assumes yes; the Nov 23 plan said "if space allows").
- Whether to include the before / after-grouping table (4.4) here or only cite it from Section 2.5 and the intro. I would keep it: it is the one place the effect of a data structure on accuracy is measured.
- Which plots to include (suggest: main-clip timeline plus one offset histogram).
  > Let's add both these plots in the draft.
- Whether 4.5's per-error table goes in the body or an appendix (the page budget is 3-7 pages).
