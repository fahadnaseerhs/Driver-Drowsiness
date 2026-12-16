# SG3 Primary vs Backup - Decision Record
Data: 30 YawDD videos, 10 people (4 glasses, 1 sunglasses, 5 none), 10 labelled yawns, 640x480 @ 30 fps, in-car camera.
Landmarks: MediaPipe Face Mesh with `refine_landmarks=True` (see `src/landmarker.py`). All thresholds below belong to this setting.
Protocol: event-level, leave-one-person-out (a person is never in the data used to tune or train for that person).
An alert is correct only if it lands inside a labelled yawn (-0.5 s ... +1.0 s); every other alert is a false alarm, including inside talking and normal videos.

| Config | Yawns caught (95% CI) | False alarms | F1 | Mean alert delay |
|---|---|---|---|---|
| A  baseline: MAR > 0.6 for 1.5 s | 4/10 (0.17-0.69) | 0 | 0.57 | 1.6 s |
| old B: MAR > 0.5 for 1.0 s (tuned on synthetic data) | 8/10 (0.49-0.94) | 0 | 0.89 | 1.0 s |
| tuned rule on MAR | 9/10 (0.60-0.98) | 3 | 0.82 | 0.6 s |
| **B: tuned rule on outer-lip opening / face height** | **9/10 (0.60-0.98)** | **0** | **0.95** | 1.6 s |
| **C: logistic regression on 1.5 s windows** | **10/10 (0.72-1.00)** | **3** | **0.87** | 1.3 s |

## Decision
**Primary: Config B** - outer-lip opening / face height, smoothed over 0.3 s, threshold 0.18 held for 1.5 s.
**Backup: Config C** - logistic regression on 1.5 s windows of five mouth measures, alert after 4 consecutive positive windows.

Why B is primary: no false alarms, the best F1 (0.95), only two tuned numbers, no model file, easy to explain, runs on the Jetson with NumPy alone.
B is also stable: any persistence from 0.5 s to 1.5 s catches 9/10 with 0 false alarms (threshold 0.21 down to 0.18); 1.5 s is the most conservative choice and
the slowest (1.6 s delay). For a faster alert edit `configs/config_b.json` (for example T 0.20, P 1.0 s -> 1.2 s delay, same 9/10, 0 false alarms in this data).
Why C is the backup: it caught all 10 yawns, including the one B misses (person 3), but raised 3 false alarms, all in the talking video of person 28.
B and C are not statistically distinguishable on recall with 10 events.

## Landmark quality changed the picture (important)
The first version used MediaPipe's default mesh. On wide-open mouths its lower-lip points stayed near the upper lip, so the measured opening was too small:
with that mesh A caught 0/10 and B 8/10. Switching to `refine_landmarks=True` puts the lower-lip points on the lower lip (checked frame by frame)
and everything improved (table above). Earlier I blamed the failure only on thresholds tuned with synthetic data; that was incomplete - landmark quality was a major part.
Thresholds do not transfer between meshes: SG1 must supply landmarks from the same refined mesh.

## Known weaknesses
- Person 3 (glasses): in a wide yawn the lower-lip landmarks collapse onto the upper lip even with the refined mesh, so B never sees the opening (C still catches it).
- C: 3 false alarms in one talking video (person 28 at 13.5, 15.9 and 25.5 s).
- Nothing here tests laughing, singing, eating or a hand over the mouth. False-alarm behaviour on those is UNKNOWN.
- Very small data: one yawn changes recall by 10 points; the intervals above are wide.

## Honesty notes
- The yawn start/end times were read from video frames at 1-second spacing (+-0.5 s) by the AI assistant, not by an independent human annotator. Re-check them with `tools/contact_sheet.py`.
- The choice of outer-lip opening was made after comparing several measures on all 10 people, and the landmark setting was chosen after looking at frames from these videos, so B's numbers are mildly optimistic.
- C's final settings were chosen on the same 10 people; the nested figure in the table is the honest one.
- Re-check everything on your own recordings before the final system test.

## Next steps (Week 6)
Record a second, independent test set (laughing, singing, a hand over the mouth, glasses, night); run B and C on the Jetson; give SG4 `yawn_cue`; decide how many yawns SG4 needs before a drowsiness warning.
