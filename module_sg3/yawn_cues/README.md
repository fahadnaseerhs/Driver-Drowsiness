# SG3 - Yawn & Facial-Cue Analysis (Driver Drowsiness, Stream B)
CS-477 SEECS CV Face-Off 2026. Turns face-landmark measurements into a per-frame **yawn cue** for SG4.

## Result (real data: 30 YawDD videos, 10 people, 10 yawns, leave-one-person-out)
| Config | Yawns caught | False alarms | F1 | Delay |
|---|---|---|---|---|
| A  baseline MAR > 0.6 for 1.5 s | 4/10 | 0 | 0.57 | 1.6 s |
| **B (primary)** outer-lip opening/face height > 0.18 for 1.5 s | 9/10 | 0 | 0.95 | 1.6 s |
| **C (backup)** logistic regression on 1.5 s windows | 10/10 | 3 | 0.87 | 1.3 s |

Details, weaknesses and honesty notes: `docs/DECISION.md`. Plots: `results/traces_B_C.png`. Failures: `results/failure_cases.csv`.
Landmarks use MediaPipe's refined mesh (`src/landmarker.py`): it keeps the lower-lip dots on the lower lip when the mouth is wide open. The thresholds only fit that mesh.

## Setup (Python 3.11)
```
pip install -r requirements.txt
```
## Run
```
# 1) LIVE webcam: dots on the lips, YAWN / no yawn label, score, trace; alerts also print in the terminal
python tools/demo.py --camera 0 --config B          (or --config C;  add --mirror for a selfie view)

# 2) GIVE IT A VIDEO, GET A VIDEO BACK (dots + label + score + trace) + per-frame CSV + terminal report
python tools/analyze_video.py videos/clip.mp4 --config B       (or C, or BC to run both)
#    -> results_videos/clip_configB_result.mp4, results_videos/clip_configB_result.csv

# 3) WATCH a video with the same display      python tools/demo.py --video videos/clip.mp4 --config C
# 4) reproduce every number above             python src/run_real_eval.py          (about 1-2 min)
# 5) camera / MediaPipe / your own mouth values   python tools/test_frontend.py
# 6) per-frame file for SG4 from a feature CSV    python tools/predict_frames.py data/sample_sequence/sample_input.csv out.csv --config B
```
Terminal report (printed by 1, 2 and 3), e.g.:
```
B tuned rule: outer-lip opening/face height > T for P s (see configs/config_b.json)
Video: 2-MaleGlasses-Yawning.avi  (429 frames, 14.3 s, face found in 100% of frames)
RESULT: 2 yawn alert(s)
  alert at 4.9 s, cue stays on until 7.1 s (2.2 s), peak confidence 0.81
```
On screen: green dots on the outer and inner lip landmarks (red during a yawn alert), a yellow line for the measured lip opening, white points for the face-height reference.
If the dots are not on the mouth (head turned, mouth very wide), the measurement is unreliable - that is the main failure mode (see docs/DECISION.md).

## Use your own recordings
1. `python tools/extract_landmarks.py videos/ data/features/` (one feature CSV per video)
2. Add a row per video to `data/labels.csv` (columns: clip_id, file, subject, kind, label, yawn_start, yawn_end, condition; `subject` = one ID per real person).
3. Check labels with `python tools/contact_sheet.py video.avi sheet.jpg`, then rerun `python src/run_real_eval.py`.
It rewrites `configs/config_b.json`, `configs/config_c.json` and `models/yawn_window_clf.json`.

## Files
- `src/features.py` per-frame measures from landmarks | `src/detectors.py` streaming detectors (live) | `src/runtime.py` loads the configs
- `src/event_eval.py`, `src/window_clf.py`, `src/run_real_eval.py` evaluation and Config C | `tools/` extractor, demo, SG4 output, label checker
- `data/` feature CSVs + `labels.csv` (no raw videos: YawDD terms) | `docs/INTERFACE.md`, `docs/DECISION.md`

## Method
B: score = outer-lip opening / face height, median-smoothed over 9 frames; a yawn cue starts when it stays above T for P seconds. T = 0.18 and P = 1.5 s were tuned on the data (P >= 0.5 s enforced so a single loud syllable cannot trigger it; P = 0.5-1.5 s all gave 9/10 with 0 false alarms, see docs/DECISION.md).
C: every 0.25 s, 18 features (mean/max/std of five measures, fraction and longest run of open mouth, open/close count) from the last 1.5 s go to a logistic regression; alert after 4 positive windows in a row. Weights are stored as JSON (`models/yawn_window_clf.json`).

## Live use
A, B and C all run live (`--config A|B|C`). The webcam image is NOT mirrored by default because the settings were tuned on un-mirrored video (`--mirror` is a display option that can change results slightly). The live detectors are time-based: they give the same alerts at 30 fps and still work if a webcam delivers 15-20 fps (checked by simulation on the 30 videos). Config C needs about 1 s of video before its first decision and alerts about 1.1 s after a yawn starts.

## Limitations
10 people and 10 yawns only; no laughing/singing/hand-over-mouth data; B misses the yawn where the lower-lip landmarks collapse (person 3); C had 3 false alarms in one talking video; labels from one annotator (the AI) and should be re-checked; desktop speed only (Jetson not measured); the webcam path was verified on recorded video, not on a physical webcam.
Data: YawDD (Abdelhalim et al., IEEE DataPort) - cite it; do not upload the videos.
