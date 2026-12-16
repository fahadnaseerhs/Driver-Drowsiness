"""Per-frame mouth measures computed from MediaPipe Face Mesh landmarks (468 x 3: x, y, z in pixels).
Shared by the offline evaluation, the live demo and tools/extract_landmarks.py so all three agree."""
import numpy as np

FEATURE_COLUMNS = ["mar", "outer_open", "inner_open", "chin_nose", "mouth_w", "lipchin3d"]


def _d(lm, a, b, dims=2):
    return float(np.linalg.norm(lm[a, :dims] - lm[b, :dims]))


def frame_features(lm):
    """lm: (468, 2 or 3) array. Returns dict of scale-free measures (all ratios, so camera distance cancels).
      mar        inner-lip opening / inner mouth width          (the original MAR)
      outer_open outer-lip opening / face height                (best single yawn measure on real data)
      inner_open inner-lip opening / face height
      chin_nose  nose-to-chin distance / inter-eye distance     (jaw drop)
      mouth_w    outer mouth width / inter-eye distance         (smile / laugh widens it)
      lipchin3d  lower-lip-to-chin distance / inter-eye dist.   (uses MediaPipe depth z; experimental)"""
    lm = np.asarray(lm, dtype=float)
    fh = _d(lm, 10, 152); iod = _d(lm, 33, 263)
    if fh < 1e-6 or iod < 1e-6:
        return {k: float("nan") for k in FEATURE_COLUMNS}
    inner_w = _d(lm, 78, 308)
    f = {"mar": _d(lm, 13, 14) / inner_w if inner_w > 1e-6 else float("nan"),
         "outer_open": _d(lm, 0, 17) / fh,
         "inner_open": _d(lm, 13, 14) / fh,
         "chin_nose": _d(lm, 2, 152) / iod,
         "mouth_w": _d(lm, 61, 291) / iod,
         "lipchin3d": _d(lm, 17, 152, 3 if lm.shape[1] > 2 else 2) / iod}
    return f
