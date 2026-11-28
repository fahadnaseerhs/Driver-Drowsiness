"""SG-2 latency / FPS benchmark: primary (MediaPipe Face Mesh + EAR) vs backup (dlib + EAR).

    python benchmark.py --source 0 --frames 300                 # webcam
    python benchmark.py --source sample.mp4 --frames 300
    python benchmark.py --source 0 --frames 300 --out ../latency_results.json

Frames are captured ONCE into memory and then replayed through each algorithm, so both
see identical pixels and camera I/O is not counted. The first ``--warmup`` frames per
algorithm are processed but not timed (model load, graph init, caches).

Per frame we time  landmarks (SG-1 or dlib)  +  EAR / eye state (SG-2)  separately and
end-to-end, and report mean / median / p95 latency (ms) and FPS = 1000 / mean.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from demo import ALGO_NAMES, SG2_CONFIG, make_detector  # noqa: E402

from common.config import load_config  # noqa: E402
from interfaces.contracts import Frame  # noqa: E402
from module_sg2.src.eye_state import EyeStateAnalyser  # noqa: E402


def cpu_name() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    if Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith(("model name", "hardware")):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def gpu_name() -> str:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip().splitlines()[0]
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "none detected"


def capture(source: str, n: int, width: int, height: int) -> list[Frame]:
    from common.video import VideoFileSource, WebcamSource

    src = WebcamSource(source, width, height) if source.isdigit() else VideoFileSource(source)
    frames: list[Frame] = []
    for f in src:
        frames.append(f)
        if len(frames) >= n:
            break
    if not frames:
        raise RuntimeError(f"no frames read from source {source!r}")
    return frames


def pct(xs: list[float], p: float) -> float:
    s = sorted(xs)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


def stats(xs: list[float]) -> dict:
    mean = statistics.fmean(xs)
    return {"mean_ms": mean, "median_ms": statistics.median(xs), "p95_ms": pct(xs, 95),
            "fps": 1000.0 / mean if mean else 0.0}


def run_algo(algo: str, frames: list[Frame], warmup: int) -> dict:
    detector = make_detector(algo)
    analyser = EyeStateAnalyser(load_config(SG2_CONFIG))
    lm_ms, ear_ms, total_ms = [], [], []
    valid = 0
    try:
        for i, frame in enumerate(frames):
            t0 = time.perf_counter()
            face = detector.process(frame)
            t1 = time.perf_counter()
            eye = analyser.process(face)
            t2 = time.perf_counter()
            if i < warmup:
                continue
            valid += eye.valid
            lm_ms.append((t1 - t0) * 1000)
            ear_ms.append((t2 - t1) * 1000)
            total_ms.append((t2 - t0) * 1000)
    finally:
        detector.close()
    return {"algo": algo, "name": ALGO_NAMES[algo], "timed_frames": len(total_ms),
            "face_found_pct": 100.0 * valid / max(1, len(total_ms)),
            "total": stats(total_ms), "landmarks": stats(lm_ms), "ear": stats(ear_ms)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SG-2 primary vs backup latency benchmark")
    ap.add_argument("--source", default="0", help="camera index or video file")
    ap.add_argument("--frames", type=int, default=300, help="timed frames per algorithm")
    ap.add_argument("--warmup", type=int, default=30, help="untimed warm-up frames")
    ap.add_argument("--algos", default="primary,backup")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--out", type=Path, help="also write the results as JSON")
    args = ap.parse_args(argv)

    import cv2
    import numpy

    print(f"[bench] capturing {args.frames + args.warmup} frames from {args.source!r} ...")
    frames = capture(args.source, args.frames + args.warmup, args.width, args.height)
    h, w = frames[0].image.shape[:2]
    env = {
        "cpu": cpu_name(), "logical_cores": os.cpu_count(), "gpu": gpu_name(),
        "gpu_used": False, "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": platform.python_version(), "opencv": cv2.__version__, "numpy": numpy.__version__,
        "resolution": f"{w}x{h}", "source": args.source, "warmup_frames": args.warmup,
        "captured_frames": len(frames),
    }
    try:
        import mediapipe

        env["mediapipe"] = mediapipe.__version__
    except ImportError:
        pass
    try:
        import dlib

        env["dlib"] = dlib.__version__
    except ImportError:
        pass

    results = [run_algo(a.strip(), frames, args.warmup) for a in args.algos.split(",")]

    print(f"\nCPU {env['cpu']} ({env['logical_cores']} threads) | GPU {env['gpu']} (not used, "
          f"CPU inference) | {env['resolution']} | {env['os']} | Python {env['python']}")
    hdr = f"{'algorithm':34} {'mean':>7} {'median':>7} {'p95':>7} {'FPS':>6} {'face%':>6}"
    print(hdr + "\n" + "-" * len(hdr))
    for r in results:
        t = r["total"]
        print(f"{r['name']:34} {t['mean_ms']:7.2f} {t['median_ms']:7.2f} {t['p95_ms']:7.2f} "
              f"{t['fps']:6.1f} {r['face_found_pct']:6.1f}")
        print(f"{'   of which landmarks / EAR (mean)':34} {r['landmarks']['mean_ms']:7.2f} / "
              f"{r['ear']['mean_ms']:.4f} ms")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"env": env, "results": results}, indent=2))
        print(f"\n[bench] wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
