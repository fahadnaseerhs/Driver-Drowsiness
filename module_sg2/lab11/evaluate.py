"""Compare the three SG-2 methods on the same real clips and write the Lab 11 tables.

    python module_sg2/lab11/evaluate.py                                # all recorded test clips
    python module_sg2/lab11/evaluate.py --manifest datasets/manifests/<name>.json --out <dir>

Same clips, same frames and same thresholds file for every method. Each method runs in its
own process, so the memory figure belongs to that method alone.

Writes results.md, results.json, failures.csv and example pictures of the failures.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from module_sg2.lab11.methods import METHODS, Method  # noqa: E402
from module_sg2.lab11.scoring import failures, prf, ratio, score, score_events  # noqa: E402

OUT = ROOT / "module_sg2" / "results" / "lab11"
WARMUP = 30
SWEEP = {"ear": (0.13, 0.15, 0.17, 0.19, 0.21, 0.23, 0.25),      # openness below this = closed
         "blink": (0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75),    # openness = 1 - blink score
         "dlib": (0.13, 0.15, 0.17, 0.19, 0.21, 0.25, 0.29)}


def peak_memory_mb() -> float:
    """Peak resident memory of this process."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                        *[(f"f{i}", ctypes.c_size_t) for i in range(8)]]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        get = ctypes.windll.kernel32.K32GetProcessMemoryInfo
        get.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        if not get(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            raise ctypes.WinError()
        return c.f0 / 1e6                                # f0 = PeakWorkingSetSize
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3


def worker(key: str, clips: list[str], out: Path) -> None:
    """Run one method over the clips (child process)."""
    import cv2  # noqa: F401  (counted in the baseline, every method needs it)

    from common.video import VideoFileSource

    runs, ms = [], []
    for k, clip in enumerate(clips):
        if k == 0:                                       # baseline: decoder open, no model yet
            next(iter(VideoFileSource(clip)))
            base = peak_memory_mb()
        method, rows = Method(key), []
        for frame in VideoFileSource(clip):
            t0 = time.perf_counter()
            _, eye, scr = method.process(frame)
            dt = (time.perf_counter() - t0) * 1000
            if frame.frame_id >= WARMUP:
                ms.append(dt)
            rows.append({"frame_id": frame.frame_id, "t": frame.timestamp, "valid": eye.valid,
                         "closed": eye.eye_state.value == "CLOSED", "blink": eye.blink_event,
                         "closure_s": eye.closure_duration_s, "signal": method.signal(eye, scr)})
        method.close()
        runs.append(rows)
    out.write_text(json.dumps({"runs": runs, "ms": ms, "base_mb": base,
                               "peak_mb": peak_memory_mb()}), encoding="utf-8")


def pool(scores: list[dict], events: list[dict]) -> dict:
    """Add up the clips (counts are summed, not averaged)."""
    f = {k: sum(s["closed_frames"][k] for s in scores) for k in ("tp", "fp", "fn", "tn")}
    out = {"closed_frames": {**f, **prf(f["tp"], f["fp"], f["fn"]),
                             "accuracy": ratio(f["tp"] + f["tn"], sum(f.values()))},
           "auc_min": min((s["auc"] for s in scores if s["auc"] is not None), default=None),
           "face_found": statistics.fmean(s["face_found"] for s in scores)}
    for kind in ("blinks", "long"):
        if events:
            e = {k: sum(x[kind][k] for x in events) for k in ("true", "found", "false")}
            out[kind] = {**e, **prf(e["found"], e["false"], e["true"] - e["found"])}
    return out


def sweep(key: str, runs: list[list[dict]], truths: list[dict]) -> list[list[float]]:
    """Frame F1 at other thresholds (no hysteresis). For understanding, never for choosing."""
    out = []
    for limit in SWEEP[key]:
        tp = fp = fn = 0
        for rows, truth in zip(runs, truths, strict=True):
            cut = [{**r, "closed": r["signal"] is not None and r["signal"] < limit} for r in rows]
            f = score(cut, truth["segments"], truth["margin_s"])["closed_frames"]
            tp, fp, fn = tp + f["tp"], fp + f["fp"], fn + f["fn"]
        out.append([limit, prf(tp, fp, fn)["f1"]])
    return out


def num(v, digits: int = 2) -> str:
    return "n/a" if v is None else f"{v:.{digits}f}"


def report(results: dict, clips: list[dict], env: dict, note: str) -> str:
    lines = ["# SG-2 Lab 11: measured results", "",
             "Generated by `module_sg2/lab11/evaluate.py`. Do not edit by hand.", ""]
    if note:
        lines += [f"> **{note}**", ""]
    lines += ["Clips: " + "; ".join(f"`{c['file']}` ({c['duration_s']} s, {c['subject']})"
                                    for c in clips), "",
              f"Hardware: {env['cpu']}, {env['ram_gb']} GB RAM, no GPU used, {env['os']}, "
              f"Python {env['python']}", "", "## Accuracy per frame", "",
              "CLOSED is the positive class. Lost faces during a closure count as missed.", "",
              "| Method | Precision | Recall | F1 | Accuracy | AUC (worst clip) | Face found |",
              "|---|---|---|---|---|---|---|"]
    for k, r in results.items():
        p, f = r["pooled"], r["pooled"]["closed_frames"]
        lines.append(f"| {METHODS[k]} | {num(f['precision'])} | {num(f['recall'])} | "
                     f"**{num(f['f1'])}** | {num(f['accuracy'])} | {num(p['auc_min'])} | "
                     f"{p['face_found'] * 100:.0f} % |")
    if all("blinks" in r["pooled"] for r in results.values()):
        lines += ["", "## Blinks and long closures", "",
                  "Long = at least 1 s. A false long closure is what would wake an alert driver.", "",
                  "| Method | Blinks found | False blinks | Blink F1 | Long closures found | "
                  "False long closures |", "|---|---|---|---|---|---|"]
        for k, r in results.items():
            b, c = r["pooled"]["blinks"], r["pooled"]["long"]
            lines.append(f"| {METHODS[k]} | {b['found']}/{b['true']} | {b['false']} | "
                         f"**{num(b['f1'])}** | {c['found']}/{c['true']} | {c['false']} |")
    if len(clips) > 1:
        lines += ["", "## Per person (frame F1)", "",
                  "| Method | " + " | ".join(c["subject"] for c in clips) + " |",
                  "|---" * (len(clips) + 1) + "|"]
        for k, r in results.items():
            lines.append(f"| {METHODS[k]} | " + " | ".join(
                num(s["closed_frames"]["f1"]) for s in r["clips"]) + " |")
    if any(r["prompt_f1"] is not None for r in results.values()):
        lines += ["", "## Same runs scored against the prompt times", "",
                  "Kept for openness. These labels are wrong where a person reacted late or opened "
                  "the eyes early, so every method loses points for correct answers.", "",
                  "| Method | Frame F1 |", "|---|---|"]
        lines += [f"| {METHODS[k]} | {num(r['prompt_f1'])} |" for k, r in results.items()]
    lines += ["", "## How much the threshold matters (frame F1)", "",
              "Computed afterwards on these same clips, so it explains the result above. It must "
              "not be used to pick a threshold and then quoted as accuracy. Values are the "
              "openness limit: EAR, or 1 - blink score.", "", "| Method | Used | F1 at other limits |",
              "|---|---|---|"]
    used = {"ear": "0.21", "blink": "0.65", "dlib": "0.29"}
    lines += [f"| {METHODS[k]} | {used[k]} | "
              + ", ".join(f"{t:.2f}: {num(f1)}" for t, f1 in r["sweep"]) + " |"
              for k, r in results.items()]
    lines += ["", "## Speed and memory", "",
              "| Method | Mean ms | Median ms | p95 ms | FPS | Memory added by the method | "
              "Process peak |", "|---|---|---|---|---|---|---|"]
    for k, r in results.items():
        s = r["speed"]
        lines.append(f"| {METHODS[k]} | {s['mean']:.1f} | {s['median']:.1f} | {s['p95']:.1f} | "
                     f"{1000 / s['mean']:.0f} | {s['added_mb']:.0f} MB | {s['peak_mb']:.0f} MB |")
    lines += ["", "## Open eyes wrongly called CLOSED, by situation", ""]
    conds = sorted({c for r in results.values() for s in r["clips"] for c in s["by_condition"]})
    lines += ["| Method | " + " | ".join(conds) + " |", "|---" * (len(conds) + 1) + "|"]
    for k, r in results.items():
        cells = []
        for c in conds:
            got = [s["by_condition"][c] for s in r["clips"] if c in s["by_condition"]]
            seen = sum(g["frames"] * (1 - g["face_lost"]) for g in got)
            wrong = sum((g["false_closed"] or 0) * g["frames"] * (1 - g["face_lost"]) for g in got)
            total = sum(g["frames"] for g in got)
            cells.append((f"{100 * wrong / seen:.0f} %" if seen else "n/a")
                         + (f" (face lost {100 * (1 - seen / total):.0f} %)"
                            if total and seen < 0.995 * total else ""))
        lines.append(f"| {METHODS[k]} | " + " | ".join(cells) + " |")
    lines += ["", "## Failure cases (longest first)", "",
              "| Method | Clip | Time | What happened | Situation | Mean signal |",
              "|---|---|---|---|---|---|"]
    for k, r in results.items():
        for f in r["failures"][:5]:
            lines.append(f"| {METHODS[k]} | {f['clip']} | {f['start_s']}-{f['end_s']} s | "
                         f"{f['error']} | {f['condition']} | {num(f['mean_signal'], 3)} |")
        if not r["failures"]:
            lines.append(f"| {METHODS[k]} | - | - | none of 3 frames or longer | - | - |")
    return "\n".join(lines) + "\n"


def save_pictures(results: dict, clips: list[dict], out: Path) -> None:
    """Eye close-ups of the worst failures, kept beside the clips (git-ignored)."""
    import cv2

    by_name = {Path(c["file"]).stem: c for c in clips}
    for k, r in results.items():
        for i, f in enumerate(r["failures"][:5], 1):
            cap = cv2.VideoCapture(str(clip_path(by_name[f["clip"]])))
            cap.set(cv2.CAP_PROP_POS_FRAMES, f["mid_frame"])
            ok, img = cap.read()
            cap.release()
            if ok:
                out.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(out / f"{k}_{i}_{f['clip']}_{f['start_s']}s.jpg"), img)


