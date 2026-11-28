# SG-2 — Eye State & Blink: midterm evaluation

**Team:** G2-D1 (Driver Drowsiness Monitoring) · **Sub-group:** SG-2 · **Members:** Anss Ahmad, Abdul Sammi Khan
**Repo:** https://github.com/fahadnaseerhs/Driver-Drowsiness · branch `sg2/eye-threshold` (midterm package on `sg2-midterm`)

> This file keeps the landing README of the `sg2/eye-threshold` branch, the one shown at the
> midterm evaluation (sections 1–6, unchanged in substance). Section 7 adds what was demonstrated
> and the measured results.

## 1. What's the project
A driver drowsiness monitor: a camera watches the driver, the system reads the eyes and
mouth, decides if they're getting drowsy, and sounds an alarm. It runs on an NVIDIA Jetson
Orin Nano. Six pairs build it at once: each owns one stage, and they connect through a
fixed data format, so no one waits for anyone else.

## 2. What this module does
Decides whether the eyes are open or closed each frame, counts blinks, and times how long the
eyes stay shut, using the Eye Aspect Ratio (EAR) from the landmarks.

## 3. Algorithm
**Chosen (baseline): Eye Aspect Ratio (EAR) with a threshold.** Scored 49 in the decision
matrix (`documentation/algorithm_selection.md`).

- **What it does:** from the six eye landmarks, EAR = (‖p2−p6‖ + ‖p3−p5‖) / (2·‖p1−p4‖), the
  ratio of eye height to width. It drops sharply when the lid closes; below a threshold the eye
  is CLOSED. From that the module times closure duration and flags a blink only on a *short*
  closure, so a long microsleep is not mistaken for a blink.
- **Why this one:** it is arithmetic on points we already have: no model, near-zero memory
  (scored 5) and frame-rate cost (5), and fully explainable, which matters for a safety cue.
- **Compared against:** a MobileNetV2 open/closed classifier (also 49, a genuine tie) is planned
  for Labs 5–6. **Backup implemented for the midterm:** dlib HOG + 68-landmark predictor feeding
  the same EAR (`code/backup_dlib.py`, `--algo backup`).

## 4. How we did it
The baseline (EAR with a threshold plus hysteresis) runs on mock input with 0 contract
violations. A live webcam demo then ran SG-1's real Face Mesh detector into the SG-2 analyser,
and the threshold was tuned live (`[` / `]` keys) for glasses, head tilt and dim light.

## 5. How to run it
See [`code/README.md`](code/README.md) for the full commands. The short version:

```bash
cd module_sg2/midterm/code
pip install -r requirements.txt
python demo.py --source 0
```

Team self-check before pushing (from the repo root): `ruff check .`, `pytest -q`,
`python integration/run_pipeline.py --source mock --check-scenario`.

## 6. Other project notes
Reads `FaceResult`, outputs `EyeResult` (EAR, open/closed, blink, closure time). SG-4 reads it.
Built against `interfaces/mock/mock_face.json`. Edit only `module_sg2/`.

---

## 7. What was demonstrated

### Pipeline

```
webcam / clip (BGR 1280x720)
   └─► SG-1 FaceLandmarkDetector  (MediaPipe Face Mesh, 468 pts → iBUG-68)      [primary]
       or DlibLandmarkDetector     (dlib HOG + 68-pt shape predictor)            [backup]
          └─► FaceResult: face box, 68 landmarks, eye ROIs, confidence
               └─► SG-2 EyeStateAnalyser: EAR per eye → hysteresis threshold → OPEN/CLOSED
                    → blink (0.06–0.50 s closure) vs closure timer
                       └─► EyeResult  ──►  SG-4 PERCLOS window  ──►  SG-5 OK / WARN / ALERT
```

### Inputs / outputs

| | |
|---|---|
| **Input** | `FaceResult` from SG-1: landmarks `36–41` (driver's right eye), `42–47` (left eye), full-frame pixels |
| **Output** | `EyeResult` per frame (below), plus the on-screen HUD: eye landmarks, EAR, OPEN/CLOSED, blink count and blinks/min, closure timer, EAR graph, FPS, algorithm name |

### Interface other subgroups consume (`interfaces.contracts.EyeResult`)

| Field | Type / units | Meaning |
|---|---|---|
| `frame_id`, `timestamp` | int, s | copied from the frame |
| `valid`, `reason` | bool, str | `False` + reason (e.g. `no_face`) when no usable eyes |
| `ear_left`, `ear_right`, `ear` | float ratio | per-eye EAR and their mean (`None` if degenerate) |
| `eye_state` | `OPEN` / `CLOSED` / `UNKNOWN` | thresholded at 0.21 ± 0.02 hysteresis |
| `blink_event` | bool | `True` on the frame a 0.06–0.50 s closure ends |
| `closure_duration_s` | s | continuous closure so far; reset to 0 when the face is lost |
| `confidence` | [0, 1] | detector confidence, ×0.6 if only one eye usable |

### Results

| Check | Result |
|---|---|
| Mock replay (`mock_face.json`, 300 frames) | 270/300 valid (30 = scripted no-face gap), 5 blinks, 1.8 s closure detected, **0 contract violations** |
| SG-2 EAR stage latency | **0.012 ms/frame** mean (pure Python) |
| Unit tests | 19/19 SG-2 tests pass (`module_sg2/tests`); whole repo 113 passed, 1 skipped |
| Live end-to-end latency / FPS, primary vs backup | see [`latency.md`](latency.md) |
| Live demo video | [`demo_video.mp4`](demo_video.mp4) (recording instructions: [`RECORD_DEMO.md`](RECORD_DEMO.md)) |
| Accuracy on labelled real clips | **not measured yet**: needs labelled clips with glasses and dim light (risk R1) |
