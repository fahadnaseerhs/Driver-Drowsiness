# SG-2 Lab 11: Eye State & Blink Analysis on real input

**Team** G2-D1, Driver Drowsiness Monitoring. **Sub-group** SG-2: Anss Ahmad (457506),
Abdul Sammi Khan (455712).

**Status:** the module, the menu program, three methods, speed and memory are done on real
video. **The final accuracy table still needs the prompted test clip** (one command, about
65 seconds, see [Record the test clip](#record-the-test-clip)).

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
| 1. MediaPipe Face Mesh + EAR (**primary**) | 1. Live camera |
| 2. MediaPipe learned blink score | 2. Recorded video |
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

Both were read by SG-4's `TemporalAnalyser` with 0 contract violations.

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
| Midterm video | own webcam recording | 30 s, 601 frames, 1280x720 | one person, indoor light, no glasses, head turn, leaves the frame | setting thresholds, speed, memory |
| Prompted test clip | own webcam, `record_clip.py` | about 64 s each | 10 prompted blinks, 3 long closures, head turn, looking down, smile | **final accuracy** |

The midterm video cannot be used for a fair accuracy figure. The demo had already drawn the
EAR method's eye outline and the red alert banner onto the saved frames. That is why
`record_clip.py` saves the raw camera picture and takes its labels from the on-screen prompts.
No algorithm influences those labels.

### Record the test clip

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

### Speed and memory (final)

Measured on the midterm video, 571 timed frames. Intel Core i9-10885H, 32 GB RAM, no GPU used.

| Method | Mean ms | Median ms | p95 ms | FPS | Memory added by the method | Process peak |
|---|---|---|---|---|---|---|
| MediaPipe Face Mesh + EAR | 7.9 | 7.6 | 9.8 | 127 | 92 MB | 206 MB |
| MediaPipe learned blink score | 21.1 | 20.7 | 34.9 | 47 | 106 MB | 221 MB |
| dlib 68 landmarks + EAR | 23.2 | 23.2 | 26.7 | 43 | 91 MB | 206 MB |

### Accuracy on the tuning video (not a fair test)

| Method | Precision | Recall | F1 | Accuracy | AUC |
|---|---|---|---|---|---|
| MediaPipe Face Mesh + EAR | 1.00 | 1.00 | **1.00** | 1.00 | 1.00 |
| MediaPipe learned blink score | 1.00 | 1.00 | **1.00** | 1.00 | 1.00 |
| dlib 68 landmarks + EAR | 0.77 | 0.66 | **0.71** | 0.84 | 0.93 |

Do not quote this table as the result. Thresholds were set on this same video, the EAR
drawing is on the frames, and unclear frames were left out. It does show one useful thing:
dlib is weaker even with its own threshold. Full table:
[`../results/lab11/tuning_clip/results.md`](../results/lab11/tuning_clip/results.md).

### Final accuracy

Not measured yet. It appears in `module_sg2/results/lab11/results.md` after the steps above.

### What each metric tells and hides

| Metric | Measures | Hides |
|---|---|---|
| Precision | of the frames called CLOSED, how many were | closures that were missed |
| Recall | of the really closed frames, how many were found | false alarms |
| F1 | balance of the two | which of the two is the problem |
| Accuracy | all correct frames | looks high even for a poor method, because eyes are mostly open |
| AUC | how well the signal separates open from closed at any threshold | whether the chosen threshold is good |
| Cued blinks found | events, not frames | natural blinks between the prompts |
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
| SG-1 file has no blink scores | not part of the V1 `FaceResult` | method 2 returns `no_eye_score` and says to use method 1 |

### Where the module is wrong (midterm video)

| Time | What happens | Why | What we would change |
|---|---|---|---|
| 11.7 s | A blink with the head turned is missed by methods 1 and 2. EAR is 0.59 although the eyelid is down | From the side the far eye shrinks to a few pixels and its EAR becomes far too large | use only the nearer eye when the head is turned (needs head pose from SG-1) |
| 13.6 to 14.0 s | Method 1 still gets landmarks while the driver is leaving the picture, and reports CLOSED at 14.0 s | Face Mesh keeps tracking for a moment, and SG-1 reports a constant confidence of 0.5 | a real confidence value from SG-1, or ignore faces that move too fast |
| 18.1 to 18.9 s | Methods 1 and 2 report closed eyes for most of this time while the driver sits back down with a hand in front of the face | motion blur, the eyes cannot be read | report UNKNOWN when the eye region is blurred |
| 22.4 to 22.55 s | Method 3 says OPEN during a long closure | dlib's eyelid points move very little when the eyes close | do not use dlib as the primary |

## Task 6: decision

**Primary: method 1, MediaPipe Face Mesh + EAR.**

- It is about 3 times faster than the other two on the same frames.
- SG-1 already computes these landmarks, so SG-2 adds only about 0.01 ms per frame.
- It works directly on SG-1's files. The other two need pixels or extra columns.
- The rule can be explained and checked by hand.

**Backup: method 2, the blink score.** It does not depend on the EAR rule. dlib is kept only
for comparison.

This choice rests on speed and fit. The accuracy part is provisional until the test clip is
scored. **We would switch to method 2** if it had a clearly higher F1 on the test clip, or
far fewer false closures when looking down or smiling, since 21 ms still fits a 33 ms frame
on this laptop.

**Jetson Orin Nano bottleneck: the face landmark network, not SG-2.** On the laptop it takes
almost all of the time. SG-1's on-device test (`embedded_sg6/JETSON_NOTES.md`) measured SG-2
to SG-5 together at 0.2 ms per frame. MediaPipe is not installed on the board yet, and its
speed there is unknown. Options if it is too slow: smaller input image, or a landmark model
through TensorRT on the GPU.

## Limits

- One person so far, indoors, no glasses, no night footage.
- One fixed EAR threshold. People with narrow eyes may need their own.
- Looking down lowers the EAR and can look like closed eyes. The test clip measures this.
- Nothing from SG-2 with real landmarks has been timed on the Jetson.

## Sources

Libraries, models and papers with links are listed in [`../README.md`](../README.md),
section "Open-source code".
