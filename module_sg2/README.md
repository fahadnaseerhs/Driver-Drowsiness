# SG-2 — Eye State & Blink Analysis

**Team:** G2-D1 · **Sub-group:** SG-2
**Owners:** Anss Ahmad (457506), Abdul Sammi Khan (455712)
**Status:** 🟢 GREEN — baseline implemented, runs on mock data, 0 contract violations;
live webcam demo, backup algorithm and latency benchmark added. Lab 11 adds a menu program,
a second eye-state method and a real-data comparison on two people: frame F1 0.99 for the
learned blink score, 0.92 for EAR.

## Lab 11: real input, three methods

Report, how to run, results and limits: [`lab11/README.md`](lab11/README.md).

```bash
python module_sg2/lab11/app.py        # choose the algorithm, then live camera / video / CSV
```

Demo videos: [EAR and blink score side by side](lab11/demo/compare_ear_vs_blink_score.mp4) ·
[blink score with drowsiness alert](lab11/demo/drowsiness_demo_blink_score.mp4).

Real output for SG-4: [`results/lab11/for_sg4/`](results/lab11/for_sg4/).

## Midterm submission

| | |
|---|---|
| Midterm evaluation README | [`midterm/README_mid_evaluation.md`](midterm/README_mid_evaluation.md) |
| Runnable code (demo, backup, benchmark) | [`midterm/code/`](midterm/code/) — how to run: [`midterm/code/README.md`](midterm/code/README.md) |
| Latency / FPS results | [`midterm/latency.md`](midterm/latency.md) |
| Demo video + how to record it | [`midterm/demo_video.mp4`](midterm/demo_video.mp4) · [`midterm/RECORD_DEMO.md`](midterm/RECORD_DEMO.md) |
| Project board tasks | [`midterm/PROJECT_BOARD_TASKS.md`](midterm/PROJECT_BOARD_TASKS.md) |
| Email draft | [`midterm/EMAIL_DRAFT.md`](midterm/EMAIL_DRAFT.md) |

> The two sections below describe the midterm choice. Lab 11 measured the methods on real
> clips and made the learned blink score primary and EAR the backup:
> [`lab11/README.md`](lab11/README.md), Task 6.

### Primary algorithm — MediaPipe Face Mesh landmarks + Eye Aspect Ratio (EAR)

SG-1's MediaPipe Face Mesh (BlazeFace detector + CNN landmark regressor, 468 points mapped
to iBUG-68) gives 6 points per eye; SG-2 computes EAR = (‖p2−p6‖ + ‖p3−p5‖) / (2‖p1−p4‖) and
thresholds it with hysteresis. **Why:** Face Mesh tracks between frames, so it is real-time on
a laptop CPU and has a GPU/TFLite path for the Jetson; it is far more robust than HOG under
head turns and partial occlusion. EAR on top is arithmetic (~0.01 ms), explainable and
scale-invariant — the right cost profile for an 8 GB Jetson shared with five other modules.

### Backup algorithm — dlib HOG face detector + 68-landmark predictor + the same EAR

`python midterm/code/demo.py --algo backup`. **Why:** fully independent of MediaPipe (different
detector, different landmark model), so if Face Mesh fails on a driver, a camera or a Jetson
build, we still have a working eye-state cue. Because the EAR stage is identical, comparing the
two separates landmark errors from EAR-rule errors. Trade-off: HOG is frontal-only, weaker in
low light and slower on CPU (see [`midterm/latency.md`](midterm/latency.md)), so it is the
backup, not the default.

## Open-source code

**Open-source libraries and models used:**

| Library / model | Used for | Source |
|---|---|---|
| MediaPipe 0.10.14 — Face Mesh (BlazeFace + face landmark model, bundled in the wheel) | Primary landmarks (via SG-1) | https://github.com/google-ai-edge/mediapipe |
| OpenCV 4.10 (`opencv-python`) | Camera/video I/O, drawing, `VideoWriter` | https://github.com/opencv/opencv-python |
| dlib 19.24 (`dlib-bin` prebuilt wheel) — HOG frontal face detector | Backup face detection | http://dlib.net · https://github.com/davisking/dlib · https://pypi.org/project/dlib-bin/ |
| MediaPipe Face Landmarker model `face_landmarker.task` (blendshape scores) | Lab 11 blink-score method | https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker (downloaded on first run, not committed) |
| `shape_predictor_68_face_landmarks.dat` (dlib, trained on iBUG 300-W) | Backup 68 landmarks | http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2 (downloaded on first run, not committed) |
| NumPy 1.26 | Arrays (OpenCV/MediaPipe dependency) | https://numpy.org |
| PyYAML 6.0 | Config files | https://pyyaml.org |
| EAR formula | Soukupová & Čech, *Real-Time Eye Blink Detection using Facial Landmarks*, CVWW 2016 | https://vision.fe.uni-lj.si/cvww2016/proceedings/papers/05.pdf |
| Sample clip `midterm/code/sample.mp4` | Built from dlib's example image `examples/faces/2009_004587.jpg` | https://github.com/davisking/dlib/tree/master/examples/faces |
| 468→68 Face Mesh index mapping | Community mapping used by SG-1 | `module_sg1/src/face_landmarks.py` |

