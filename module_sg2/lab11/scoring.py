"""Scoring for the Lab 11 comparison. Pure Python, so CI can test it without a camera.

``rows`` is one dict per frame: t, valid, closed, blink, closure_s, signal (openness).
``segments`` are the labels from record_clip.py: open / closed / blink / ignore.
"""

from __future__ import annotations


def ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def prf(tp: int, fp: int, fn: int) -> dict:
    p, r = ratio(tp, tp + fp), ratio(tp, tp + fn)
    return {"precision": p, "recall": r, "f1": ratio(2 * tp, 2 * tp + fp + fn)}


def auc(open_vals: list[float], closed_vals: list[float]) -> float | None:
    """P(a random open frame scores above a random closed one). 1 = separable, 0.5 = chance.

    Independent of any threshold, so it tells a bad threshold apart from a bad signal.
    """
    if not open_vals or not closed_vals:
        return None
    ranked = sorted([(v, 1) for v in open_vals] + [(v, 0) for v in closed_vals])
    rank_sum, i = 0.0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        rank_sum += sum(lab for _, lab in ranked[i:j]) * (i + 1 + j) / 2
        i = j
    n, m = len(open_vals), len(closed_vals)
    return (rank_sum - n * (n + 1) / 2) / (n * m)


def score(rows: list[dict], segments: list[dict], margin: float, blink_window: float = 1.6) -> dict:
    """Frame-level CLOSED detection, sustained closures, cued blinks, per-condition errors."""
    tp = fp = fn = tn = open_lost = closed_lost = 0
    opens, closeds = [], []
    conditions: dict[str, list[int]] = {}
    closures = []
    hits = cues = blink_events = 0
    for seg in segments:
        inside = [r for r in rows if seg["start_s"] <= r["t"] < seg["end_s"]]
        if seg["label"] == "blink":
            for c in seg["cues_s"]:
                cues += 1
                hits += any(r["blink"] for r in rows if c <= r["t"] < c + blink_window)
            lo, hi = seg["cues_s"][0], seg["cues_s"][-1] + blink_window
            blink_events += sum(r["blink"] for r in rows if lo <= r["t"] < hi)
            continue
        if seg["label"] not in ("open", "closed"):
            continue
        scored = [r for r in inside if r["t"] >= seg["start_s"] + margin]
        if seg["label"] == "closed":
            for r in scored:
                if r["valid"]:
                    closeds.append(r["signal"])
                else:
                    closed_lost += 1
                hit = r["valid"] and r["closed"]
                tp += hit
                fn += not hit               # a lost face during a closure is a missed closure
            closures.append({"start_s": seg["start_s"], "prompted_s": seg["end_s"] - seg["start_s"],
                             "measured_s": max((r["closure_s"] for r in inside), default=0.0)})
        else:
            c = conditions.setdefault(seg.get("condition", "frontal"), [0, 0, 0])
            for r in scored:
                c[2] += 1
                if not r["valid"]:
                    open_lost += 1
                    c[1] += 1
                    continue
                opens.append(r["signal"])
                fp += r["closed"]
                tn += not r["closed"]
                c[0] += r["closed"]
    n = tp + fp + fn + tn + open_lost
    return {
        "closed_frames": {**prf(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                          "accuracy": ratio(tp + tn, tp + fp + fn + tn)},
        "auc": auc(opens, closeds),
        "face_found": ratio(n - open_lost - closed_lost, n),
        "closures": closures,
        # Found = followed without a break for most of the prompted time (reaction time allowed).
        "closures_detected": sum(c["measured_s"] >= 0.6 * c["prompted_s"] for c in closures),
        "blinks": {"cued": cues, "detected": hits, "events": blink_events,
                   "recall": ratio(hits, cues), "precision": ratio(hits, max(hits, blink_events))},
        "by_condition": {k: {"false_closed": ratio(a, n_ - lost), "face_lost": ratio(lost, n_),
                             "frames": n_} for k, (a, lost, n_) in conditions.items()},
    }


def failures(rows: list[dict], segments: list[dict], margin: float, min_frames: int = 3) -> list:
    """Runs of at least ``min_frames`` consecutive wrong frames, longest first."""
    out: list[dict] = []
    for seg in segments:
        if seg["label"] not in ("open", "closed"):
            continue
        run: list[dict] = []
        kind = ""
        for r in [r for r in rows if seg["start_s"] + margin <= r["t"] < seg["end_s"]] + [None]:
            k = ""
            if r is not None:
                if not r["valid"]:
                    k = "face lost"
                elif r["closed"] != (seg["label"] == "closed"):
                    k = "said CLOSED, was open" if r["closed"] else "said OPEN, was closed"
            if k != kind:
                if kind and len(run) >= min_frames:
                    sig = [x["signal"] for x in run if x["signal"] is not None]
                    out.append({"error": kind, "condition": seg.get("condition", "frontal"),
                                "start_s": round(run[0]["t"], 2), "end_s": round(run[-1]["t"], 2),
                                "frames": len(run), "mid_frame": run[len(run) // 2]["frame_id"],
                                "mean_signal": round(sum(sig) / len(sig), 3) if sig else None})
                run, kind = [], k
            if k:
                run.append(r)
    return sorted(out, key=lambda f: -f["frames"])
