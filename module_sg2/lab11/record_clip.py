"""Record a labelled test clip: the screen says what to do, the labels come from the prompts.

    python module_sg2/lab11/record_clip.py --subject anss
    python module_sg2/lab11/record_clip.py --subject sammi --tag glasses

About 65 seconds. The saved video is the raw camera image with nothing drawn on it, so it
is fair to every algorithm. The ground truth is the prompt schedule, written while
recording, so no algorithm has any influence on it.

Writes  datasets/clips/sg2_lab11/<name>.mp4        (git-ignored, stays on this laptop)
        datasets/manifests/sg2_lab11_<name>.json   (labels, safe to commit)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

CLIPS = ROOT / "datasets" / "clips" / "sg2_lab11"
MANIFESTS = ROOT / "datasets" / "manifests"

BLINK_GAP_S = 1.6
# (label, condition, seconds, what the person is told)
PROTOCOL = (
    ("open", "frontal", 6.0, "LOOK AT THE CAMERA"),
    ("blink", "frontal", 5 * BLINK_GAP_S, "BLINK ONCE AT EACH BEEP"),
    ("open", "frontal", 4.0, "LOOK AT THE CAMERA"),
    ("closed", "frontal", 4.0, "CLOSE YOUR EYES - open at the beep"),
    ("open", "frontal", 4.0, "OPEN - LOOK AT THE CAMERA"),
    ("closed", "frontal", 3.0, "CLOSE YOUR EYES - open at the beep"),
    ("open", "frontal", 4.0, "OPEN - LOOK AT THE CAMERA"),
    ("open", "head_turn", 6.0, "TURN HEAD SLOWLY LEFT, THEN RIGHT - eyes open"),
    ("open", "look_down", 4.0, "LOOK DOWN AT THE KEYBOARD - eyes open"),
    ("open", "smile", 4.0, "BIG SMILE - eyes open"),
    ("blink", "frontal", 5 * BLINK_GAP_S, "BLINK ONCE AT EACH BEEP"),
    ("closed", "frontal", 5.0, "CLOSE YOUR EYES - open at the beep"),
    ("open", "frontal", 4.0, "OPEN - LOOK AT THE CAMERA"),
)


def schedule(protocol=PROTOCOL) -> list[dict]:
    """Protocol -> segments with start / end seconds and the blink cue times."""
    out, t = [], 0.0
    for label, condition, seconds, text in protocol:
        seg = {"label": label, "condition": condition, "start_s": round(t, 3),
               "end_s": round(t + seconds, 3), "prompt": text}
        if label == "blink":
            seg["cues_s"] = [round(t + k * BLINK_GAP_S, 3)
                             for k in range(int(seconds / BLINK_GAP_S + 1e-6))]
        out.append(seg)
        t += seconds
    return out


def make_manifest(name: str, clip: Path, segments: list[dict], duration: float, subject: str,
                  tag: str, sha256: str) -> dict:
    """The team's manifest format (datasets/README.md) plus SG-2's per-segment labels."""
    closed = [[s["start_s"], s["end_s"]] for s in segments if s["label"] == "closed"]
    return {
        "name": f"sg2_lab11_{name}", "split": "test", "created": date.today().isoformat(),
        "source": "self-recorded",
        "notes": "Real webcam video, prompted actions, nothing drawn on the frames. "
                 "Labels are the prompt times; margin_s after each prompt is not scored "
                 "because the person needs time to react.",
        "clips": [{
            "file": clip.relative_to(ROOT / "datasets").as_posix(), "sha256": sha256,
            "duration_s": round(duration, 2), "subject": subject,
            "glasses": "glasses" in tag, "lighting": "dim" if "dim" in tag else "indoor",
            "ground_truth": {"eyes_closed_s": closed, "yawn_s": [], "drowsy_episodes_s": closed},
            "sg2": {"margin_s": 0.8, "segments": segments},
        }],
    }


def beep(freq: int) -> None:
    if sys.platform == "win32":
        import threading
        import winsound

        threading.Thread(target=winsound.Beep, args=(freq, 180), daemon=True).start()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Record a prompted, labelled SG-2 test clip.")
    ap.add_argument("--subject", default="s01", help="who is in the clip")
    ap.add_argument("--tag", default="normal", help="normal, glasses, dim, ...")
    ap.add_argument("--camera", default="0")
    ap.add_argument("--no-window", action="store_true", help="for testing")
    args = ap.parse_args(argv)

    import cv2

    from common.video import WebcamSource

    segments = schedule()
    total = segments[-1]["end_s"]
    name = f"{args.subject}_{args.tag}"
    clip = CLIPS / f"{name}.mp4"
    clip.parent.mkdir(parents=True, exist_ok=True)
    tmp = clip.with_name(clip.stem + "_part.mp4")
    fps, writer, written, t0 = 30.0, None, 0, None
    spoken: set[tuple[int, int]] = set()
    dark, finished = 0, False
    print(f"[SG-2] {total:.0f} s recording. Follow the text on the screen. q cancels.")
    try:
        for frame in WebcamSource(args.camera):
            t0 = frame.timestamp if t0 is None else t0
            t = frame.timestamp - t0 - 3.0                     # 3 s countdown
            if t >= total:
                finished = True
                break
            text, sub = "GET READY", f"{max(0.0, -t):.0f}"
            if t >= 0:
                h, w = frame.image.shape[:2]
                if writer is None:
                    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
                    if not writer.isOpened():
                        raise RuntimeError(f"cannot write {tmp}")
                while written < int(t * fps) + 1:              # keeps the video in real time
                    writer.write(frame.image)
                    written += 1
                dark += frame.image.mean() < 12
                i = next(k for k, s in enumerate(segments) if t < s["end_s"])
                seg = segments[i]
                cue = sum(t >= c for c in seg.get("cues_s", [])) if seg["label"] == "blink" else 0
                if (i, cue) not in spoken:
                    spoken.add((i, cue))
                    beep(1200 if seg["label"] == "blink" else 800)
                text, sub = seg["prompt"], f"{seg['end_s'] - t:.0f}"
                if seg["label"] == "blink" and t - seg["cues_s"][cue - 1] < 0.4:
                    sub = "BLINK!"
            if not args.no_window:
                view = cv2.flip(frame.image, 1)
                view[:110] //= 3
                cv2.putText(view, text, (20, 45), 0, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.putText(view, sub, (20, 95), 0, 1.2, (40, 210, 240), 3, cv2.LINE_AA)
                cv2.imshow("SG-2 test clip recorder", view)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    except RuntimeError as exc:
        print(f"[SG-2] {exc}. Close other camera apps and try again.", file=sys.stderr)
        return 1
    finally:
        if writer is not None:
            writer.release()
        if not args.no_window:
            cv2.destroyAllWindows()

    if not finished:
        tmp.unlink(missing_ok=True)
        print("[SG-2] recording stopped early, nothing saved.", file=sys.stderr)
        return 1
    if dark > written * 0.5:
        tmp.unlink(missing_ok=True)
        print("[SG-2] the picture was black. Open the camera's privacy shutter and try again.",
              file=sys.stderr)
        return 1
    tmp.replace(clip)
    sha = hashlib.sha256(clip.read_bytes()).hexdigest()
    manifest = MANIFESTS / f"sg2_lab11_{name}.json"
    manifest.write_text(json.dumps(make_manifest(name, clip, segments, written / fps,
                                                 args.subject, args.tag, sha), indent=2) + "\n",
                        encoding="utf-8")
    time.sleep(0.2)
    print(f"[SG-2] video  {clip} ({clip.stat().st_size / 1e6:.1f} MB)\n[SG-2] labels {manifest}\n"
          "[SG-2] next:  python module_sg2/lab11/evaluate.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
