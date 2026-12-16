"""Read and write the files SG-2 exchanges with its neighbours.

IN   landmarks from SG-1, either
       .json  written by ``python module_sg1/run.py --source ... --dump file.json``
       .csv   one row per frame: frame_id, timestamp, valid, reason, confidence,
              x0, y0 ... x67, y67  [, blink_left, blink_right]
OUT  EyeResult for SG-4, as contract JSON and as CSV.

A broken CSV row never stops the run: it becomes ``FaceResult.empty(reason="malformed_row")``.
"""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Iterable, Iterator
from pathlib import Path

from common.jsonio import read_sequence
from interfaces.contracts import BBox, EyeResult, FaceResult

HEAD = ["frame_id", "timestamp", "valid", "reason", "confidence"]
XY = [f"{a}{i}" for i in range(68) for a in "xy"]
BLINK = ["blink_left", "blink_right"]
EYE_COLS = ["frame_id", "timestamp", "valid", "reason", "ear_left", "ear_right", "ear",
            "eye_state", "blink_event", "closure_duration_s", "confidence"]

Row = tuple[FaceResult, tuple[float, float] | None]


def _box(pts: list[tuple[float, float]]) -> BBox:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return BBox(int(min(xs)), int(min(ys)), max(1, math.ceil(max(xs) - min(xs))),
                max(1, math.ceil(max(ys) - min(ys))))


def write_face_csv(path: Path, rows: Iterable[Row]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEAD + XY + BLINK)
        for face, score in rows:
            pts = [f"{v:.2f}" for p in face.landmarks for v in p] if face.valid else [""] * 136
            w.writerow([face.frame_id, f"{face.timestamp:.4f}", int(face.valid), face.reason,
                        face.confidence, *pts,
                        *([f"{s:.4f}" for s in score] if score else ["", ""])])
    return path


def _parse_row(row: dict, index: int, last_ts: float) -> Row:
    try:
        fid, ts = int(row["frame_id"]), float(row["timestamp"])
        if fid < 0 or not math.isfinite(ts):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return FaceResult.empty(index, last_ts, reason="malformed_row"), None
    try:
        if not int(row["valid"]):
            return FaceResult.empty(fid, ts, reason=row.get("reason") or "no_face"), None
        lm = [(float(row[f"x{i}"]), float(row[f"y{i}"])) for i in range(68)]
        conf = float(row["confidence"])
        if not all(math.isfinite(v) for p in lm for v in p) or not 0.0 <= conf <= 1.0:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return FaceResult.empty(fid, ts, reason="malformed_row"), None
    score = None
    if row.get("blink_left") and row.get("blink_right"):
        try:
            score = (float(row["blink_left"]), float(row["blink_right"]))
        except ValueError:
            score = None
    return FaceResult(frame_id=fid, timestamp=ts, valid=True, reason="", face_box=_box(lm),
                      landmarks=lm, right_eye_roi=_box(lm[36:42]), left_eye_roi=_box(lm[42:48]),
                      mouth_roi=_box(lm[48:60]), confidence=conf,
                      yaw_deg=None, pitch_deg=None, roll_deg=None), score


def read_faces(path: Path) -> Iterator[Row]:
    """Yield (FaceResult, blink scores or None) from a .json dump or a .csv file."""
    path = Path(path)
    if path.suffix.lower() == ".json":
        try:
            faces = read_sequence(path)
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"{path.name} is not a module_sg1/run.py --dump file") from exc
        if not all(isinstance(f, FaceResult) for f in faces):
            raise ValueError(f"{path.name} does not contain SG-1 FaceResult records")
        yield from ((f, None) for f in faces)
        return
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in HEAD + XY if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name} is not a landmark CSV: missing column(s) "
                             f"{', '.join(missing[:4])}{' ...' if len(missing) > 4 else ''}")
        last = 0.0
        for i, row in enumerate(reader):
            face, score = _parse_row(row, i, last)
            last = face.timestamp
            yield face, score


def write_eye_csv(path: Path, eyes: Iterable[EyeResult]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(EYE_COLS)
        for e in eyes:
            vals = [getattr(e, c) for c in EYE_COLS]
            vals[2], vals[7], vals[8] = int(e.valid), e.eye_state.value, int(e.blink_event)
            w.writerow(["" if v is None else v for v in vals])
    return path
