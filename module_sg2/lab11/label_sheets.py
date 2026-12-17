"""Eye close-ups every 0.1 s, with the time on each, for labelling or checking a clip by eye.

    python module_sg2/lab11/label_sheets.py datasets/clips/sg2_lab11/anss_normal.mp4

Nothing an algorithm decided is shown. The face detector is used only to find where to cut.
Pictures go beside the clip (git-ignored). Compare them with ``sg2_visual`` in the manifest.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

W, H, COLS, ROWS = 168, 54, 11, 15


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Make eye close-up sheets for labelling.")
    ap.add_argument("clip", type=Path)
    ap.add_argument("--step", type=int, default=3, help="use every Nth frame (3 = 0.1 s)")
    args = ap.parse_args(argv)

    import cv2
    import numpy as np

    from common.video import VideoFileSource
    from module_sg1.src.face_landmarks import FaceLandmarkDetector

    detector, tiles, where = FaceLandmarkDetector(), [], None
    for frame in VideoFileSource(args.clip):
        face = detector.process(frame)
        if face.valid:
            eyes = face.landmarks[36:48]
            xs, ys = [p[0] for p in eyes], [p[1] for p in eyes]
            where = (sum(xs) / 12, sum(ys) / 12, max(max(xs) - min(xs), 70) * 1.25)
        if frame.frame_id % args.step or where is None:
            continue
        cx, cy, w = where
        h = w * H / W
        y0, x0 = max(0, int(cy - h / 2)), max(0, int(cx - w / 2))
        crop = frame.image[y0:int(cy + h / 2), x0:int(cx + w / 2)]
        tile = np.full((H + 14, W + 3, 3), 255, np.uint8)
        tile[14:, :W] = cv2.resize(crop, (W, H), interpolation=cv2.INTER_CUBIC)
        cv2.putText(tile, f"{frame.timestamp:.2f}", (3, 11), 0, 0.4, (0, 0, 0), 1, cv2.LINE_AA)
        tiles.append(tile)
    detector.close()
    for k in range(0, len(tiles), COLS * ROWS):
        page = tiles[k:k + COLS * ROWS]
        page += [np.full_like(page[0], 255)] * (-len(page) % COLS)
        out = args.clip.with_name(f"{args.clip.stem}_labels_{k // (COLS * ROWS) + 1}.png")
        cv2.imwrite(str(out), np.vstack([np.hstack(page[i:i + COLS])
                                         for i in range(0, len(page), COLS)]))
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