No tutorial code was copied verbatim. The early prototype (dlib + `imutils`, in the style of
the common EAR blink-detection tutorials) was rewritten as `backup_dlib.py` without `imutils`.

## 1. Purpose

Decide whether the driver's eyes are open or closed on each frame, count blinks, and
track how long the eyes have been continuously closed.

Eye behaviour is the strongest single drowsiness cue, and the guide separates it out
precisely because it is *"a major but independently testable drowsiness cue."*

The important distinction this module owns: **a blink is not a closure.** A 120 ms
blink is normal alertness. A 1.8 s closure is a microsleep. If they get conflated,
SG-4 sees an inflated blink rate and loses the PERCLOS signal that actually matters.

### Where SG-2 sits

```
CAMERA ─► SG-1 face + 68 landmarks ─► SG-2 EYE (EAR) ─┐
                               └────► SG-3 YAWN (MAR) ┴─► SG-4 PERCLOS window ─► SG-5 OK/WARN/ALERT
```

### Algorithm choice

| Option | Role | Why |
|---|---|---|
| **EAR on landmarks** (Soukupová & Čech, 2016) | **Baseline** — `src/eye_state.py` | ~0.01 ms/frame, no model, explainable, scale-invariant. Weak on glasses, glare, low light, large head yaw. |
| **MobileNetV2 open/closed classifier** on SG-1's eye ROIs | **Comparison** (Labs 5–6) | Learns appearance, so it copes better with glasses and dim light; costs memory and FPS on the Jetson. Ties EAR at 49 in the decision matrix, so the choice is made with measured numbers. |
| dlib HOG + 68-point predictor, same EAR | **Backup** — `midterm/code/backup_dlib.py`, `--algo backup` | Same EAR maths on a different landmark detector; tells an EAR failure apart from an SG-1 landmark failure, and is a fallback if MediaPipe is unavailable. |

## 2. Dependencies

The analyser (`src/eye_state.py`) is pure Python and the standard library. **No numpy,
no OpenCV, no model.**

That is deliberate: this module runs anywhere, in CI, with no install, which means it
can be tested on every push from week one. Keep it that way unless the CNN comparison
forces otherwise.

The **live demo** (`live_demo.py`) additionally needs what SG-1 needs, all pinned in the
root `requirements.txt`: `mediapipe==0.10.14`, `opencv-python==4.10.0.84`,
`numpy==1.26.4`, `PyYAML`.

> **Windows:** use Python **3.10–3.12** (3.11 recommended). The pinned
> `mediapipe==0.10.14` only ships wheels up to Python 3.12, and newer MediaPipe releases
> dropped the legacy `mp.solutions` API that SG-1 uses. Either mismatch ends in
> `AttributeError: module 'mediapipe' has no attribute 'solutions'`.
> The demo checks this at start-up and prints the fix. Also make sure no file or folder
> called `mediapipe` sits next to your script, because it would shadow the package.

## 3. Input / output interface

```
FaceResult  ->  EyeResult
```

