"""Builds the right streaming detector from the saved configs (used by demo.py and predict_frames.py)."""
import json
from pathlib import Path
from detectors import RuleDetector, WindowDetector
from window_clf import LinearModel, win_features, SERIES

ROOT = Path(__file__).resolve().parents[1]


def build_detector(name):
    """name: 'A' (original MAR rule), 'B' (tuned outer-lip rule) or 'C' (window classifier).
    Returns (detector, extract) where extract(feature_dict) -> value/vector passed to detector.update."""
    if name == "A":
        return RuleDetector(0.60, 1.5), (lambda f: f["mar"])
    if name == "B":
        c = json.load(open(ROOT / "configs/config_b.json"))
        return RuleDetector(c["T"], c["P"], c["gap"], c["smooth"]), (lambda f: f[c["feature"]])
    if name == "C":
        c = json.load(open(ROOT / "configs/config_c.json"))
        model = LinearModel(ROOT / c["model_file"])
        det = WindowDetector(model, c["W"], c["stride"], c["p_thr"], c["k"], c["series"], win_features)
        return det, (lambda f: [f[s] for s in c["series"]])
    raise ValueError(name)


DESCRIPTIONS = {"A": "A baseline: MAR > 0.60 for 1.5 s",
                "B": "B tuned rule: outer-lip opening/face height > T for P s (see configs/config_b.json)",
                "C": "C window classifier (see configs/config_c.json)"}


def plot_info(name):
    """(feature drawn in the trace, threshold line or None, y-axis maximum)"""
    if name == "A":
        return "mar", 0.60, 0.8
    if name == "B":
        c = json.load(open(ROOT / "configs/config_b.json")); return c["feature"], c["T"], 0.4
    return "outer_open", None, 0.4


SHORT = {"A": "Config A: MAR rule (baseline)", "B": "Config B: lip-opening rule", "C": "Config C: window classifier"}
