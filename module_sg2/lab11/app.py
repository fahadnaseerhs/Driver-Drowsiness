"""SG-2 eye state: pick an algorithm, pick an input, get EyeResult files for SG-4.

    python module_sg2/lab11/app.py                                  # asks with menus
    python module_sg2/lab11/app.py --algo 1 --input live
    python module_sg2/lab11/app.py --algo 2 --input video --path clip.mp4
    python module_sg2/lab11/app.py --algo 1 --input file --path landmarks.csv
    python module_sg2/lab11/app.py --bad-input                      # what bad input returns

Every run writes ``<name>_eye.json`` (contract format, what SG-4 reads) and
``<name>_eye.csv``. With pixels it also writes ``<name>_landmarks.csv``, which can be fed
back in through the file input.

Keys: q / Esc quit    r reset counters    [ / ] threshold -/+ 0.01    m mirror
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from common.jsonio import write_sequence  # noqa: E402
from interfaces.contracts import EyeState, FaceResult, Frame, validate  # noqa: E402
from module_sg2.lab11.landmark_files import (  # noqa: E402
    read_faces,
    write_eye_csv,
    write_face_csv,
)
from module_sg2.lab11.methods import METHODS, Method  # noqa: E402
from module_sg2.live_demo import (  # noqa: E402
    BlinkRate,
    alert_active,
    check_mediapipe,
    draw_alert,
    draw_ear_graph,
    draw_eyes,
    draw_hud,
)

ALGO_KEYS = list(METHODS)                            # 1 = ear, 2 = blink, 3 = dlib
INPUTS = {"live": "Live camera", "video": "Recorded video",
          "file": "CSV / JSON landmark file (from SG-1)"}
OUT_DIR = ROOT / "module_sg2" / "results" / "lab11" / "runs"
WINDOW = "SG-2 Eye State  (q to quit)"


def choose(title: str, options: list[str]) -> int:
    print(f"\n{title}")
    for i, text in enumerate(options, 1):
        print(f"  {i}. {text}")
    while True:
        answer = input(f"Enter 1-{len(options)}: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        print("  Please type one of the numbers above.")


def ask_path(prompt: str) -> Path:
    while True:
        p = Path(input(prompt).strip().strip('"').strip("'"))
        if p.is_file():
            return p
        print(f"  File not found: {p}")


def algo_key(value: str) -> str:
    if value in METHODS:
        return value
    if value.isdigit() and 1 <= int(value) <= len(ALGO_KEYS):
        return ALGO_KEYS[int(value) - 1]
    raise argparse.ArgumentTypeError(f"use 1-{len(ALGO_KEYS)} or {', '.join(METHODS)}")


def steps(method: Method, kind: str, path: Path | None, camera: str):
    """Yield (image or None, face, eye, score, processing seconds) for any input kind."""
    if kind == "file":
        for face, score in read_faces(path):
            t0 = time.perf_counter()
            eye = method.from_face(face, score)
            yield None, face, eye, score, time.perf_counter() - t0
        return
    from common.video import VideoFileSource, WebcamSource

    for frame in WebcamSource(camera) if kind == "live" else VideoFileSource(path):
        t0 = time.perf_counter()
        face, eye, score = method.process(frame)
        yield frame.image, face, eye, score, time.perf_counter() - t0


def draw(cv2, image, face, eye, method, history, rate, fps, violations, score, mirror):
    import numpy as np

    if image is None:                                  # landmark file: nothing to show behind
        view = np.zeros((720, 1280, 3), np.uint8)
    else:
        view = cv2.flip(image, 1) if mirror else image.copy()
    draw_eyes(cv2, view, face, eye, mirror)
    draw_hud(cv2, view, eye, method.analyser, rate, fps, violations, 1.5)
    if method.key != "blink":                          # that method does not threshold the EAR
        draw_ear_graph(cv2, view, history, method.analyser)
    x = max(0, view.shape[1] - 430)
    view[8:96, x:view.shape[1] - 8] //= 2
    if not eye.valid:
        label, colour = "NO FACE", (40, 210, 240)
    elif eye.eye_state is EyeState.CLOSED:
        label, colour = "CLOSED", (40, 40, 235)
    else:
        label, colour = "OPEN", (80, 220, 80)
    font = cv2.FONT_HERSHEY_SIMPLEX
    extra = f"   blink score {sum(score) / 2:.2f}" if score else ""
    cv2.putText(view, method.name + extra, (x + 10, 32), font, 0.5, (40, 210, 240), 1, cv2.LINE_AA)
    cv2.putText(view, label, (x + 10, 82), font, 1.3, colour, 3, cv2.LINE_AA)
    if alert_active(eye, 1.5):
        draw_alert(cv2, view, eye)
    return view


def run(key: str, kind: str, path: Path | None, camera: str, out: Path, show: bool,
        max_frames: int) -> int:
    method = Method(key)
    name = f"{kind if path is None else path.stem}_{key}"
    eyes, rows = [], []
    violations, busy = 0, 0.0
    history: deque = deque(maxlen=150)
    ticks: deque = deque(maxlen=30)
    rate = BlinkRate()
    mirror = kind == "live"                            # like a mirror for the driver only
    if show:
        import cv2
    print(f"\n[SG-2] algorithm: {method.name}\n[SG-2] input: {INPUTS[kind]}"
          + (f" - {path}" if path else ""))
    try:
        for image, face, eye, score, dt in steps(method, kind, path, camera):
            eyes.append(eye)
            if kind != "file":
                rows.append((face, score))
            busy += dt
            violations += bool(validate(eye))
            per_min = rate.update(eye.timestamp, eye.blink_event)
            if show:
                history.append(eye.ear if eye.valid else None)
                ticks.append(time.perf_counter())
                fps = (len(ticks) - 1) / (ticks[-1] - ticks[0]) if len(ticks) > 1 else 0.0
                cv2.imshow(WINDOW, draw(cv2, image, face, eye, method, history, per_min, fps,
                                        violations, score, mirror))
                pressed = cv2.waitKey(1) & 0xFF
                if pressed in (ord("q"), 27):
                    break
                if pressed == ord("m"):
                    mirror = not mirror
                elif pressed == ord("r"):
                    method.analyser.reset()
                    rate.reset()
                elif pressed in (ord("["), ord("]")):
                    step = 0.01 if pressed == ord("]") else -0.01
                    method.analyser.ear_threshold = round(method.analyser.ear_threshold + step, 2)
            if max_frames and len(eyes) >= max_frames:
                break
    except KeyboardInterrupt:
        print("\n[SG-2] stopped")
    finally:
        method.close()
        if show:
            cv2.destroyAllWindows()
    if not eyes:
        print("[SG-2] the input contained no frames", file=sys.stderr)
        return 1

    valid = [e for e in eyes if e.valid]
    if kind == "file" and key == "blink" and not valid:
        print("[SG-2] this file has landmarks but no blink_left / blink_right columns, so "
              "algorithm 2 cannot decide. Use algorithm 1 for it.", file=sys.stderr)
    write_sequence(out / f"{name}_eye.json", eyes)
    write_eye_csv(out / f"{name}_eye.csv", eyes)
    if rows:
        write_face_csv(out / f"{name}_landmarks.csv", rows)
    print(f"[SG-2] frames {len(eyes)} (valid {len(valid)})   blinks {method.analyser.blink_count}"
          f"   longest closure {max(e.closure_duration_s for e in eyes):.2f} s"
          f"   {busy / len(eyes) * 1000:.2f} ms/frame   contract violations {violations}")
    print(f"[SG-2] output for SG-4: {out / (name + '_eye.json')}")
    return 1 if violations else 0


def show_bad_input() -> int:
    """Lab 11 task 2: what the module returns when the input is empty or malformed."""
    import numpy as np

    method = Method("ear")
    frames = {"no image (None)": None, "empty array": np.zeros((0, 0, 3), np.uint8),
              "grey image, not BGR": np.zeros((720, 1280), np.uint8),
              "float image": np.zeros((720, 1280, 3), np.float32),
              "black frame (shutter closed)": np.zeros((720, 1280, 3), np.uint8)}
    results = [(name, method.process(Frame(i, i / 30, img, 1280, 720))[1])
               for i, (name, img) in enumerate(frames.items())]
    results.append(("collapsed landmarks", method.from_face(FaceResult(
        frame_id=9, timestamp=0.3, valid=True, reason="", landmarks=[(5.0, 5.0)] * 68))))
    method.close()
    print(f"{'input':30} {'valid':6} {'eye_state':10} {'closure':8} {'contract':9} reason")
    bad = 0
    for name, e in results:
        errors = validate(e)
        bad += bool(errors) or e.valid
        print(f"{name:30} {str(e.valid):6} {e.eye_state.value:10} {e.closure_duration_s:<8} "
              f"{'OK' if not errors else 'BROKEN':9} {e.reason}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SG-2 eye state: choose algorithm and input.")
    ap.add_argument("--algo", type=algo_key, help="1 = EAR, 2 = blink score, 3 = dlib + EAR")
    ap.add_argument("--input", choices=list(INPUTS))
    ap.add_argument("--path", type=Path, help="video, CSV or JSON file")
    ap.add_argument("--camera", default="0", help="camera index for live input")
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--bad-input", action="store_true", help="show the bad-input results")
    args = ap.parse_args(argv)
    if args.bad_input:
        return show_bad_input()

    print("SG-2  Eye State & Blink Analysis  (Anss Ahmad, Abdul Sammi Khan)")
    key = args.algo or ALGO_KEYS[choose("Which algorithm?", list(METHODS.values()))]
    kind = args.input or list(INPUTS)[choose("Which input?", list(INPUTS.values()))]
    path = args.path
    if kind == "live":
        path = None
    elif path is None:
        path = ask_path("Path of the file: ")
    elif not path.is_file():
        print(f"[SG-2] file not found: {path}", file=sys.stderr)
        return 2
    if kind == "file" and key == "dlib":
        print("[SG-2] algorithm 3 finds its own landmarks from pixels, so it needs a video or "
              "the camera. Use algorithm 1 or 2 for a landmark file.", file=sys.stderr)
        return 2
    if kind != "file" and key != "dlib" and (err := check_mediapipe()):
        print(f"[SG-2] {err}", file=sys.stderr)
        return 2
    try:
        return run(key, kind, path, args.camera, args.out, not args.no_window, args.max_frames)
    except (RuntimeError, ValueError) as exc:
        print(f"[SG-2] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
