"""Full real-data evaluation: A, old B, tuned B, C  -> results/ + final configs/models.
Run:  python src/run_real_eval.py        (needs data_real/labels.csv and data_real/features/*.csv)"""
import itertools, json, sys
from pathlib import Path
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parent))
from event_eval import *
from window_clf import *

OUT = ROOT / "results"; OUT.mkdir(exist_ok=True)
lab, vids = load_videos(); persons = sorted({v["person"] for v in vids.values()})
rows, alerts_by_cfg = [], {}


def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def record(name, al, note):
    alerts_by_cfg[name] = al; s = summarize(vids, al); lo, hi = wilson(s["TP"], s["yawns"])
    rows.append(dict(config=name, yawns_caught=f"{s['TP']}/{s['yawns']}", recall=round(s["recall"], 2),
                     recall_95CI=f"{lo:.2f}-{hi:.2f}", false_alarms=s["FA"], FA_per_min=round(s["FA_per_min"], 2),
                     precision=round(s["precision"], 2), F1=round(s["f1"], 2),
                     mean_delay_s=round(s["mean_delay_s"], 2) if s["mean_delay_s"] == s["mean_delay_s"] else None, how_evaluated=note))
    print(f"{name:34s} {s['TP']}/{s['yawns']}  FA {s['FA']}  F1 {s['f1']:.2f}  delay {s['mean_delay_s']:.2f}")
    return s


ts = lambda n: vids[n]["df"].timestamp.values
# ---- A and fake-data B
record("A  baseline MAR>0.6, 1.5 s", {n: rule_alerts(v["df"].mar.values, ts(n), 0.6, 1.5) for n, v in vids.items()}, "fixed, no tuning")
record("B_old  MAR>0.5, 1.0 s (fake-data)", {n: rule_alerts(v["df"].mar.values, ts(n), 0.5, 1.0) for n, v in vids.items()}, "fixed, tuned on synthetic data")

# ---- tuned rules (LOPO): fixed 0.3 s smoothing, P >= 0.5 s for robustness; only threshold T and persistence P are tuned; ties prefer longer P
def lopo(feature, Tgrid):
    grid = list(itertools.product(Tgrid, [0.5, 0.75, 1.0, 1.5, 2.0], [0.0], [9]))   # smoothing 0.3 s + no gap fixed; tune only T and P
    cache = grid_alerts(vids, feature, grid); key = lambda names: (lambda g: (summarize(vids, cache[g], names)["f1"], -summarize(vids, cache[g], names)["FA"], g[1]))
    fa = {}
    for p in persons:
        tr = [n for n, v in vids.items() if v["person"] != p]; best = max(grid, key=key(tr))
        for n, v in vids.items():
            if v["person"] == p: fa[n] = cache[best][n]
    final = max(grid, key=key(list(vids)))
    return fa, final, cache
fa_mar, fin_mar, _ = lopo("mar", np.round(np.arange(0.08, 0.62, 0.04), 2))
record("B_mar  tuned rule on MAR", fa_mar, "leave-one-person-out")
fa_b, fin_b, cache_b = lopo("outer_open", np.round(np.arange(0.10, 0.25, 0.01), 2))
record("B  tuned rule on outer-lip opening", fa_b, "leave-one-person-out")
print("   final B (trained on all 10 people): T,P,gap,smooth =", fin_b)

# ---- Config C: nested LOPO
WS, CS, PT, KS = [1.0, 1.5, 2.0], [0.03, 0.3, 3.0], [0.7, 0.8, 0.85, 0.9, 0.95], [1, 2, 3, 4]
caches = {W: {n: windows(v["df"], W, 0.25) for n, v in vids.items()} for W in WS}
labw = {W: {n: [label_window(a, b, vids[n]["start"], vids[n]["end"]) for a, b, _ in caches[W][n]] for n in vids} for W in WS}
def fit(W, C, names):
    X = np.array([f for n in names for _, _, f in caches[W][n]]); y = np.array([l for n in names for l in labw[W][n]]); ok = y >= 0
    return make_model(C).fit(X[ok], y[ok])
pred = lambda m, W, n: m.predict_proba(np.array([f for _, _, f in caches[W][n]]))[:, 1]
outer = {}
for p in persons:
    others = [q for q in persons if q != p]; names = [n for n in vids if vids[n]["person"] != p]; inner = {}
    for W, C in itertools.product(WS, CS):
        pr = {}
        for q in others:
            m = fit(W, C, [n for n in vids if vids[n]["person"] not in (p, q)])
            for n in [n for n in vids if vids[n]["person"] == q]: pr[n] = pred(m, W, n)
        inner[(W, C)] = pr
    bs = best = None
    for (W, C), pt, k in itertools.product(inner, PT, KS):
        s = summarize(vids, {n: alerts_from_probs(caches[W][n], inner[(W, C)][n], pt, k) for n in names}, names)
        key = (s["f1"], -s["FA"], k)
        if bs is None or key > bs: bs, best = key, (W, C, pt, k)
    W, C, pt, k = best; m = fit(W, C, names)
    for n in [n for n in vids if vids[n]["person"] == p]: outer[n] = alerts_from_probs(caches[W][n], pred(m, W, n), pt, k)
