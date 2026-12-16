"""LIVE demo: webcam or video, with dots on the lips, the YAWN / no yawn label, score, trace, and a terminal report.
  python tools/demo.py --camera 0 --config B          live webcam (alerts also print in the terminal as they happen)
  python tools/demo.py --camera 0 --config C
  python tools/demo.py --video clip.mp4 --config B    watch a video file with the same display
  python tools/demo.py --csv data/sample_sequence/sample_input.csv --config B    replay saved measures (no dots: no video)
Options: --save out.mp4 (also writes out.csv)   --no-window   --mirror (camera selfie view)   Press q (or Esc) in the window to stop; the report prints in the terminal."""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline import run_camera, run_video, run_csv

ap = argparse.ArgumentParser(); g = ap.add_mutually_exclusive_group(required=True)
g.add_argument("--camera", type=int); g.add_argument("--video"); g.add_argument("--csv")
ap.add_argument("--config", default="B", choices=["A", "B", "C"]); ap.add_argument("--save"); ap.add_argument("--no-window", action="store_true")
ap.add_argument("--mirror", action="store_true", help="camera only: selfie-style mirrored view (may change results slightly)")
a = ap.parse_args(); show = not a.no_window
if a.camera is not None:
    print(run_camera(a.camera, a.config, show, a.save, None, a.mirror))
elif a.video:
    rep, v, c = run_video(a.video, a.config, None, show, a.save)
    print(rep)
    if v: print(f"Saved video: {v}\nSaved per-frame CSV: {c}")
else:
    print(run_csv(a.csv, a.config, show, a.save))
