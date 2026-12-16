"""Streaming (frame-by-frame) detectors used by the live demo and predict_frames.py.
They reproduce exactly what src/event_eval.py evaluates offline, and are TIME-based, so they also behave
correctly when a webcam delivers fewer (or uneven) frames per second.  The models were built on 30 fps video.
update(timestamp_s, measures) -> (yawn_cue 0/1, confidence 0..1)"""
from collections import deque
import numpy as np

REF_FPS = 30.0


class RuleDetector:
    """Configs A and B: median-smoothed score > T for >= P seconds (dips shorter than `gap` s tolerated).
    `smooth` is given in frames at 30 fps (9 = 0.3 s) and applied as a time window, so it adapts to the real frame rate."""
    def __init__(self, T, P, gap=0.0, smooth=1):
        self.T, self.P, self.gap = T, P, gap
        self.win = max(smooth, 1) / REF_FPS - 0.01
        self.buf = deque(); self.open_since = self.last_above = None; self.alerting = False

    def update(self, t, value):
        v = 0.0 if value is None or np.isnan(value) else float(value)
        self.buf.append((t, v))
        while self.buf and self.buf[0][0] <= t - self.win - 1e-9: self.buf.popleft()
        s = float(np.median([x for _, x in self.buf]))
        if s > self.T:
            if self.open_since is None: self.open_since = t
            self.last_above = t
        elif self.open_since is not None and t - self.last_above > self.gap:
            self.open_since, self.alerting = None, False
        if self.open_since is not None and not self.alerting and self.last_above - self.open_since >= self.P:
            self.alerting = True
        conf = float(min(1.0, 0.5 + (s - self.T) / self.T)) if self.alerting else 0.0
        return int(self.alerting), conf


class WindowDetector:
    """Config C: every stride the last W seconds of measures are resampled to 30 fps and classified;
    an alert starts after k positive windows in a row."""
    def __init__(self, model, W, stride, p_thr, k, series_order, win_features, fps=REF_FPS):
        self.m, self.p, self.k, self.feat = model, p_thr, k, win_features
        self.n = int(round(W * fps)); self.step = max(1, int(round(stride * fps))) / fps
        self.t, self.v = deque(), deque(); self.last = np.zeros(len(series_order))
        self.next_eval = None; self.run = 0; self.prob = 0.0; self.alerting = False

    def _classify(self, t_end):
        ts = np.array(self.t); V = np.array(self.v)
        grid = t_end - (self.n - 1 - np.arange(self.n)) / REF_FPS
        idx = np.clip(np.searchsorted(ts, grid + 1e-9, side="right") - 1, 0, len(ts) - 1)   # hold the last sample at or before each grid time
        self.prob = float(self.m.predict_proba([self.feat(V[idx], REF_FPS)])[0, 1])
        if self.prob >= self.p:
            self.run += 1
            if self.run >= self.k: self.alerting = True
        else:
            self.run, self.alerting = 0, False

    def update(self, t, vec):
        v = np.asarray(vec, float); v = np.where(np.isnan(v), self.last, v); self.last = v     # causal fill of lost-face frames
        self.t.append(t); self.v.append(v)
        if self.next_eval is None: self.next_eval = t + (self.n - 1) / REF_FPS
        while t >= self.next_eval - 1e-6:
            self._classify(self.next_eval); self.next_eval += self.step
        horizon = t - (self.n / REF_FPS) - 1.0
        while len(self.t) > 2 and self.t[1] < horizon: self.t.popleft(); self.v.popleft()
        return int(self.alerting), (self.prob if self.alerting else 0.0)
