"""SG-2 backup landmark source: dlib HOG face detector + 68-point shape predictor.

Drop-in replacement for SG-1's ``FaceLandmarkDetector``: same ``process(frame) ->
FaceResult`` contract, same iBUG-68 ordering (dlib's predictor *is* iBUG-68, so no
index mapping is needed). The EAR maths downstream is the unchanged
``module_sg2.src.eye_state.EyeStateAnalyser``, so primary vs backup isolates one
question: is a bad EAR caused by the landmarks or by the EAR rule itself?

Model: ``shape_predictor_68_face_landmarks.dat`` (~95 MB, dlib.net). It is NOT
committed (too large); ``ensure_model()`` downloads it on first use into
``models/`` next to this file.
"""

from __future__ import annotations

import bz2
import math
import urllib.request
from pathlib import Path
from typing import Any

from interfaces.contracts import FaceResult, Frame
from module_sg1.src.face_landmarks import FaceLandmarkDetector

MODEL_URL = "http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2"
MODEL_PATH = Path(__file__).parent / "models" / "shape_predictor_68_face_landmarks.dat"


def ensure_model(path: Path = MODEL_PATH) -> Path:
    """Return the predictor path, downloading + decompressing it once if missing."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".dat.bz2")
    print(f"[SG-2] downloading dlib 68-landmark model (~60 MB) from {MODEL_URL} ...")
    urllib.request.urlretrieve(MODEL_URL, tmp)
    with bz2.BZ2File(tmp) as src, open(path, "wb") as dst:
        dst.write(src.read())
    tmp.unlink()
    print(f"[SG-2] model ready: {path}")
    return path


class DlibLandmarkDetector:
    """HOG + linear SVM face detector, then an ensemble-of-regression-trees predictor.

    ``detect_scale`` shrinks the frame before the (slow) HOG search only; landmarks
    are fitted on the full-resolution grey image, so EAR precision is not lost.
    """

    def __init__(self, model_path: Path | None = None, detect_scale: float = 0.5,
                 roi_padding: float = 0.15) -> None:
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self.detect_scale = detect_scale
        self.roi_padding = roi_padding
        self._detector: Any = None
        self._predictor: Any = None

    def _lazy_init(self) -> None:
        if self._detector is None:
            import dlib

            self._detector = dlib.get_frontal_face_detector()
            self._predictor = dlib.shape_predictor(str(ensure_model(self.model_path)))

    def reset(self) -> None:
        """Stateless per frame; kept for interface parity with SG-1."""

    def close(self) -> None:
        self.reset()

    def process(self, frame: Frame) -> FaceResult:
        if frame.image is None:
            return FaceResult.empty(frame.frame_id, frame.timestamp, reason="no_image")

        import cv2
        import dlib

        self._lazy_init()
        h, w = frame.image.shape[:2]
        grey = cv2.cvtColor(frame.image, cv2.COLOR_BGR2GRAY)
        s = self.detect_scale
        small = cv2.resize(grey, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s != 1 else grey
        rects, scores, _ = self._detector.run(small, 0, 0)
        if not rects:
            return FaceResult.empty(frame.frame_id, frame.timestamp, reason="no_face")

        # Driver only (contract): keep the largest face.
        i = max(range(len(rects)), key=lambda k: rects[k].area())
        r = rects[i]
        rect = dlib.rectangle(int(r.left() / s), int(r.top() / s),
                              int(r.right() / s), int(r.bottom() / s))
        shape = self._predictor(grey, rect)
        lm = [(float(shape.part(k).x), float(shape.part(k).y)) for k in range(68)]

        box_from = FaceLandmarkDetector._box_from
        face_box = box_from(lm, 0.08, w, h)
        if not face_box.is_valid():
            return FaceResult.empty(frame.frame_id, frame.timestamp, reason="degenerate_face_box")

        return FaceResult(
            frame_id=frame.frame_id,
            timestamp=frame.timestamp,
            valid=True,
            reason="",
            face_box=face_box,
            landmarks=lm,
            right_eye_roi=box_from(lm[36:42], self.roi_padding, w, h),
            left_eye_roi=box_from(lm[42:48], self.roi_padding, w, h),
            mouth_roi=box_from(lm[48:60], self.roi_padding, w, h),
            # SVM margin -> (0, 1); 0 margin = 0.5.
            confidence=1.0 / (1.0 + math.exp(-float(scores[i]))),
            yaw_deg=None, pitch_deg=None, roll_deg=None,
        )