record("C  window classifier (logistic reg.)", outer, "nested leave-one-person-out")

# final C: settings with best leave-one-person-out F1 on all people, then trained on all 10 people
best = None
for W, C in itertools.product(WS, CS):
    pr = {}
    for p in persons:
        m = fit(W, C, [n for n in vids if vids[n]["person"] != p])
        for n in [n for n in vids if vids[n]["person"] == p]: pr[n] = pred(m, W, n)
    for pt, k in itertools.product(PT, KS):
        s = summarize(vids, {n: alerts_from_probs(caches[W][n], pr[n], pt, k) for n in vids}); key = (s["f1"], -s["FA"], k, -W)
        if best is None or key > best[0]: best = (key, (W, C, pt, k), s)
W, C, pt, k = best[1]; print("   final C settings (W,C,p*,k) =", best[1], f"(its LOPO F1 {best[2]['f1']:.2f} is optimistic: chosen on the same 10 people)")
final_model = fit(W, C, list(vids)); export_model(final_model, ROOT / "models/yawn_window_clf.json")
json.dump(dict(name="B_tuned_outer_open", feature="outer_open", T=fin_b[0], P=fin_b[1], gap=fin_b[2], smooth=fin_b[3]), open(ROOT / "configs/config_b.json", "w"), indent=1)
json.dump(dict(name="C_window_classifier", W=W, stride=0.25, C=C, p_thr=pt, k=k, series=SERIES, model_file="models/yawn_window_clf.json"), open(ROOT / "configs/config_c.json", "w"), indent=1)

tab = pd.DataFrame(rows); tab.to_csv(OUT / "results_table.csv", index=False); (OUT / "results_table.md").write_text(tab.to_markdown(index=False))

# ---- breakdown by glasses condition and failure list
fl = []; cond = {}
for cfg in ["A  baseline MAR>0.6, 1.5 s", "B  tuned rule on outer-lip opening", "C  window classifier (logistic reg.)"]:
    for n, v in vids.items():
        tp, fa, dl = score_video(v, alerts_by_cfg[cfg][n])
        c = cond.setdefault((cfg[:1], v["cond"]), [0, 0, 0]); c[0] += v["label"]; c[1] += tp; c[2] += fa
        if fa or (v["label"] and not tp):
            fl.append(dict(config=cfg[:1], video=n, person=v["person"], condition=v["cond"], problem=("missed yawn" if v["label"] and not tp else "") + (f"{fa} false alarm(s) at {np.round(alerts_by_cfg[cfg][n], 1).tolist()} s" if fa else "")))
pd.DataFrame(fl).to_csv(OUT / "failure_cases.csv", index=False)
pd.DataFrame([dict(config=k[0], condition=k[1], yawns=v[0], caught=v[1], false_alarms=v[2]) for k, v in sorted(cond.items())]).to_csv(OUT / "by_condition.csv", index=False)

# ---- trace figure
fig, axs = plt.subplots(10, 3, figsize=(18, 28)); order = sorted(vids, key=lambda n: (vids[n]["person"], n))
for ax, n in zip(axs.flat, order):
    v = vids[n]; ax.plot(v["df"].timestamp, v["df"].outer_open, lw=.7)
    if v["label"]: ax.axvspan(v["start"], v["end"], color="g", alpha=.25)
    for a in alerts_by_cfg["B  tuned rule on outer-lip opening"][n]: ax.plot(a, .33, "rv", ms=7)
    for a in alerts_by_cfg["C  window classifier (logistic reg.)"][n]: ax.plot(a, .30, "b^", ms=7)
    ax.axhline(fin_b[0], c="r", lw=.5); ax.set_ylim(0, .38); ax.set_title(f"{v['person']} {v['kind']}", fontsize=8)
plt.suptitle("outer-lip opening / face height. green = labelled yawn, red v = B alert, blue ^ = C alert", y=.995); plt.tight_layout()
plt.savefig(OUT / "traces_B_C.png", dpi=55)
print("\n", tab[["config", "yawns_caught", "recall_95CI", "false_alarms", "FA_per_min", "F1", "mean_delay_s"]].to_string(index=False))
