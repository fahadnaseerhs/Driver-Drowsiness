"""SG-2 midterm demo: webcam / clip -> landmarks -> EAR -> OPEN/CLOSED, with recording.

    python demo.py --source 0                              # webcam, primary algorithm
    python demo.py --source sample.mp4                     # a video file
    python demo.py --algo backup                           # dlib 68-landmark EAR
    python demo.py --record                                # writes ../demo_video.mp4, stops after 30 s
    python demo.py --record --duration 20 --algo backup

Algorithms (``--algo``):
    primary  MediaPipe Face Mesh (SG-1's FaceLandmarkDetector) + EAR   <- default
    backup   dlib HOG face detector + 68-point shape predictor + EAR

Both feed the same, unchanged ``EyeStateAnalyser`` (module_sg2/src/eye_state.py), so
the output is the exact ``EyeResult`` SG-4 consumes. The HUD, EAR graph, blink-rate
meter and demo alert are reused from ``module_sg2/live_demo.py``.

Keys:  q / Esc quit    r reset counters    [ / ] EAR threshold -/+ 0.01    m mirror
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                      # repo root: module_sg2/midterm/code -> ../../..
sys.path.insert(0, str(ROOT))

from common.config import load_config  # noqa: E402
from interfaces.contracts import EyeState, validate  # noqa: E402
from module_sg2.live_demo import (  # noqa: E402
    BlinkRate,
    alert_active,
    check_mediapipe,
    draw_alert,
    draw_ear_graph,
    draw_eyes,
    draw_hud,
    make_beeper,
)
from module_sg2.src.eye_state import EyeStateAnalyser  # noqa: E402

SG2_CONFIG = ROOT / "module_sg2" / "configs" / "default.yaml"
SG1_CONFIG = ROOT / "module_sg1" / "configs" / "default.yaml"
DEFAULT_VIDEO = HERE.parent / "demo_video.mp4"
WINDOW = "SG-2 Eye State - midterm demo  (q to quit)"
ALGO_NAMES = {
    "primary": "MediaPipe Face Mesh + EAR",
    "backup": "dlib HOG + 68-landmark EAR",
}
GREEN, RED, YELLOW, WHITE = (80, 220, 80), (40, 40, 235), (40, 210, 240), (245, 245, 245)


def make_detector(algo: str):
    """Landmark source for ``algo``; both return FaceResult with iBUG-68 landmarks."""
    if algo == "backup":
        from backup_dlib import DlibLandmarkDetector

        return DlibLandmarkDetector()
    from module_sg1.src.face_landmarks import FaceLandmarkDetector

    return FaceLandmarkDetector(load_config(SG1_CONFIG) if SG1_CONFIG.exists() else None)


def make_source(source: str, width: int, height: int):
    from common.video import VideoFileSource, WebcamSource

    return WebcamSource(source, width, height) if source.isdigit() else VideoFileSource(source)


def draw_overlay(cv2, view, algo: str, eye, fps: float, rec_s: float | None,
                 duration: float) -> None:
    """Top-right: algorithm name, live FPS, big OPEN/CLOSED label, REC indicator."""
    w = view.shape[1]
    x = w - 420
    roi = view[8:120, x:w - 8]
    roi[:] = cv2.addWeighted(roi, 0.45, roi * 0, 0.55, 0)
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(view, f"ALGO: {algo} - {ALGO_NAMES[algo]}", (x + 10, 30), font, 0.5, YELLOW, 1,
                cv2.LINE_AA)
    cv2.putText(view, f"FPS {fps:5.1f}", (x + 10, 58), font, 0.65, WHITE, 2, cv2.LINE_AA)
    if eye.valid:
        closed = eye.eye_state is EyeState.CLOSED
        label, colour = ("CLOSED", RED) if closed else ("OPEN", GREEN)
        cv2.putText(view, f"EAR {eye.ear:.3f}", (x + 150, 58), font, 0.65, WHITE, 2, cv2.LINE_AA)
    else:
        label, colour = "NO FACE", YELLOW
    cv2.putText(view, label, (x + 10, 104), font, 1.3, colour, 3, cv2.LINE_AA)
    if rec_s is not None:
        cv2.circle(view, (x + 290, 94), 9, RED, -1, cv2.LINE_AA)
        cv2.putText(view, f"REC {rec_s:4.1f}/{duration:.0f}s", (x + 305, 100), font, 0.5, WHITE,
                    1, cv2.LINE_AA)


class TimedWriter:
    """Writes the latest annotated frame at a fixed output rate against the capture
    clock, so the saved video plays at real speed whatever the processing FPS is."""

    def __init__(self, cv2, path: Path, fps: float, size: tuple[int, int]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.fps, self.size = path, fps, size
        self._w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
        if not self._w.isOpened():
            raise RuntimeError(f"cannot open VideoWriter for {path}")
        self.written = 0

    def write(self, view, elapsed_s: float) -> None:
        target = int(elapsed_s * self.fps) + 1
        while self.written < target:
            self._w.write(view)
            self.written += 1

    def close(self) -> None:
        self._w.release()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SG-2 eye-state midterm demo (webcam or clip).")
    ap.add_argument("--source", default="0", help="camera index (0, 1, ...) or a video file")
    ap.add_argument("--algo", choices=("primary", "backup"), default="primary",
                    help="primary = MediaPipe Face Mesh + EAR, backup = dlib 68-landmark EAR")
    ap.add_argument("--record", nargs="?", const=DEFAULT_VIDEO, type=Path, metavar="PATH",
                    help=f"save the annotated video (default {DEFAULT_VIDEO.name} in midterm/)")
    ap.add_argument("--duration", type=float, default=30.0,
                    help="with --record: stop automatically after this many seconds (default 30)")
    ap.add_argument("--record-fps", type=float, default=20.0, help="output video FPS (20-30)")
    ap.add_argument("--alert-s", type=float, default=1.5, help="demo alarm closure seconds")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--no-mirror", action="store_true", help="show the raw (un-mirrored) frame")
    ap.add_argument("--no-sound", action="store_true", help="disable the alarm beep")
    ap.add_argument("--headless", action="store_true", help="no window (tests / CI)")
    ap.add_argument("--max-frames", type=int, default=0, help="stop after N frames (0 = no limit)")
    args = ap.parse_args(argv)

    if args.algo == "primary":
        err = check_mediapipe()
        if err:
            print(f"[SG-2] {err}", file=sys.stderr)
            return 2

    import cv2

    detector = make_detector(args.algo)
    analyser = EyeStateAnalyser(load_config(SG2_CONFIG))
    source = make_source(args.source, args.width, args.height)
    mirror = not args.no_mirror
    beep, last_beep = make_beeper(not args.no_sound), 0.0
    rate_meter = BlinkRate()
    history: deque[float | None] = deque(maxlen=150)
    ticks: deque[float] = deque(maxlen=30)
    writer: TimedWriter | None = None
    t_first: float | None = None
    n_frames = violations = 0
    latency_sum = 0.0

    print(f"[SG-2] algo={args.algo} ({ALGO_NAMES[args.algo]})  source={args.source}"
          + (f"  recording -> {args.record} for {args.duration:.0f} s" if args.record else ""))
    try:
        for frame in source:
            t0 = time.perf_counter()
            face = detector.process(frame)
            eye = analyser.process(face)
            latency_sum += time.perf_counter() - t0
            n_frames += 1
            violations += bool(validate(eye))

            t_first = frame.timestamp if t_first is None else t_first
            elapsed = frame.timestamp - t_first
            rate = rate_meter.update(eye.timestamp, eye.blink_event)
            history.append(eye.ear if eye.valid else None)
            ticks.append(time.perf_counter())
            fps = (len(ticks) - 1) / (ticks[-1] - ticks[0]) if len(ticks) > 1 else 0.0

            alarm = alert_active(eye, args.alert_s)
            if alarm and time.monotonic() - last_beep > 1.0:
                beep()
                last_beep = time.monotonic()

            view = cv2.flip(frame.image, 1) if mirror else frame.image.copy()
            draw_eyes(cv2, view, face, eye, mirror)
            draw_hud(cv2, view, eye, analyser, rate, fps, violations, args.alert_s)
            draw_ear_graph(cv2, view, history, analyser)
            draw_overlay(cv2, view, args.algo, eye, fps,
                         elapsed if args.record else None, args.duration)
            if alarm:
                draw_alert(cv2, view, eye)

            if args.record:
                if writer is None:
                    writer = TimedWriter(cv2, args.record, args.record_fps,
                                         (view.shape[1], view.shape[0]))
                writer.write(view, elapsed)
                if elapsed >= args.duration:
                    break

            if not args.headless:
                cv2.imshow(WINDOW, view)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key == ord("r"):
                    analyser.reset()
                    rate_meter.reset()
                elif key == ord("["):
                    analyser.ear_threshold = round(max(0.05, analyser.ear_threshold - 0.01), 2)
                elif key == ord("]"):
                    analyser.ear_threshold = round(min(0.40, analyser.ear_threshold + 0.01), 2)
                elif key == ord("m"):
                    mirror = not mirror

            if args.max_frames and n_frames >= args.max_frames:
                break
    except RuntimeError as exc:
        print(f"[SG-2] {exc}\n  Close other apps using the camera (Teams, Zoom, Camera), "
              "try --source 1, and check Windows Settings > Privacy & security > Camera.",
              file=sys.stderr)
        return 1
    finally:
        detector.close()
        if writer is not None:
            writer.close()
        if not args.headless:
            cv2.destroyAllWindows()

    if writer is not None:
        mb = writer.path.stat().st_size / 1e6
        print(f"[SG-2] saved {writer.written} frames ({writer.written / writer.fps:.1f} s, "
              f"{mb:.1f} MB) -> {writer.path}")
        if mb > 20:
            print("[SG-2] larger than 20 MB: compress for email with the ffmpeg command in "
                  "midterm/RECORD_DEMO.md")
    mean_ms = latency_sum / n_frames * 1000 if n_frames else 0.0
    print(f"[SG-2] frames {n_frames}  blinks {analyser.blink_count}  "
          f"latency {mean_ms:.1f} ms/frame  contract violations {violations}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
