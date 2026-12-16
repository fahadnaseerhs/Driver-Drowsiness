"""Event-level, leave-one-person-out (LOPO) evaluation on real labelled videos.
An alert is a TRUE POSITIVE if it falls inside [yawn_start-0.5 s, yawn_end+1.0 s] of a labelled yawn
(one TP per yawn, extra alerts inside the same yawn are ignored).  Any other alert is a FALSE ALARM.
So talking / normal videos, and talking inside yawn videos, all count against the detector."""
import itertools, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRE, POST = 0.5, 1.0


def load_videos(root=ROOT / "data"):
    lab = pd.read_csv(root / "labels.csv")
    vids = {}
    for _, r in lab.iterrows():
        d = pd.read_csv(root / "features" / f"{r.clip_id}.csv")
        vids[r.clip_id] = dict(df=d, person=r.subject, kind=r.kind, label=int(r.label), cond=r.condition,
                               start=r.yawn_start, end=r.yawn_end, dur=float(d.timestamp.iloc[-1]))
    return lab, vids


# ---------------- geometric rule (Configs A and B) ----------------
def causal_median(x, k):
    return x if k <= 1 else pd.Series(x).rolling(k, min_periods=1).median().values


def rule_alerts(score, ts, T, P, gap=0.0, smooth=1):
    """Alert onset times. Mouth 'open' while smoothed score > T; open state survives dips shorter than `gap` s;
    alert fires once the mouth has been open for >= P seconds. Lost-face (NaN) frames count as a dip."""
    s = causal_median(np.where(np.isnan(score), 0.0, score), smooth)
    open_since, last_above, alerting, out = None, None, False, []
    for t, v in zip(ts, s):
        if v > T:
            if open_since is None: open_since = t
            last_above = t
        elif open_since is not None and t - last_above > gap:
            open_since, alerting = None, False
        if open_since is not None and not alerting and last_above - open_since >= P:
            alerting = True; out.append(float(t))
    return out


# ---------------- scoring ----------------
def score_video(v, alerts):
    if v["label"] == 1:
        hit = [a for a in alerts if v["start"] - PRE <= a <= v["end"] + POST]
        tp = 1 if hit else 0
        fa = len([a for a in alerts if not (v["start"] - PRE <= a <= v["end"] + POST)])
        delay = (min(hit) - v["start"]) if hit else np.nan
        return tp, fa, delay
    return 0, len(alerts), np.nan


def summarize(vids, alerts_by_video, names=None):
    names = names or list(vids)
    tp = fa = 0; delays = []; n_yawn = 0; minutes = 0.0; kinds = {}
    for n in names:
        v = vids[n]; a, b, d = score_video(v, alerts_by_video[n])
        tp += a; fa += b; n_yawn += v["label"]; minutes += v["dur"] / 60
        if not np.isnan(d): delays.append(d)
        kinds[v["kind"]] = kinds.get(v["kind"], 0) + b
    rec = tp / n_yawn if n_yawn else 0.0
    prec = tp / (tp + fa) if tp + fa else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return dict(yawns=n_yawn, TP=tp, FN=n_yawn - tp, FA=fa, recall=rec, precision=prec, f1=f1,
                FA_per_min=fa / minutes if minutes else 0.0,
                mean_delay_s=float(np.mean(delays)) if delays else np.nan, FA_by_kind=kinds)


# ---------------- LOPO tuning for a rule ----------------
def grid_alerts(vids, feature, grid):
    """alerts[param_tuple][video] for every parameter combination (computed once)."""
    out = {}
    for params in grid:
        T, P, gap, sm = params
        out[params] = {n: rule_alerts(v["df"][feature].values, v["df"].timestamp.values, T, P, gap, sm) for n, v in vids.items()}
    return out


def lopo_rule(vids, feature, grid, objective="f1"):
    cache = grid_alerts(vids, feature, grid)
    persons = sorted({v["person"] for v in vids.values()})
    final_alerts, chosen = {}, {}
    for p in persons:
        train = [n for n, v in vids.items() if v["person"] != p]; test = [n for n, v in vids.items() if v["person"] == p]
        best = max(grid, key=lambda g: (summarize(vids, cache[g], train)["f1"], -summarize(vids, cache[g], train)["FA"], -g[1]))
        chosen[p] = best
        for n in test: final_alerts[n] = cache[best][n]
    best_all = max(grid, key=lambda g: (summarize(vids, cache[g])["f1"], -summarize(vids, cache[g])["FA"], -g[1]))
    return final_alerts, chosen, best_all, cache
