"""Write the per-frame SG3 -> SG4 output file.
  python tools/predict_frames.py data/sample_sequence/sample_input.csv out.csv --config B
Output columns: frame_id, timestamp, yawn_cue (0/1), confidence (0..1)"""
import sys, argparse
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from runtime import build_detector
from features import FEATURE_COLUMNS

ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("output")
ap.add_argument("--config", default="B", choices=["A", "B", "C"]); a = ap.parse_args()
df = pd.read_csv(a.input); det, extract = build_detector(a.config); cue, conf = [], []
for _, r in df.iterrows():
    c, p = det.update(float(r.timestamp), extract({k: r[k] for k in FEATURE_COLUMNS})); cue.append(c); conf.append(round(p, 3))
pd.DataFrame(dict(frame_id=df.frame_id, timestamp=df.timestamp, yawn_cue=cue, confidence=conf)).to_csv(a.output, index=False)
print(f"wrote {a.output}: config {a.config}, {sum(cue)} of {len(cue)} frames flagged yawn")
