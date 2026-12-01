# Scratch: Section 5, Limits, Future Work and Conclusion (draft prose, Claude-written; rewrite in your own voice)

Every claim below comes from the Section 4 results, the Nov 24 / Dec 1 error review, `CLAUDE.md` or the Nov 25-29 benchmark notes. Items in [brackets] are for you to confirm or cut.

## 5. Limits, future work and conclusion

### 5.1 Limits of the pipeline

**Merged vehicles.** Connected-components labeling cannot separate two vehicles whose masks touch. Three of the four `urban-road` misses (frames 178, 377 and 922) are of this kind, and they look the same with grouping on or off, so the merge happens before grouping. The close kernel does not help: it is already as large as it can be before it starts merging neighbours. A larger close or a looser grouping rule removes split vehicles and creates merged ones.

**The grouping rule assumes vertical traffic.** `groupFragments` joins two blobs when their boxes overlap in x by at least half of the narrower box and are at most 10 pixels apart in y.
Future work might calculate a flow of traffic vector from the crossing line and project onto it instead.

**The tracker is deliberately simple.** The count line is treated as infinite, so a line has to be chosen where no off-road blobs cross that y.
A vehicle that crosses before its track has three hits is not counted.
A missed track keeps its stale position because there is no velocity prediction; a ring buffer of recent centroids could supply a velocity estimate to predict where the vehicle will reappear. None of these produced an error I could find on the I-5 clips, but they are limits on where the pipeline can be pointed.

**Frame-based constants.** `maxMissed` (5), `warmupFrames` (120) and the +-15 frame grading window are counted in frames. They were set on 25 fps footage and then used on 60 fps footage, so they cover less than half the real time they did originally. The fix would be to specify a millisecond delay instead, say 250ms, and calculate the frame window from there.

**NMS rarely acts.** NMS changed the blob list on 2 of 23,454 post-warm-up frames across 12 clips (Appendix A). Connected components are fragments of vehicles, not duplicate detections, and a small box nested in a large one has a low IoU, so plain IoU does not suppress it. The heap is correct and tested, but at 2 to 9 blobs per frame it is no faster than a selection scan (Section 3). It is a data-structure exercise on this problem, not a performance win.

**Evaluation limits.** One person counted the ground truth, three of four clips come from one overpass on one day, and totals are small enough that one error moves recall by 1 to 1.5%.

### 5.2 Future work

In order of how directly the evidence points at them:

1. **Split merged blobs.** The only unexplained-by-design errors left on `urban-road` are merges. Two options were scoped earlier and not built: marker-controlled watershed on the distance transform (seed from the blob's thickest parts, grow the seeds back over the blob), and track-seeded splitting (when a blob holds two predicted track positions, run a multi-source BFS from them). The second would reuse the BFS already written. Either would be measured against the same ground truth.
2. **Make the grouping rule direction-aware.** Use the vehicle's direction of travel (from the track, or from the count line's normal) in place of "overlap in x, gap in y", and express `maxGapY` as a fraction of the vehicle or frame size instead of pixels at one scale. This would address both the 471 miss and the scale calibration.
3. **Ring buffer and velocity.** A fixed-size per-track history of centroids gives a velocity in pixels per frame, which feeds position prediction for missed tracks and, with a pixel-to-world calibration, speed. This was the first stretch goal. It was not built because the error analysis found no tracking errors for it to fix on the I-5 clips.
4. **KD-tree or heap-backed matching.** Nearest-neighbour matching of blobs to tracks is all-pairs today, which is cheap at under 10 of each per frame. A KD-tree would matter only with many more objects. The heap fits the matching step (pop the nearest candidate pair until every track or blob is matched) better than it fits NMS.
5. **Per-lane counts.** The ground truth already records a lane per crossing; the pipeline would need lane geometry (polygons or boundary lines) and would then be graded per lane.
6. **A wider and better-controlled evaluation.** A second human counter on the same clips, footage from other sites and times of day, and a run at scale 1.0 to see which constants move.

### 5.3 Conclusion

A classical pipeline, with MOG2, morphology, a hand-written BFS labeling, heap-based NMS, union-find fragment grouping and a greedy tracker, counted the vehicles crossing a line exactly on the main clip (71 of 71) and on one validation clip (65 of 65), and within one false count on the other (99 against 98), with no re-tuning on the validation clips. On the failure-case clip it reached 23 against 26, with four misses and one false count, and the misses were merged vehicles, which is the limit of connected components.

The data structures differ in how much they mattered. BFS labeling was the clear win over label propagation (about 17 to 104 times faster at 4-connectivity across the three clips). Union-find grouping removed every false count on the two DSLR clips, at the cost of one extra miss on `urban-road`. The max-heap was correct and matched the brute-force alternative, but NMS almost never changes the result on this problem. The stretch structures, the ring buffer and the KD-tree, were not built.

The main lesson is that on this footage the accuracy was decided at the mask stage, not by the data structures downstream: every real error was a vehicle fragmented or merged before tracking began.
