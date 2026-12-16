"""Quick check that the camera, MediaPipe and the mouth measures work, and what YOUR values look like.
  python tools/test_frontend.py                 (webcam 0)
  python tools/test_frontend.py clip.avi        (a video file instead)
It asks for 'mouth closed', then 'mouth wide open (yawn)', records 1.5 s each and prints the MEDIAN and MAX of each measure.
Real-data reference (YawDD, 10 people): outer_open is about 0.10-0.12 with the mouth closed and 0.14-0.23 (median) during a yawn;
Config B fires when it stays above 0.20 for 0.5 s. Your own values depend on your face and camera angle."""
import sys
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from features import frame_features
from landmarker import make_mesh

src = sys.argv[1] if len(sys.argv) > 1 else 0
cap = cv2.VideoCapture(src)
if not cap.isOpened(): sys.exit(f"Cannot open source {src!r}")
mesh = make_mesh()
for label in ["MOUTH CLOSED", "MOUTH WIDE OPEN (like a yawn)"]:
    input(f"\nGet ready: {label}. Press Enter, then hold it for 1.5 seconds...")
    vals = {"mar": [], "outer_open": []}; n = 0
    while n < 45:                                   # about 1.5 s at 30 fps
        ok, fr = cap.read()
        if not ok: break
        n += 1; r = mesh.process(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        if r.multi_face_landmarks:
            lm = np.array([[p.x * fr.shape[1], p.y * fr.shape[0], p.z * fr.shape[1]] for p in r.multi_face_landmarks[0].landmark])
            f = frame_features(lm)
            for k in vals: vals[k].append(f[k])
    if not vals["mar"]: print("  NO FACE FOUND - check lighting / distance"); continue
    for k, v in vals.items(): print(f"  {label}: {k:10s} median {np.nanmedian(v):.2f}   max {np.nanmax(v):.2f}")
