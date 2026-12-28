# SG-3 — Yawn & Facial-Cue Analysis

**Owners:** Shaheer Asghar (456020), Huzyepha Javaid (467746)
**Status:** 🟢 GREEN — mock baseline passes with 0 contract violations; real-data
method selected on YawDD (Config B, F1 0.95). Jetson timing not yet measured.

> **Real-data work:** the YawDD evaluation, the selected method (Config B, outer-lip
> opening / face height, F1 0.95, 9/10 yawns, 0 false alarms, leave-one-person-out)
> and the backup classifier (Config C) live in [`yawn_cues/`](yawn_cues/README.md).
> See [`yawn_cues/docs/DECISION.md`](yawn_cues/docs/DECISION.md) and
> [`yawn_cues/docs/INTERFACE.md`](yawn_cues/docs/INTERFACE.md). Raw videos are not
> committed (YawDD terms); only per-frame feature CSVs and labels.

## Demo videos

Video files are in [`demo/`](demo/):
[`sg3_live_demo_configB_C.mp4`](demo/sg3_live_demo_configB_C.mp4) and
[`sg3_yawn_clip_configB.mp4`](demo/sg3_yawn_clip_configB.mp4).

**Live webcam demo** (desktop CPU, about 2 min). Config B (lip-opening rule) raises yawn alerts in real time, logged in the terminal at 5.3 s, 12.4 s and 20.5 s; then the same run with Config C (window classifier). Overlay shows the outer-lip opening, MAR, alert count and the last 6 s of the signal.

https://github.com/user-attachments/assets/bf4ed4dc-59e9-4212-bb9c-816cbb29742c

**Short clip** (phone recording, 4 s). Config B flagging a yawn with confidence 1.00; the yellow line is the outer-lip opening measure.

https://github.com/user-attachments/assets/c91c95fd-bfbb-4986-b51a-a602ac1080c0


## 1. Purpose

Detect yawning from mouth geometry, providing fatigue evidence that is **independent
of eye closure**.

That independence is the whole reason this module is separate. Per the guide, it
*"provides evidence independent of eye closure and improves robustness to single-cue
failure"* — when the driver wears reflective glasses and SG-2 degrades, SG-4 still has
something to work with.

**Do not reach into SG-2's output from here.** Correlating the two cues is SG-4's job.
If this module starts depending on eye state, the independence that justifies it
disappears.

## 2. Dependencies

Pure Python and the standard library. No numpy, no OpenCV, no model.

Runs in CI with no install, which is why it is testable from week one. Keep it that
way unless the CNN comparison forces otherwise.

## 3. Input / output interface

```
FaceResult  ->  YawnResult
```

**In** — `FaceResult` from SG-1. Uses `landmarks[48:60]` (outer lip). Ignores `image`.

**Out** — `interfaces.contracts.YawnResult`:

| Field | Units | Meaning |
|---|---|---|
| `mar` | ratio | Mouth Aspect Ratio, or `None` if landmarks are degenerate |
| `yawn_flag` | bool | the mouth is wide open **on this frame** |
| `yawn_event` | bool | `True` on the frame a yawn **completes** |
| `yawn_duration_s` | seconds | length of the opening in progress |
| `confidence` | [0, 1] | inherited from SG-1 |

**MAR definition, frozen for V1** (0-indexed iBUG):

```
MAR = |p51 - p57| / |p48 - p54|
      (upper-lip centre to lower-lip centre, over mouth corner to corner)
```

Normalising by mouth width makes it scale-invariant. Changing this breaks
`interfaces/mock/mock_yawn.json` — raise it with the team first.

**Empty behaviour:** upstream `valid=False`, collapsed mouth landmarks, or an
implausibly long opening returns `YawnResult.empty(...)` with a reason.

## 4. How to run

```bash
python module_sg3/run.py                                  # against mock_face.json
python module_sg3/run.py --dump module_sg3/results/run01.json
pytest module_sg3/tests -q
```

Config: `configs/default.yaml` — `mar_threshold`, `hysteresis`, `min_yawn_s`,
`max_yawn_s`.

