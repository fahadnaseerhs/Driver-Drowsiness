"""Video -> per-frame feature CSV (the SG1->SG3 input format).
  one video : python tools/extract_landmarks.py clip.avi data/features/clip.csv
  a folder  : python tools/extract_landmarks.py videos/ data/features/
Needs opencv-python + mediapipe==0.10.21.  Output columns:
frame_id,timestamp,mar,outer_open,inner_open,chin_nose,mouth_w,lipchin3d,face_detected"""
import sys, csv, glob, os
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from features import frame_features, FEATURE_COLUMNS
from landmarker import make_mesh


def extract(video, out_csv):
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    mesh = make_mesh()
    n = det = 0
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["frame_id", "timestamp"] + FEATURE_COLUMNS + ["face_detected"])
        while True:
            ok, fr = cap.read()
            if not ok: break
            r = mesh.process(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            if r.multi_face_landmarks:
                lm = np.array([[p.x * fr.shape[1], p.y * fr.shape[0], p.z * fr.shape[1]] for p in r.multi_face_landmarks[0].landmark])
                ft = frame_features(lm); d = 1; det += 1
            else:
                ft = {k: float("nan") for k in FEATURE_COLUMNS}; d = 0
            w.writerow([n, round(n / fps, 4)] + [ft[k] for k in FEATURE_COLUMNS] + [d]); n += 1
    print(f"{os.path.basename(video)}: {n} frames, face found in {det / max(n, 1):.0%}")


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    if os.path.isdir(src):
        os.makedirs(dst, exist_ok=True)
        for v in sorted(glob.glob(os.path.join(src, "*.avi")) + glob.glob(os.path.join(src, "*.mp4"))):
            extract(v, os.path.join(dst, Path(v).stem.replace("&", "and") + ".csv"))
    else:
        extract(src, dst)
