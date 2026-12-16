"""Check a yawn label by eye: one thumbnail per second, with the labelled yawn interval outlined in green.
  python tools/contact_sheet.py videos/2-MaleGlasses-Yawning.avi sheet.jpg            (uses data/labels.csv)
Open sheet.jpg: the green-outlined frames should show the yawn. If not, correct yawn_start/yawn_end in data/labels.csv."""
import sys, os
from pathlib import Path
import cv2, numpy as np, pandas as pd
video, out = sys.argv[1], sys.argv[2]
lab = pd.read_csv(Path(__file__).resolve().parents[1] / "data/labels.csv"); name = Path(video).stem.replace("&", "and")
row = lab[lab.clip_id == name]; start, end = (row.iloc[0].yawn_start, row.iloc[0].yawn_end) if len(row) else (np.nan, np.nan)
cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 30; n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); tiles = []
for t in np.arange(0, n / fps, 1.0):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps)); ok, fr = cap.read()
    if not ok: break
    fr = cv2.resize(fr, (240, 180)); cv2.putText(fr, f"{t:.0f}s", (4, 18), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2)
    if start == start and start <= t <= end: cv2.rectangle(fr, (0, 0), (239, 179), (0, 255, 0), 4)
    tiles.append(fr)
cols = 6; rows = (len(tiles) + cols - 1) // cols; tiles += [np.zeros_like(tiles[0])] * (rows * cols - len(tiles))
cv2.imwrite(out, np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(rows)])); print("wrote", out, f"(labelled yawn: {start}-{end} s)")
