"""The three SG-2 methods behind one interface: ``process(frame) -> (face, eye, score)``.

    1  ear    SG-1 MediaPipe Face Mesh landmarks -> Eye Aspect Ratio
    2  blink  MediaPipe Face Landmarker -> learned blink score
    3  dlib   dlib HOG + 68-point landmarks -> Eye Aspect Ratio

All three return the contract's ``EyeResult`` and share one blink / closure state machine,
so a difference between them comes from the method and not from the bookkeeping.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from common.config import load_config  # noqa: E402
from interfaces.contracts import EyeResult, FaceResult, Frame  # noqa: E402
from module_sg2.src.blink_score import (  # noqa: E402
    BlinkScoreAnalyser,
    BlinkScoreDetector,
    Score,
)
from module_sg2.src.eye_state import EyeStateAnalyser  # noqa: E402

SG2_CONFIG = ROOT / "module_sg2" / "configs" / "default.yaml"
SG1_CONFIG = ROOT / "module_sg1" / "configs" / "default.yaml"

METHODS = {
    "ear": "MediaPipe Face Mesh + EAR",
    "blink": "MediaPipe learned blink score",
    "dlib": "dlib 68 landmarks + EAR",
}


def bad_image(image) -> str | None:
    """Reason the frame cannot be analysed, or None if it looks like a BGR image."""
    if image is None:
        return "no_image"
    if getattr(image, "ndim", 0) != 3 or image.shape[2] != 3 or 0 in image.shape[:2]:
        return "bad_image_shape"
    if str(image.dtype) != "uint8":
        return "bad_image_dtype"
    return None


class Method:
    def __init__(self, key: str) -> None:
        if key not in METHODS:
            raise ValueError(f"unknown method {key!r}; choose from {list(METHODS)}")
        self.key, self.name = key, METHODS[key]
        cfg = load_config(SG2_CONFIG)
        if key == "dlib":
            cfg["ear_threshold"] = cfg.get("dlib_ear_threshold", cfg.get("ear_threshold", 0.21))
        self.analyser = BlinkScoreAnalyser(cfg) if key == "blink" else EyeStateAnalyser(cfg)
        self._detector = None

    def _get_detector(self):
        if self._detector is None:
            if self.key == "ear":
                from module_sg1.src.face_landmarks import FaceLandmarkDetector

                self._detector = FaceLandmarkDetector(load_config(SG1_CONFIG))
            elif self.key == "blink":
                self._detector = BlinkScoreDetector()
            else:
                from module_sg2.midterm.code.backup_dlib import DlibLandmarkDetector

                self._detector = DlibLandmarkDetector()
        return self._detector

    def process(self, frame: Frame) -> tuple[FaceResult, EyeResult, Score | None]:
        """Pixels in. Bad or empty frames come back as valid=False, never an exception."""
        reason = bad_image(frame.image)
        if reason:
            face, score = FaceResult.empty(frame.frame_id, frame.timestamp, reason=reason), None
        elif self.key == "blink":
            face, score = self._get_detector().process(frame)
        else:
            face, score = self._get_detector().process(frame), None
        return face, self.from_face(face, score), score

    def from_face(self, face: FaceResult, score: Score | None = None) -> EyeResult:
        """Landmarks in (a file from SG-1): no pixels needed."""
        if self.key == "blink":
            return self.analyser.process_scored(face, score)
        return self.analyser.process(face)

    def signal(self, eye: EyeResult, score: Score | None) -> float | None:
        """Openness value this method thresholds; used by the evaluation only."""
        if not eye.valid:
            return None
        return 1.0 - sum(score) / 2.0 if self.key == "blink" and score else eye.ear

    def close(self) -> None:
        if self._detector is not None:
            self._detector.close()
            self._detector = None
