"""One engine shared by tools/demo.py and tools/analyze_video.py:
landmarks -> measures -> detector (A / B / C) -> annotated frame, event list, report, per-frame CSV."""
import csv, time
from collections import deque
from pathlib import Path
import cv2, numpy as np
from runtime import build_detector, plot_info, DESCRIPTIONS, SHORT
from features import frame_features, FEATURE_COLUMNS
from overlay import draw_lips, draw_hud

NAN_FEATS = {k: float("nan") for k in FEATURE_COLUMNS}


class YawnSession:
    def __init__(self, config, use_mesh=True, live_print=False):
        self.config, self.live_print = config, live_print
        self.det, self.extract = build_detector(config); self.plot, self.thr, self.ymax = plot_info(config)
        self.mesh = None
        if use_mesh:
            from landmarker import make_mesh
            self.mesh = make_mesh()
        self.hist = deque(maxlen=4000); self.rows = []; self.events = []; self.cur = None; self.n = 0; self.found = 0; self.last_ts = 0.0

    def step(self, frame, ts, feats=None):
        lm = None
        if frame is not None and self.mesh is not None:
            res = self.mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            if res.multi_face_landmarks:
                h, w = frame.shape[:2]
                lm = np.array([[p.x * w, p.y * h, p.z * w] for p in res.multi_face_landmarks[0].landmark]); feats = frame_features(lm)
            else:
                feats = NAN_FEATS
        face_ok = feats["mar"] == feats["mar"]; self.found += int(face_ok)
        cue, conf = self.det.update(ts, self.extract(feats))
        if cue and self.cur is None:
            self.cur = [ts, ts, conf]
            if self.live_print: print(f"  [{ts:6.1f} s] YAWN ALERT (confidence {conf:.2f})", flush=True)
        elif cue: self.cur[1] = ts; self.cur[2] = max(self.cur[2], conf)
        elif self.cur is not None: self.events.append(tuple(self.cur)); self.cur = None
        self.hist.append((ts, feats[self.plot], cue)); self.rows.append((self.n, round(ts, 3), cue, round(conf, 3)))
        self.n += 1; self.last_ts = ts
        if frame is not None:
            if lm is not None: draw_lips(frame, lm, bool(cue))
            n_alerts = len(self.events) + (1 if self.cur is not None else 0)
            draw_hud(frame, SHORT[self.config], ts, feats, cue, conf, self.hist, self.plot, self.thr, self.ymax, n_alerts, face_ok)
        return frame

    def report(self, source_line):
        if self.cur is not None: self.events.append(tuple(self.cur)); self.cur = None
        fps = self.n / self.last_ts if self.last_ts > 0 else 0
        out = [f"\n{DESCRIPTIONS[self.config]}",
               f"{source_line}  ({self.n} frames, {self.last_ts:.1f} s, face found in {self.found / max(self.n, 1):.0%} of frames)"]
        if not self.events: out.append("RESULT: no yawn detected")
        else:
            out.append(f"RESULT: {len(self.events)} yawn alert(s)")
            for s, e, c in self.events: out.append(f"  alert at {s:.1f} s, cue stays on until {e:.1f} s ({e - s:.1f} s), peak confidence {c:.2f}")
        return "\n".join(out)

    def save_csv(self, path):
        with open(path, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["frame_id", "timestamp", "yawn_cue", "confidence"]); w.writerows(self.rows)


def _writer(path, fps, frame):
    return cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (frame.shape[1], frame.shape[0]))


def run_video(path, config, out_dir=None, show=False, video_path=None):
    """Process a video file. Returns (report text, saved video path, saved csv path)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened(): raise SystemExit(f"Cannot open {path!r}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30; sess = YawnSession(config); writer = None; i = 0
    stem = Path(path).stem.replace("&", "and"); vpath = cpath = None
    if video_path:
        vpath = Path(video_path); vpath.parent.mkdir(parents=True, exist_ok=True); cpath = vpath.with_suffix(".csv")
    elif out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True); vpath = Path(out_dir) / f"{stem}_config{config}_result.mp4"; cpath = Path(out_dir) / f"{stem}_config{config}_result.csv"
    while True:
        ok, fr = cap.read()
        if not ok: break
        sess.step(fr, i / fps); i += 1
        if vpath:
            if writer is None: writer = _writer(vpath, fps, fr)
            writer.write(fr)
        if show:
            cv2.imshow("SG3 yawn cue (q to quit)", fr)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27): break
    if writer: writer.release()
    if show: cv2.destroyAllWindows()
    if cpath: sess.save_csv(cpath)
    return sess.report(f"Video: {Path(path).name}"), vpath, cpath


def run_camera(index, config, show=True, save_path=None, csv_path=None, mirror=False):
    cap = cv2.VideoCapture(index)
    if not cap.isOpened(): raise SystemExit(f"Cannot open camera {index}")
    sess = YawnSession(config, live_print=True); writer = None; t0 = time.time()
    print("Live camera running. Yawn alerts print here as they happen. Press q in the video window to stop.")
    while True:
        ok, fr = cap.read()
        if not ok: break
        if mirror: fr = cv2.flip(fr, 1)                      # optional selfie view; default OFF because the settings were tuned on un-mirrored video
        sess.step(fr, time.time() - t0)
        if save_path:
            if writer is None: writer = _writer(save_path, 20, fr)
            writer.write(fr)
        if show:
            cv2.imshow("SG3 yawn cue - live (q to quit)", fr)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27): break
    cap.release()
    if writer: writer.release()
    if show: cv2.destroyAllWindows()
    if csv_path: sess.save_csv(csv_path)
    return sess.report("Live camera session:")


def run_csv(path, config, show=True, save_path=None):
    import pandas as pd
    df = pd.read_csv(path); sess = YawnSession(config, use_mesh=False); writer = None
    for _, r in df.iterrows():
        fr = np.zeros((360, 640, 3), np.uint8); sess.step(fr, float(r.timestamp), {k: float(r[k]) for k in FEATURE_COLUMNS})
        if save_path:
            if writer is None: writer = _writer(save_path, 30, fr)
            writer.write(fr)
        if show:
            cv2.imshow("SG3 yawn cue - CSV replay (q to quit)", fr)
            if cv2.waitKey(33) & 0xFF in (ord("q"), 27): break
    if writer: writer.release()
    if show: cv2.destroyAllWindows()
    return sess.report(f"Data: {Path(path).name}")
