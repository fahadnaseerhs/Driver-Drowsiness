"""SG-2 method 2: learned blink score instead of a geometric ratio.

MediaPipe Face Landmarker predicts 52 facial "blendshape" scores with a small neural
network. Two of them, ``eyeBlinkLeft`` and ``eyeBlinkRight``, go from 0 (open) to 1
(closed). This method decides OPEN / CLOSED from those scores, so it does not depend on
the EAR rule or on the EAR threshold.

The output is the same ``EyeResult``: ``ear`` is still the real EAR (SG-4 may log it),
only ``eye_state``, ``blink_event`` and ``closure_duration_s`` come from the score.

Model: ``face_landmarker.task`` (3.7 MB, Google MediaPipe). Downloaded on first use into
``module_sg2/models/``; model files are git-ignored in this repo.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Any

from interfaces.contracts import EyeResult, FaceResult, Frame
from module_sg2.src.eye_state import EyeStateAnalyser

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/"
             "face_landmarker/float16/1/face_landmarker.task")
MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "face_landmarker.task"

Score = tuple[float, float]             # (eyeBlinkLeft, eyeBlinkRight)


class BlinkScoreAnalyser(EyeStateAnalyser):
    """Same blink / closure state machine, driven by openness = 1 - mean blink score."""

    def __init__(self, config: dict | None = None) -> None:
        cfg = dict(config or {})
        # Expressed as openness so the base class's "below threshold = closed" holds.
        cfg["ear_threshold"] = 1.0 - float(cfg.get("blink_score_threshold", 0.35))
        cfg["hysteresis"] = float(cfg.get("blink_score_hysteresis", 0.05))
        super().__init__(cfg)
        self._score: Score | None = None

    def _signal(self, ear: float) -> float | None:
        return None if self._score is None else 1.0 - sum(self._score) / 2.0

    def process_scored(self, face: FaceResult, score: Score | None) -> EyeResult:
        self._score = score
        return self.process(face)


def ensure_model(path: Path = MODEL_PATH) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"[SG-2] downloading the blink-score model (3.7 MB) from {MODEL_URL}")
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(path)
    return path


class BlinkScoreDetector:
    """Frame -> (FaceResult, blink scores), using the same 468->68 mapping as SG-1."""

    def __init__(self, model_path: Path = MODEL_PATH, roi_padding: float = 0.15) -> None:
        self.model_path, self.roi_padding = Path(model_path), roi_padding
        self._net: Any = None
        self._last_ms = -1

    def _lazy_init(self) -> Any:
        if self._net is None:
            import mediapipe as mp

            vision = mp.tasks.vision
            # Bytes, not a path: once SG-1's Face Mesh has run in this process, MediaPipe on
            # Windows prefixes the path with its own folder and cannot open the file.
            model = ensure_model(self.model_path).read_bytes()
            self._net = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_buffer=model),
                running_mode=vision.RunningMode.VIDEO, num_faces=1,
                output_face_blendshapes=True))
        return self._net

    def close(self) -> None:
        if self._net is not None:
            self._net.close()
            self._net, self._last_ms = None, -1

    def process(self, frame: Frame) -> tuple[FaceResult, Score | None]:
        import cv2
        import mediapipe as mp

        from module_sg1.src.face_landmarks import FACEMESH_TO_IBUG68, FaceLandmarkDetector

        net = self._lazy_init()
        # MediaPipe needs strictly increasing integer milliseconds.
        self._last_ms = max(self._last_ms + 1, int(frame.timestamp * 1000))
        rgb = cv2.cvtColor(frame.image, cv2.COLOR_BGR2RGB)
        res = net.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                                   self._last_ms)
        if not res.face_landmarks or not res.face_blendshapes:
            return FaceResult.empty(frame.frame_id, frame.timestamp, reason="no_face"), None

        h, w = frame.image.shape[:2]
        mesh = res.face_landmarks[0]
        lm = [(mesh[i].x * w, mesh[i].y * h) for i in FACEMESH_TO_IBUG68]
        box_from = FaceLandmarkDetector._box_from
        box = box_from(lm, 0.08, w, h)
        if not box.is_valid():
            return (FaceResult.empty(frame.frame_id, frame.timestamp,
                                     reason="degenerate_face_box"), None)
        shapes = {c.category_name: float(c.score) for c in res.face_blendshapes[0]}
        face = FaceResult(
            frame_id=frame.frame_id, timestamp=frame.timestamp, valid=True, reason="",
            face_box=box, landmarks=lm,
            right_eye_roi=box_from(lm[36:42], self.roi_padding, w, h),
            left_eye_roi=box_from(lm[42:48], self.roi_padding, w, h),
            mouth_roi=box_from(lm[48:60], self.roi_padding, w, h),
            confidence=0.5,             # the tracking floor, same convention as SG-1
            yaw_deg=None, pitch_deg=None, roll_deg=None)
        return face, (shapes["eyeBlinkLeft"], shapes["eyeBlinkRight"])
