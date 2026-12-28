# SG-2 Lab 11: Eye State & Blink Analysis on real input

**Team** G2-D1, Driver Drowsiness Monitoring. **Sub-group** SG-2: Anss Ahmad (457506),
Abdul Sammi Khan (455712).

**Status:** done on real video, with two people and three methods. On the test clips the
learned blink score (method 2) was the most accurate, with a frame F1 of **0.99** against
**0.92** for EAR. Not covered yet: glasses, night, and the Jetson.

## Purpose

For every frame, decide whether the driver's eyes are open or closed, count blinks, and time
how long the eyes stay closed. Input comes from SG-1, output goes to SG-4.

## Setup

Windows, Python 3.10 to 3.12, from the repository root:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r module_sg2\lab11\requirements.txt
```

Two model files download by themselves the first time they are needed: 3.7 MB for method 2,
about 60 MB for method 3. They are not stored in the repository.

## Run

```powershell
.venv\Scripts\python.exe module_sg2\lab11\app.py
```

It asks two questions:

| Which algorithm? | Which input? |
|---|---|
| 1. MediaPipe Face Mesh + EAR (**backup**, and for SG-1 files) | 1. Live camera |
| 2. MediaPipe learned blink score (**primary**) | 2. Recorded video |
| 3. dlib 68 landmarks + EAR | 3. CSV / JSON landmark file from SG-1 |

The same without questions:

```powershell
.venv\Scripts\python.exe module_sg2\lab11\app.py --algo 1 --input live
.venv\Scripts\python.exe module_sg2\lab11\app.py --algo 2 --input video --path module_sg2\midterm\demo_video.mp4
.venv\Scripts\python.exe module_sg2\lab11\app.py --algo 1 --input file --path module_sg2\lab11\sample_landmarks.csv
```

| Algorithm | Camera / video | Landmark file |
|---|---|---|
| 1 EAR | yes | yes |
| 2 Blink score | yes | only if the file has `blink_left`, `blink_right` columns |
| 3 dlib | yes | no, it has to find its own landmarks in the pixels |

Window keys: `q` quit, `r` reset counters, `[` `]` threshold, `m` mirror.

## Demo videos

| Video | What it shows | Watch for |
|---|---|---|
| [`compare_ear_vs_blink_score.mp4`](demo/compare_ear_vs_blink_score.mp4) | EAR (left) and the blink score (right) on the same clip | 0:47: during a smile EAR raises a false alert, the blink score stays OPEN |
| [`drowsiness_demo_blink_score.mp4`](demo/drowsiness_demo_blink_score.mp4) | the primary method, the blink score, on the other clip | 0:22 and 0:58: alert after the eyes have been closed for 1.5 s |

Both are 64 s. They were made from the two test clips with the drawing code of `app.py`. The
methods ran on the original frames. Afterwards the background was blurred, because other people
are visible in it, and the alert banner was moved down so that it does not cover the eyes. The
red alert is SG-2's own demo alert. The team's decision is made by SG-4 and SG-5.

## Input and output

**Input from SG-1.** Either frames passed through SG-1's `FaceLandmarkDetector`, or a file:

- `.json` written by SG-1: `python module_sg1/run.py --source 0 --dump face.json`
- `.csv` with `frame_id, timestamp, valid, reason, confidence, x0, y0 ... x67, y67`

**Output to SG-4.** One `interfaces.contracts.EyeResult` per frame, as JSON and CSV, in
`module_sg2/results/lab11/runs/`. A real frame with closed eyes from the midterm video:

```json
{
  "frame_id": 115,
  "timestamp": 5.75,
  "valid": true,
  "reason": "",
  "ear_left": 0.0458,
  "ear_right": 0.0829,
  "ear": 0.0643,
  "eye_state": "CLOSED",
  "blink_event": false,
  "closure_duration_s": 0.85,
  "confidence": 0.5
}
```

Committed real output that SG-4 can use now, in `module_sg2/results/lab11/for_sg4/`:

| File | Content |
|---|---|
| `midterm_video_eye.json` / `.csv` | 601 frames, 30 s: blinks, three long closures, head turn, 81 frames without a face |
| `live_webcam_eye.json` / `.csv` | 362 live webcam frames, 12 s, eyes open throughout |
| `anss_test_clip_eye.json` / `.csv` | 1920 frames, 64 s, method 2: blinks, long closures, head turn, looking down, smile |
| `sammi_test_clip_eye.json` / `.csv` | the same actions, second person |

All were read by SG-4's `TemporalAnalyser` with 0 contract violations.

**Bad input.** Nothing raises. Every case returns `valid=False`, `eye_state=UNKNOWN`,
`closure_duration_s=0` and a reason, so a missing face is never reported as closed eyes.
Output of `app.py --bad-input`:

| Input | `reason` |
|---|---|
| no image | `no_image` |
| empty array, or a grey image | `bad_image_shape` |
| wrong number type | `bad_image_dtype` |
| black frame, shutter closed | `no_face` |
| landmarks all on one point | `degenerate_eye_landmarks` |
| text, NaN or missing value in a CSV row | `malformed_row` |

A file that is not a landmark file is refused with a message naming the missing columns.

## Task 1: test data

| Data | Source | Size | Conditions | Used for |
|---|---|---|---|---|
| Midterm video | own webcam recording | 30 s, 601 frames, 1280x720 | one person, indoor light, no glasses, head turn, leaves the frame | setting thresholds |
| Prompted test clips | own webcam, `record_clip.py` | 2 x 64 s, 3840 frames, 1280x720 at 30 FPS | two people, indoor light, no glasses, other people in the background; blinks, long closures, head turn, looking down, smile | **final accuracy, speed, memory** |

The midterm video cannot be used for a fair accuracy figure. The demo had already drawn the
EAR method's eye outline and the red alert banner onto the saved frames. That is why
`record_clip.py` saves the raw camera picture.

**Labels.** The first plan was to use the on-screen prompt times as labels. Checking the video
showed that this was wrong: both people reacted late several times (up to about 2.7 s) and
sometimes opened their eyes early. The labels were therefore corrected from what the eyes
really did, using plain close-ups every 0.1 s with no algorithm output on them
(`label_sheets.py`). 0.1 s around each change and the unclear frames are not scored.

- The correction was made after a first scoring run. No threshold was changed because of it.
- Both label sets are kept in the manifests (`sg2` and `sg2_visual`), and scores for both are
  in the results. The order of the methods is the same with either.
- The corrected labels have been through one pass only. A second person should still check them.

### Record another test clip

```powershell
.venv\Scripts\python.exe module_sg2\lab11\record_clip.py --subject anss
.venv\Scripts\python.exe module_sg2\lab11\record_clip.py --subject sammi
.venv\Scripts\python.exe module_sg2\lab11\evaluate.py
```

Optional extra conditions: `--tag glasses`, `--tag dim`. The last command writes
`module_sg2/results/lab11/results.md`. Videos stay on the laptop (`datasets/clips/` is
git-ignored). Only the labels and results are committed.

## Task 3: methods compared

| | 1. EAR | 2. Blink score | 3. dlib + EAR |
|---|---|---|---|
| Landmarks | MediaPipe Face Mesh (SG-1) | MediaPipe Face Landmarker | dlib HOG + 68 points |
| Decision | eyelid distance / eye width | small neural network, score 0 to 1 | eyelid distance / eye width |
| Closed when | EAR below 0.21 ± 0.02 | score above 0.35 ± 0.05 | EAR below 0.29 ± 0.02 |

Methods 1 and 2 decide in different ways. Methods 1 and 3 use the same rule on different
landmarks. All three share one blink and closure timer, so only the method differs. The
thresholds for 2 and 3 were set on the midterm video. The EAR threshold was already 0.21.

## Task 4: results

All numbers: [`../results/lab11/results.md`](../results/lab11/results.md). Thresholds were fixed
before the test clips were recorded.

### Accuracy per frame (test clips, CLOSED is the positive class)

| Method | Precision | Recall | F1 | Accuracy | AUC (worst clip) | F1 Anss / Sammi |
|---|---|---|---|---|---|---|
| 1. Face Mesh + EAR | 0.85 | 1.00 | **0.92** | 0.97 | 1.00 | 0.94 / 0.91 |
| 2. Blink score | 0.99 | 1.00 | **0.99** | 1.00 | 1.00 | 0.99 / 1.00 |
| 3. dlib + EAR | 0.38 | 1.00 | **0.56** | 0.70 | 1.00 | 0.66 / 0.50 |

Values are rounded: method 1 missed 2 closed frames of 677 and method 2 missed 1.
Scored against the uncorrected prompt times, F1 is 0.72, 0.76 and 0.50.

### Blinks and long closures (test clips)

| Method | Blinks found | False blinks | Long closures (1 s or more) found | False long closures |
|---|---|---|---|---|
| 1. Face Mesh + EAR | 22 of 24 | 0 | 6 of 6 | 1 |
| 2. Blink score | 24 of 24 | 0 | 6 of 6 | 0 |
| 3. dlib + EAR | 10 of 24 | 5 | 6 of 6 | 8 |

### Open eyes wrongly called CLOSED

| Method | Facing the camera | Head turned | Looking down | Smiling |
|---|---|---|---|---|
| 1. Face Mesh + EAR | 1 % | 1 % | **18 %** | **41 %** |
| 2. Blink score | 0 % | 1 % | 0 % | 0 % |
| 3. dlib + EAR | 31 % | 23 % | 100 % | 100 % |

### Why EAR lost: mostly its threshold

Near EAR 0.17 instead of 0.21, method 1 would also reach about 0.99 on these clips, and dlib
would reach 0.95 near 0.17 instead of 0.29. So the landmarks do separate open from closed. The
fixed thresholds did not carry over to new recordings. The blink score stayed at 0.99 or above
for every limit from 0.45 to 0.65, so it depends much less on careful tuning.

We did **not** change a threshold after seeing this. Choosing it on the test clips would make
the test unfair. Testing 0.17 needs a new recording.

### Speed and memory

Measured on the test clips, 3780 timed frames. Intel Core i9-10885H, 32 GB RAM, no GPU used.

| Method | Mean ms | Median ms | p95 ms | FPS | Memory added by the method | Process peak |
|---|---|---|---|---|---|---|
| 1. Face Mesh + EAR | 7.6 | 7.6 | 8.7 | 131 | 91 MB | 206 MB |
| 2. Blink score | 19.4 | 18.4 | 26.2 | 52 | 104 MB | 220 MB |
| 3. dlib + EAR | 25.2 | 24.8 | 28.9 | 40 | 93 MB | 208 MB |

### Accuracy on the tuning video (not a fair test)

| Method | Precision | Recall | F1 | Accuracy | AUC |
|---|---|---|---|---|---|
| MediaPipe Face Mesh + EAR | 1.00 | 1.00 | **1.00** | 1.00 | 1.00 |
| MediaPipe learned blink score | 1.00 | 1.00 | **1.00** | 1.00 | 1.00 |
| dlib 68 landmarks + EAR | 0.77 | 0.66 | **0.71** | 0.84 | 0.93 |

Do not quote this table as the result. Thresholds were set on this same video, the EAR
drawing is on the frames, and unclear frames were left out. Full table:
[`../results/lab11/tuning_clip/results.md`](../results/lab11/tuning_clip/results.md).

### What each metric tells and hides

| Metric | Measures | Hides |
|---|---|---|
| Precision | of the frames called CLOSED, how many were | closures that were missed |
| Recall | of the really closed frames, how many were found | false alarms |
| F1 | balance of the two | which of the two is the problem |
| Accuracy | all correct frames | looks high even for a poor method, because eyes are mostly open |
| AUC | how well the signal separates open from closed at any threshold | whether the chosen threshold is good |
| Blinks and long closures found | events, not frames | how exact their start and end are |
| Mean latency | average cost per frame | slow frames, so p95 is listed too |
| FPS | 1000 / mean latency | camera limit of 30 FPS and the speed on the Jetson |
| Memory | extra RAM for the method | GPU memory, which is not used here |

## Task 5: errors

### Technical errors

| Problem | Cause | Fix |
|---|---|---|
| `mediapipe has no attribute 'solutions'` | Python newer than 3.12 | Python 3.11 and `mediapipe==0.10.14` |
| Two OpenCV packages installed | MediaPipe pulls in `opencv-contrib-python` as well | pin only `opencv-contrib-python` |
| Webcam frames were black | privacy shutter closed | the recorder checks brightness and refuses a black clip |
| Midterm video unusable for a fair comparison | overlay saved into the frames | `record_clip.py` saves raw frames |
| dlib never reported CLOSED (0 blinks in 30 s) | it used MediaPipe's threshold of 0.21 | own threshold 0.29 in the Lab 11 program, set on the tuning video. The midterm demo (`--algo backup`) still has 0.21 |
| Method 2 could not open its model after method 1 had run in the same program | MediaPipe on Windows puts its own folder in front of the file path | the model is read by us and passed as bytes |
| Prompt times were wrong as labels | people reacted late | labels corrected from the video, see Task 1 |
| SG-1 file has no blink scores | not part of the V1 `FaceResult` | method 2 returns `no_eye_score` and says to use method 1 |

### Where the module is wrong (test clips)

| Clip, time | What happens | Why | What we would change |
|---|---|---|---|
| Sammi, 45.8 to 48.2 s | Method 1 reports CLOSED for 2.4 s while the driver smiles. This is the false long closure | A smile pushes the lower lid up. EAR drops to 0.19, under the 0.21 limit, although the pupils are visible | use method 2, or test a lower EAR limit on new clips |
| Anss, 41.1 to 42.0 s | Method 1 reports CLOSED while the driver looks down | The upper lid follows the gaze, EAR drops to 0.21 | use method 2, or combine with head pitch from SG-1 |
| Sammi, 2.6 to 8.3 s | Method 3 reports CLOSED for 5.6 s with open eyes facing the camera | Sammi's open eyes give a dlib EAR of about 0.27, under the limit of 0.29 that was set on the midterm video | one fixed limit per landmark model is not enough, calibrate per driver |
| Both, smiling | Method 3 is wrong on every frame | same two reasons together | do not use dlib here |

Method 2 had no error lasting 3 frames or longer on these clips. Its remaining errors are
7 open frames called CLOSED (4 facing the camera, 3 with the head turned) and 1 closed frame
called OPEN.

### Where the module is wrong (midterm video)

| Time | What happens | Why | What we would change |
|---|---|---|---|
| 11.7 s | A blink with the head turned is missed by methods 1 and 2. EAR is 0.59 although the eyelid is down | From the side the far eye shrinks to a few pixels and its EAR becomes far too large | use only the nearer eye when the head is turned (needs head pose from SG-1) |
| 13.6 to 14.0 s | Method 1 still gets landmarks while the driver is leaving the picture, and reports CLOSED at 14.0 s | Face Mesh keeps tracking for a moment, and SG-1 reports a constant confidence of 0.5 | a real confidence value from SG-1, or ignore faces that move too fast |
| 18.1 to 18.9 s | Methods 1 and 2 report closed eyes for most of this time while the driver sits back down with a hand in front of the face | motion blur, the eyes cannot be read | report UNKNOWN when the eye region is blurred |
| 22.4 to 22.55 s | Method 3 says OPEN during a long closure | dlib's eyelid points move very little when the eyes close | do not use dlib as the primary |

## Task 6: decision

**Primary: method 2, the learned blink score.** Before the test we wrote down that we would
switch to it if it had a clearly higher F1, or far fewer false closures when looking down or
smiling. Both happened:

- F1 0.99 against 0.92, and all 24 blinks found against 22.
- No false closures when looking down or smiling, against 18 % and 41 %. A false long closure
  would set off an alarm for a driver who is awake.
- It depends less on the exact threshold.
- It is 2.6 times slower, but 19.4 ms still fits the 33 ms between frames on this laptop.

**Backup: method 1, EAR.** It is the fastest, it can be checked by hand, and it is the only one
that works on SG-1's current landmark files. dlib is kept only for comparison.

**What this means for the full pipeline.** SG-1's `FaceResult` carries no blink score, so the
integrated system still uses EAR today. To use method 2 there without running two face
networks, SG-1 would have to use MediaPipe Face Landmarker and pass on the two scores. That is
a change to the shared contract, so it needs the whole team's agreement.

**Jetson Orin Nano bottleneck: the face landmark network, not SG-2.** On the laptop it takes
almost all of the time. SG-1's on-device test (`embedded_sg6/JETSON_NOTES.md`) measured SG-2
to SG-5 together at 0.2 ms per frame. MediaPipe is not installed on the board yet, and its
speed there is unknown, for method 1 and method 2 alike. Options if it is too slow: smaller input image, or a landmark model
through TensorRT on the GPU.

## Limits

- Two people, 128 s in total, one room, no glasses, no night footage. The differences between
  methods are clear, but the exact percentages would move with more people.
- The thresholds come from the midterm video, which shows one person. Anyone who is in both that
  video and a test clip is not fully new to the module.
- The smile and looking-down figures come from a few seconds per person.
- The corrected labels still need a check by a second person.
- One fixed EAR threshold does not suit everyone.
- Nothing from SG-2 with real landmarks has been timed on the Jetson.

## Sources

Libraries, models and papers with links are listed in [`../README.md`](../README.md),
section "Open-source code".