## 5. Known weakness — measure it, do not hide it

**MAR cannot distinguish a yawn from talking, singing or laughing.** It only knows the
mouth is open.

Two defences are implemented, and neither fully solves it:

1. `min_yawn_s` (0.80 s) — a yawn is sustained; talking produces brief, repeated
   openings. `test_brief_openings_are_not_yawns` covers this.
2. SG-4 looks at yawn *rate over a window*, so one ambiguous event does not decide
   anything.

Quantify the residual error in Lab 7: record clips of a driver talking and report the
false-positive rate. "We know this limitation and here is how big it is" scores; "we
didn't test conversation" does not.

## 6. Test data

- `interfaces/mock/mock_face.json` — 300 frames, 10 s, one scripted yawn at 2.2–3.4 s.
  Mock landmarks are built so this module's real MAR maths recovers the scripted curve
  to within 0.00012.
- `tests/test_yawn_detect.py` — 10 tests: MAR correctness and scale invariance,
  sustained-vs-brief discrimination, the stuck-landmark latch, upstream failure, reset.
- Real clips: **none yet.** You specifically need *talking* footage, which public yawn
  datasets tend not to include. See `datasets/README.md`.

## 7. Current performance

Measured on `mock_face.json`, 300 frames, Windows AMD64, CPython 3.12:

| Metric | Value |
|---|---|
| Latency, mean | **0.006 ms/frame** — the cheapest module in the pipeline |
| Latency, p95 | 0.010 ms |
| Valid frames | 270 / 300 |
| Yawn events | 1 / 1 scripted ✓ |
| Contract violations | 0 |

Real data — YawDD, 30 videos, 10 people, 10 yawns, leave-one-person-out, desktop CPU
(full table in [`yawn_cues/docs/DECISION.md`](yawn_cues/docs/DECISION.md)):

| Config | Yawns caught | False alarms | F1 | Mean alert delay |
|---|---|---|---|---|
| A — MAR > 0.6 for 1.5 s (baseline) | 4/10 | 0 | 0.57 | 1.6 s |
| **B — outer-lip opening / face height > 0.18 for 1.5 s (primary)** | **9/10** | **0** | **0.95** | 1.6 s |
| C — logistic regression on 1.5 s windows (backup) | 10/10 | 3 | 0.87 | 1.3 s |

| Metric | Target | Measured |
|---|---|---|
| Yawn detection F1 | > 0.85 | **0.95** (Config B) ✓ |
| False alarms in talking videos | low | 0 (B), 3 in one video (C) |
| Accuracy with a hand over the mouth | documented | not tested — no such clips |

## A bug already found and fixed here

The first version converted a **tracking failure into fatigue evidence**. A landmark
stuck wide open tripped the `max_yawn_s` limit, reset, started counting a fresh
opening, and when the mouth finally closed it emitted `yawn_event = True` — a camera
glitch became a yawn.

Now latched: once an opening is flagged implausible, the module stays `valid=False`
until the mouth genuinely closes. Covered by
`test_implausibly_long_opening_is_treated_as_tracking_failure`.

Worth remembering as a pattern: **any sensor failure that can be silently reinterpreted
as a positive detection is a bug**, not a quirk.

## Still owed

- [x] Real labelled clips, including drivers talking — YawDD, 30 videos (`yawn_cues/data/`)
- [x] Baseline accuracy on real data — Config A, F1 0.57
- [x] Alternative methods compared with evidence — Configs B and C (`yawn_cues/docs/DECISION.md`)
- [x] Threshold / persistence study across subjects — leave-one-person-out
- [x] False-alarm rate while talking — measured on the talking videos
- [ ] Laughing, drinking, hand over the mouth — not yet tested
- [ ] Run and time Config B on the Jetson Orin Nano
- [ ] Swap the V1 MAR detector in `src/yawn_detect.py` for Config B once SG-1 supplies refined-mesh landmarks
- [ ] Consider additional fatigue cues: head nodding (needs SG-1 head pose), blink
      morphology, eye rubbing (Lab 7 stretch)