def clip_path(clip: dict) -> Path:
    """Manifest paths are relative to datasets/, or to the repo root."""
    p = ROOT / "datasets" / clip["file"]
    return p if p.exists() else ROOT / clip["file"]


def environment() -> dict:
    sys.path.insert(0, str(ROOT / "module_sg2" / "midterm" / "code"))
    from benchmark import cpu_name

    ram = None
    if sys.platform == "win32":
        import ctypes

        kb = ctypes.c_ulonglong()
        ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb))
        ram = round(kb.value / 1024 / 1024)
    elif hasattr(os, "sysconf"):
        ram = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30)
    return {"cpu": cpu_name(), "ram_gb": ram, "python": platform.python_version(),
            "os": f"{platform.system()} {platform.version()}"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="SG-2 Lab 11 method comparison")
    ap.add_argument("--manifest", type=Path, action="append")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    ap.add_argument("--clip", action="append", help=argparse.SUPPRESS)
    ap.add_argument("--worker-out", type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.worker:
        worker(args.worker, args.clip, args.worker_out)
        return 0

    manifests = args.manifest
    if not manifests:
        manifests = [p for p in sorted((ROOT / "datasets" / "manifests").glob("sg2_lab11_*.json"))
                     if json.loads(p.read_text(encoding="utf-8"))["split"] == "test"]
    docs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in manifests]
    clips = [c for d in docs for c in d["clips"] if clip_path(c).exists()]
    if not clips:
        print("[SG-2] no recorded test clip found. Record one first:\n"
              "  python module_sg2/lab11/record_clip.py --subject anss", file=sys.stderr)
        return 2
    note = " ".join(d["warning"] for d in docs if d.get("warning"))

    results: dict[str, dict] = {}
    for key in METHODS:
        print(f"[SG-2] {METHODS[key]} ...")
        with tempfile.TemporaryDirectory() as tmp:
            got = Path(tmp) / "run.json"
            cmd = [sys.executable, str(Path(__file__).resolve()), "--worker", key,
                   "--worker-out", str(got)]
            for c in clips:
                cmd += ["--clip", str(clip_path(c))]
            done = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
            if done.returncode:
                print(done.stderr[-2000:], file=sys.stderr)
                return 1
            raw = json.loads(got.read_text(encoding="utf-8"))
        scores, fails, events, prompt = [], [], [], []
        for c, rows in zip(clips, raw["runs"], strict=True):
            truth = c.get("sg2_visual", c["sg2"])
            scores.append(score(rows, truth["segments"], truth["margin_s"]))
            if "sg2_visual" in c:
                events.append(score_events(rows, truth))
                prompt.append(score(rows, c["sg2"]["segments"], c["sg2"]["margin_s"]))
            fails += [{"clip": Path(c["file"]).stem, **f}
                      for f in failures(rows, truth["segments"], truth["margin_s"])]
        ms = sorted(raw["ms"])
        results[key] = {
            "name": METHODS[key], "pooled": pool(scores, events), "clips": scores,
            "events": events,
            "sweep": sweep(key, raw["runs"], [c.get("sg2_visual", c["sg2"]) for c in clips]),
            "prompt_f1": pool(prompt, [])["closed_frames"]["f1"] if prompt else None,
            "failures": sorted(fails, key=lambda f: -f["frames"]),
            "speed": {"mean": statistics.fmean(ms), "median": statistics.median(ms),
                      "p95": ms[round(0.95 * (len(ms) - 1))], "frames": len(ms),
                      "added_mb": raw["peak_mb"] - raw["base_mb"], "peak_mb": raw["peak_mb"]}}

    env = environment()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(
        json.dumps({"env": env, "warning": note, "results": results}, indent=1) + "\n",
        encoding="utf-8")
    text = report(results, clips, env, note)
    (args.out / "results.md").write_text(text, encoding="utf-8")
    with open(args.out / "failures.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "clip", "start_s", "end_s", "frames", "error", "condition",
                    "mean_signal"])
        for k, r in results.items():
            for f in r["failures"]:
                w.writerow([k, f["clip"], f["start_s"], f["end_s"], f["frames"], f["error"],
                            f["condition"], f["mean_signal"]])
    save_pictures(results, clips, ROOT / "datasets" / "clips" / "sg2_lab11" / "failures")
    print("\n" + text + f"\n[SG-2] wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
