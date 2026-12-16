# SG3 V1 Interface - Yawn / Facial-Cue Analysis
Status: DRAFT. Confirm with SG1 (input) and SG4 (output), then record the date and names in the log below.

## Input (from SG1): one row per video frame
`data/sample_sequence/sample_input.csv` (a real yawning clip from YawDD) - columns:

| column | meaning |
|---|---|
| frame_id, timestamp | frame number, seconds from start |
| mar | inner-lip opening / inner mouth width (the original MAR) |
| outer_open | outer-lip opening / face height  **(used by Config B)** |
| inner_open | inner-lip opening / face height |
| chin_nose | nose-to-chin distance / inter-eye distance |
| mouth_w | outer mouth width / inter-eye distance |
| lipchin3d | lower-lip-to-chin distance / inter-eye distance (uses MediaPipe depth; experimental, not used) |
| face_detected | 1 if a face was found, else 0 (measures are NaN) |

All measures are ratios, so camera distance cancels. IMPORTANT: the landmarks must come from MediaPipe Face Mesh with `refine_landmarks=True` (`src/landmarker.py`); the thresholds were tuned for that mesh and do not transfer to the default one. They are computed by `src/features.py` from MediaPipe Face Mesh
landmarks (468 points: 0, 2, 10, 13, 14, 17, 33, 61, 78, 152, 234, 263, 291, 308, 454).
If SG1 supplies landmarks instead of a CSV, call `features.frame_features(landmarks)` per frame.

## Output (to SG4): one row per frame - `data/sample_sequence/expected_output_B.csv`
| column | meaning |
|---|---|
| frame_id, timestamp | as input |
| yawn_cue | 1 while the yawn rule is satisfied, else 0. A frame-level CUE, not a drowsiness decision |
| confidence | B: heuristic 0.5-1.0 that grows with how far the score is above the threshold (NOT a calibrated probability). C: classifier probability |

Produce it with `python tools/predict_frames.py <input.csv> <output.csv> --config B` (or A / C).
Lost-face frames (NaN) are treated as "mouth not open" by B and as "repeat the last value" by C.

## Agreement log
| Date | Agreed with | What was agreed |
|---|---|---|
| ____ | SG1: ____ | input columns / frame rate / landmark source |
| ____ | SG4: ____ | output columns / how long a cue must last |
