# SG-2 midterm code: eye-state demo, backup algorithm, benchmark

| File | What it is |
|---|---|
| `demo.py` | Live demo: webcam or clip → landmarks → EAR → OPEN/CLOSED, with HUD and `--record` |
| `backup_dlib.py` | Backup landmark source: dlib HOG face detector + 68-point shape predictor |
| `benchmark.py` | Latency/FPS benchmark, primary vs backup on the same frames |
| `requirements.txt` | Pinned, tested versions |
| `sample.mp4` | 13 s 1280×720 test clip (one frontal face), built from dlib's public example image `examples/faces/2009_004587.jpg` |

The code reuses the module's real, unchanged pieces: SG-1's `FaceLandmarkDetector`,
SG-2's `EyeStateAnalyser` (`module_sg2/src/eye_state.py`), and the HUD from
`module_sg2/live_demo.py`. **Run it from a clone of the repo**, because it imports
`interfaces/`, `common/` and `module_sg1/` from the repo root.

## How to run

**Windows PowerShell.** Use Python **3.10–3.12**: `mediapipe==0.10.14` has no wheels for 3.13+.

```powershell
git clone https://github.com/fahadnaseerhs/Driver-Drowsiness.git
cd Driver-Drowsiness
git switch sg2-midterm
cd module_sg2\midterm\code
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS / Jetson (x86 dev):** `python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`

Then:

```bash
python demo.py --source 0                     # webcam, primary (MediaPipe Face Mesh + EAR)
python demo.py --source sample.mp4            # a video file
python demo.py --source 0 --algo backup       # backup (dlib 68-landmark EAR)
python demo.py --source 0 --record            # record 30 s to ../demo_video.mp4, auto-stops
python demo.py --source 0 --record --duration 20 --algo backup
python benchmark.py --source 0 --frames 300   # latency/FPS of both algorithms
```

The first `--algo backup` run downloads dlib's `shape_predictor_68_face_landmarks.dat`
(~60 MB compressed, ~95 MB on disk) into `code/models/`. It is git-ignored and not in the zip.
Manual download: http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2, unzip it to
`code/models/`.

### Keys in the window
`q` / `Esc` quit · `r` reset counters · `[` / `]` EAR threshold −/+ 0.01 · `m` mirror

### All flags

| Flag | Default | Meaning |
|---|---|---|
| `--source` | `0` | camera index or video file |
| `--algo` | `primary` | `primary` = MediaPipe Face Mesh + EAR, `backup` = dlib + EAR |
| `--record [PATH]` | off (`../demo_video.mp4` when given alone) | save the annotated video (mp4v) |
| `--duration` | `30` | with `--record`: auto-stop after this many seconds |
| `--record-fps` | `20` | output video frame rate |
| `--alert-s` | `1.5` | demo alarm: continuous closure seconds |
| `--width` / `--height` | `1280` / `720` | requested camera resolution |
| `--no-mirror`, `--no-sound`, `--headless`, `--max-frames N` | | display / test options |

## Output

On screen: eye outlines and the three EAR distances, EAR (each eye + mean), a big
OPEN/CLOSED label, blink count and blinks/min, closure timer, EAR graph, FPS, the algorithm
name, and a red DROWSINESS ALERT after 1.5 s of closure. On exit the demo prints frames,
blinks, mean latency and contract violations. Every frame produces an
`interfaces.contracts.EyeResult`, the same object SG-4 consumes (see
`../README_mid_evaluation.md` §7).

## Troubleshooting

| Error | Fix |
|---|---|
| `module 'mediapipe' has no attribute 'solutions'` | Wrong Python (use 3.10–3.12) or a newer mediapipe: `pip install mediapipe==0.10.14` |
| `cannot open camera '0'` | Close Teams/Zoom/Camera, try `--source 1`, check Windows camera privacy settings |
| `ModuleNotFoundError: interfaces` | You are not inside the repo clone; run from `module_sg2/midterm/code` of a full clone |
