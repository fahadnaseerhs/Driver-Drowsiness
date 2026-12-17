# SG-2 latency / FPS: primary vs backup

Measured 2026-11-28 with `code/benchmark.py`. Raw numbers: [`latency_results.json`](latency_results.json).

## Results (per frame, end-to-end landmarks + EAR, CPU only)

| Algorithm | Mean (ms) | Median (ms) | p95 (ms) | FPS (1000/mean) | Face found |
|---|---|---|---|---|---|
| **Primary**: MediaPipe Face Mesh + EAR | **5.70** | 5.64 | 6.30 | **175.4** | 100 % |
| **Backup**: dlib HOG + 68-landmark predictor + EAR | 23.79 | 23.23 | 25.35 | 42.0 | 100 % |

Split by stage (mean):

| Algorithm | Landmarks | EAR + eye state (SG-2 analyser) |
|---|---|---|
| Primary | 5.68 ms (SG-1 Face Mesh) | 0.022 ms |
| Backup | 23.78 ms (dlib HOG detect on ½-scale + 68-pt predictor) | 0.019 ms |

**Takeaways**

- SG-2's own stage (EAR + hysteresis + blink/closure timing) costs **~0.02 ms/frame**. Nearly
  all of the latency is the landmark detector.
- The primary is about **4× faster** than the backup on the same frames, because Face Mesh
  tracks between frames while dlib runs a full HOG search on every frame.
- Both are well above the 30 FPS camera rate on this laptop CPU, so in the live demo the frame
  rate is set by the webcam (it delivered about 28 FPS here), not by the algorithm.

## Hardware and settings

| | |
|---|---|
| Machine | HP ZBook Fury 15 G7 Mobile Workstation |
| CPU | Intel Core i9-10885H @ 2.40 GHz, 8 cores / 16 threads |
| RAM | 32 GB |
| GPU | NVIDIA Quadro RTX 3000 present, **not used**: both algorithms run on the CPU (MediaPipe Python CPU build, dlib-bin CPU wheel) |
| OS | Windows 11 Pro 10.0.26200 (Python's `platform` reports it as "Windows 10") |
| Python / libs | Python 3.11.9 · mediapipe 0.10.14 · opencv-contrib-python 4.11.0.86 · numpy 1.26.4 · dlib 19.24.6 |
| Resolution | 1280×720 BGR (the contract's target resolution) |
| Frames | 330 captured; first 30 per algorithm = untimed warm-up; **300 timed** |
| Input | `code/sample.mp4` (committed, 1.6 MB): a 1280×720, 30 FPS clip of a single frontal face with slow head drift and zoom, built from dlib's public example image `examples/faces/2009_004587.jpg`. The webcam returned black frames at benchmark time (privacy shutter / no one in front), so a fixed clip was used; it also makes the run reproducible. |

## Exact command

From `module_sg2/midterm/code/` with the venv active:

```bash
python benchmark.py --source sample.mp4 --frames 300 --warmup 30 --out ../latency_results.json
```

Live webcam instead (the same numbers come out with a face in view):

```bash
python benchmark.py --source 0 --frames 300 --warmup 30
```

Frames are read into memory first and replayed through each algorithm, so both see identical
pixels and camera I/O is not counted.

## Shared with other subgroups

**Interface (SG-2 → SG-4):** one `interfaces.contracts.EyeResult` per frame:

```json
{
  "frame_id": 412, "timestamp": 13.733, "valid": true, "reason": "",
  "ear_left": 0.287, "ear_right": 0.301, "ear": 0.294,
  "eye_state": "OPEN", "blink_event": false,
  "closure_duration_s": 0.0, "confidence": 0.5
}
```

- `eye_state` ∈ `OPEN` / `CLOSED` / `UNKNOWN`; threshold 0.21 with ±0.02 hysteresis.
- `blink_event` is `true` only on the frame a 0.06–0.50 s closure ends. Longer closures show up
  in `closure_duration_s`, which SG-4 should use for PERCLOS and microsleep detection.
- When the face is lost: `valid=false`, `reason` is passed on from SG-1, and
  `closure_duration_s` resets to 0. A lost face is never reported as closed eyes.

**Latency budget for integration / Jetson Orin Nano:**

| Stage | Laptop CPU (measured) | Budget per frame at 30 FPS on Jetson |
|---|---|---|
| SG-1 landmarks (Face Mesh) | 5.7 ms | ≤ 20 ms |
| **SG-2 EAR + eye state** | **0.02 ms** | **≤ 1 ms** |
| SG-3 … SG-5 | n/a | rest of the 33 ms frame |

SG-2 adds effectively nothing to the frame budget, so SG-4/SG-5 can assume EyeResult arrives
in the same frame as FaceResult. Jetson numbers are **not measured yet**: there is no SG-6
pair or Jetson environment for G2-D1 (risk R10). Expect Face Mesh on the Orin Nano CPU to be
roughly 3–5× slower than this i9; the GPU/TFLite delegate is the fallback if it misses 20 ms.
The dlib backup (~24 ms here) would likely miss 30 FPS on the Jetson CPU, which is one more
reason it stays the backup.
