"""Config C: logistic regression on short windows of several mouth measures (real-data version)."""
import json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

SERIES = ["mar", "outer_open", "inner_open", "chin_nose", "mouth_w"]
RUN_REF = 0.15            # reference level for 'mouth clearly open' run features (outer_open units)


def clean(df):
    X = df[SERIES].copy()
    return X.ffill().fillna(0.0).values        # causal: lost-face frames repeat the last valid value


def win_features(X, fps=30.0):
    """X: (n_frames, 5) window of SERIES. Returns feature vector."""
    f = []
    for j in range(X.shape[1]):
        f += [X[:, j].mean(), X[:, j].max(), X[:, j].std()]
    o = X[:, SERIES.index("outer_open")] > RUN_REF
    run = best = 0
    for v in o:
        run = run + 1 if v else 0; best = max(best, run)
    f += [o.mean(), best / fps, float(np.abs(np.diff(o.astype(int))).sum())]
    return f


def windows(df, W, stride, fps=30.0):
    X = clean(df); w, s = int(round(W * fps)), max(1, int(round(stride * fps))); ts = df.timestamp.values
    out = []
    for a in range(0, len(X) - w + 1, s):
        out.append((ts[a], ts[a + w - 1], win_features(X[a:a + w], fps)))
    return out


def label_window(t0, t1, start, end):
    if start is None or np.isnan(start): return 0
    ov = max(0.0, min(t1, end) - max(t0, start)) / (t1 - t0)
    return 1 if ov >= 0.5 else (-1 if ov > 0 else 0)       # -1 = ambiguous, ignored in training


def make_model(C=0.3):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, class_weight="balanced", max_iter=3000))


def alerts_from_probs(wins, probs, p_thr, k):
    run, out, alerting = 0, [], False
    for (t0, t1, _), p in zip(wins, probs):
        if p >= p_thr:
            run += 1
            if run >= k and not alerting: out.append(float(t1)); alerting = True
        else:
            run, alerting = 0, False
    return out


class LinearModel:
    """Logistic regression stored as plain JSON (scaler mean/scale + coef + intercept): no scikit-learn needed to run it."""
    def __init__(self, path):
        d = json.load(open(path)); self.mean = np.array(d["mean"]); self.scale = np.array(d["scale"])
        self.coef = np.array(d["coef"]); self.b = float(d["intercept"])

    def predict_proba(self, X):
        z = ((np.asarray(X, float) - self.mean) / self.scale) @ self.coef + self.b
        p = 1.0 / (1.0 + np.exp(-z)); return np.column_stack([1 - p, p])


def export_model(pipe, path):
    sc, clf = pipe[0], pipe[1]
    json.dump(dict(mean=sc.mean_.tolist(), scale=sc.scale_.tolist(), coef=clf.coef_[0].tolist(),
                   intercept=float(clf.intercept_[0])), open(path, "w"))
