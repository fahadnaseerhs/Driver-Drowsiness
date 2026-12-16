"""Give it a video, get back: (1) the video with dots on the lips + YAWN / no yawn label + score + trace,
(2) a per-frame CSV for SG4, (3) a report in the terminal listing every yawn alert.
  python tools/analyze_video.py videos/clip.mp4 --config B
  python tools/analyze_video.py videos/clip.mp4 --config C
  python tools/analyze_video.py videos/clip.mp4 --config BC        runs B and then C
Options: --out-dir results_videos (default)   --show (also watch it while it processes)
Needs opencv-python + mediapipe==0.10.21."""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline import run_video

ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--config", default="B", choices=["A", "B", "C", "BC"])
ap.add_argument("--out-dir", default="results_videos"); ap.add_argument("--show", action="store_true"); a = ap.parse_args()
for cfg in a.config:
    rep, v, c = run_video(a.video, cfg, a.out_dir, a.show)
    print(rep); print(f"Saved video: {v}\nSaved per-frame CSV: {c}")