**In** — `FaceResult` from SG-1. Uses `landmarks[36:42]` (driver's right eye) and
`landmarks[42:48]` (left). Ignores `image` entirely.

**Out** — `interfaces.contracts.EyeResult`:

| Field | Units | Meaning |
|---|---|---|
| `ear_left`, `ear_right` | ratio | per-eye Eye Aspect Ratio, or `None` if degenerate |
| `ear` | ratio | mean of the eyes that were available |
| `eye_state` | enum | `OPEN` / `CLOSED` / `UNKNOWN` |
| `blink_event` | bool | `True` on the frame a blink **completes** |
| `closure_duration_s` | seconds | continuous closure up to this frame; `0.0` when open |
| `confidence` | [0, 1] | lowered to 0.6× when only one eye was usable |

**EAR definition, frozen for V1** (0-indexed iBUG):

```
EAR = (|p37 - p41| + |p38 - p40|) / (2 × |p36 - p39|)     per eye
```

Scale-invariant: the driver leaning closer does not change it. Changing this formula
breaks `interfaces/mock/mock_eye.json` — raise it with the team first.

**Empty behaviour:** upstream `valid=False`, or collapsed eye landmarks, returns
`EyeResult.empty(...)` with the upstream reason propagated.

> **An unobserved driver is not a closed-eye driver.** When the face is lost, this
> module resets `closure_duration_s` to 0 rather than carrying it forward. Inventing
> closure through a tracking gap would manufacture drowsiness evidence out of a
> camera problem.

**Live demo I/O** (`live_demo.py`):

| | What |
|---|---|
| In | webcam index (`--source 0`) or a video file, BGR frames, 1280×720 requested |
| Out | an OpenCV window with the HUD (EAR per eye and mean, OPEN/CLOSED, blink count and blinks/min, closure time, threshold, FPS, contract violations, rolling EAR graph); a red **DROWSINESS ALERT** banner and a beep when the eyes have been closed for `--alert-s` (default 1.5 s); optional `--dump` JSON of every `EyeResult`; a one-line summary on exit |

The demo alert is a stand-in for SG-4/SG-5 so a single module can be shown on its own;
the system's real decision is SG-5's.

## 4. How to run

```bash
python module_sg2/run.py                                  # against mock_face.json
python module_sg2/run.py --dump module_sg2/results/run01.json
python module_sg2/run.py --config module_sg2/configs/experiment_a.yaml
pytest module_sg2/tests -q
```

Live webcam (needs `pip install -r requirements.txt`):

```bash
python module_sg2/live_demo.py                                    # laptop webcam
python module_sg2/live_demo.py --source 1                         # external camera
python module_sg2/live_demo.py --alert-s 2.0 --dump module_sg2/results/live01.json
```

Keys: `q`/`Esc` quit · `r` reset counters · `[` / `]` EAR threshold −/+ 0.01 · `m` mirror.
The preview is mirrored for the driver, but SG-1 always gets the un-mirrored frame,
as the contract requires.

Config: `configs/default.yaml` — `ear_threshold`, `hysteresis`, `min_blink_s`,
`max_blink_s`, and an optional per-driver baseline normalisation (off by default).

## 5. Test data

- `interfaces/mock/mock_face.json` — 300 frames, 10 s. Contains six short blinks, a
  1.8 s sustained closure, and a 1 s no-face gap. The mock landmarks are built so this
  module's real EAR maths recovers the scripted curve to within 0.00003.
- `tests/test_eye_state.py` — 11 tests: EAR correctness and scale invariance, blink
  vs. closure classification, single-frame jitter rejection, threshold chattering,
  upstream failure, reset between clips.
- `tests/test_live_demo.py` — 4 tests for the demo's alert and blink-rate helpers
  (no camera needed).
- `tests/test_lab11.py` — 13 tests for the Lab 11 file formats, blink-score method and scoring.
- Real clips: the midterm webcam video (tuning only) and the prompted Lab 11 recordings, see
  [`lab11/README.md`](lab11/README.md). No glasses or night coverage yet. Risk R1 (no glasses, no night coverage) is owned by this
  sub-group and has the longest lead time of anything on the register.

## 6. Current performance

Measured on `mock_face.json`, 300 frames, Windows AMD64, CPython 3.12:

| Metric | Value |
|---|---|
| Latency, mean | **0.012 ms/frame** |
| Latency, p95 | 0.019 ms |
| Valid frames | 270 / 300 (30 are the scripted no-face gap) |
| Blinks detected | 5 (see note) |
| Contract violations | 0 |

> Five blinks, not six. The sixth short closure ends at 7.98 s and the lids finish
> opening inside the 8.0–9.0 s no-face gap, so its completion is never observed. This
> is correct — and it means **blink rate is systematically under-reported around
> tracking dropouts.** Tell SG-4 to read `blink_rate_per_min` together with
> `confidence`, not alone.

Live webcam, SG-1 + SG-2 together (copy from the summary line `live_demo.py` prints on exit):

| Metric | Value | Hardware |
|---|---|---|
| FPS (algorithm, 1000/mean) | 175 primary · 42 backup | HP ZBook Fury 15 G7, i9-10885H CPU, 1280×720 |
| SG-1 + SG-2 latency | 5.7 ms/frame primary · 23.8 ms/frame backup (mean) | same; full table in [`midterm/latency.md`](midterm/latency.md) |
| Contract violations | 0 | |

Accuracy on the two Lab 11 test clips (two people, 128 s, indoors, no glasses). The mock is not
used for this: it is synthetic and would flatter any method.

| Metric | Target | EAR | Blink score |
|---|---|---|---|
| Blink detection F1 | > 0.90 | 0.96 | 1.00 |
| Closed-eye frame F1 | > 0.95 | 0.92 (missed) | 0.99 |
| Accuracy with glasses | > 0.85 | — | — |
| Accuracy at night | > 0.80 | — | — |

## Still owed

- [ ] More labelled clips, including glasses and dusk (risk R1 — **start now**)
- [x] Baseline accuracy on real data: two people, see `lab11/README.md`
- [ ] **MobileNetV2 classifier comparison** (Labs 5–6). It ties with EAR at 49 in the
      decision matrix, which is exactly why the comparison must be measured rather
      than argued. EAR is cheap and explainable; the CNN is robust on glasses but
      costs memory and FPS. On an 8 GB Jetson that trade is the whole question.
- [ ] `ear_threshold` parameter study — is a fixed threshold viable across drivers,
      or is per-subject normalisation needed? (Lab 5) — the live demo's `[` / `]` keys
      give a quick first look.
- [ ] Failure analysis: glasses, reflections, squinting, side lighting (Lab 7)
