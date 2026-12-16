"""Drawing helpers: lip dots + status panel + trace, used by the live demo and the video analyser."""
import cv2, numpy as np

OUTER_LIP = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 185, 40, 39, 37, 0, 267, 269, 270, 409]
INNER_LIP = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 191, 80, 81, 82, 13, 312, 311, 310, 415]
GREEN, RED, YELLOW, WHITE, ORANGE, CYAN = (0, 255, 0), (0, 0, 255), (0, 255, 255), (255, 255, 255), (0, 165, 255), (255, 200, 0)


def draw_lips(img, lm, active):
    """Dots on every outer/inner lip landmark (green; red while a yawn alert is on), the measured lip opening
    (yellow line between outer-lip points 0 and 17) and the face-height reference points (white: forehead 10, chin 152)."""
    s = max(1.0, img.shape[1] / 640.0); col = RED if active else GREEN
    pt = lambda i: (int(lm[i, 0]), int(lm[i, 1]))
    for i in OUTER_LIP + INNER_LIP: cv2.circle(img, pt(i), int(round(2 * s)), col, -1)
    cv2.line(img, pt(0), pt(17), YELLOW, max(1, int(s)))
    for i in (0, 17): cv2.circle(img, pt(i), int(round(4 * s)), YELLOW, -1)
    for i in (10, 152): cv2.circle(img, pt(i), int(round(3 * s)), WHITE, -1)


def draw_hud(img, label, ts, vals, cue, conf, hist, plot_name, threshold, ymax, n_alerts, face_ok):
    """Top panel: configuration, big YAWN / no yawn label, readouts. Bottom panel: last 6 s of the score with the threshold."""
    W, H = img.shape[1], img.shape[0]; s = W / 640.0
    top, bot = int(100 * s), int(110 * s)
    ov = img.copy(); cv2.rectangle(ov, (0, 0), (W, top), (0, 0, 0), -1); cv2.rectangle(ov, (0, H - bot), (W, H), (0, 0, 0), -1)
    cv2.addWeighted(ov, 0.7, img, 0.3, 0, img)
    put = lambda txt, xy, sc, col, th=1: cv2.putText(img, txt, (int(xy[0]), int(xy[1])), cv2.FONT_HERSHEY_SIMPLEX, sc * s, col, max(1, int(th * s)))
    put(label, (8, 20), .45, (210, 210, 210))
    put(f"YAWN ({conf:.2f})" if cue else "no yawn", (8, 66), 1.2, RED if cue else GREEN, 3)
    fmt = lambda v: "--" if v != v else f"{v:.2f}"
    put(f"t {ts:5.1f} s", (W - 190 * s, 28), .55, WHITE)
    put(f"outer_open {fmt(vals.get('outer_open', float('nan')))}", (W - 190 * s, 52), .5, WHITE)
    put(f"MAR {fmt(vals.get('mar', float('nan')))}", (W - 190 * s, 74), .5, WHITE)
    put(f"yawn alerts: {n_alerts}", (W - 190 * s, 96), .5, YELLOW)
    if not face_ok: put("NO FACE", (8, 92), .6, ORANGE, 2)
    x0, y0, w, h = int(8 * s), H - bot + int(8 * s), W - int(16 * s), bot - int(16 * s)
    cv2.rectangle(img, (x0, y0), (x0 + w, y0 + h), (90, 90, 90), 1)
    if threshold is not None:
        ty = int(y0 + h - min(threshold, ymax) / ymax * h); cv2.line(img, (x0, ty), (x0 + w, ty), RED, 1)
        put(f"threshold {threshold:.2f}", (x0 + 4, ty - 4), .4, RED)
    put(f"{plot_name} (last 6 s)", (x0 + w - 150 * s, y0 + 14 * s), .4, (200, 200, 200))
    pts = [(t, v, c) for t, v, c in hist if ts - t <= 6]
    for (t1, v1, c1), (t2, v2, c2) in zip(pts, pts[1:]):
        if v1 == v1 and v2 == v2:
            p = lambda t, v: (int(x0 + (t - (ts - 6)) / 6 * w), int(y0 + h - min(v, ymax) / ymax * h))
            cv2.line(img, p(t1, v1), p(t2, v2), RED if c2 else CYAN, max(1, int(2 * s)))
