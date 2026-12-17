# Recording the SG-2 demo video (30 s)

## One-line command

Run this from `module_sg2/midterm/code/` with the venv active:

```bash
python demo.py --source 0 --record
```

It opens the webcam, shows the live window, and writes the annotated video
(eye landmarks, EAR, OPEN/CLOSED label, live FPS, algorithm name, blink count, EAR graph)
to `module_sg2/midterm/demo_video.mp4`. It **stops by itself after 30 s**.

Options:

| Want | Add |
|---|---|
| A different length | `--duration 20` |
| The backup algorithm (dlib) | `--algo backup` (records to the same file unless you give a path: `--record ../demo_backup.mp4`) |
| External camera | `--source 1` |
| Smoother but larger file | `--record-fps 30` (default 20) |

## What to do on camera (30-second script)

Sit about 50-70 cm from the camera, face lit from the front (not a window behind you).

| Time | Do this | What the video should show |
|---|---|---|
| 0-5 s | Look at the camera normally, blink naturally | `OPEN`, EAR ~0.25-0.35, green eye outlines |
| 5-10 s | Blink slowly 3 times, about one per second | Each blink flips to `CLOSED` briefly; blink counter goes up |
| 10-15 s | Close your eyes and hold for 2-3 s, then open | `CLOSED`, the "Closed x.xx s" timer climbs, red **DROWSINESS ALERT** after 1.5 s |
| 15-22 s | Turn your head slightly left, then right (about 15-20°), then back | Landmarks keep tracking; EAR stays roughly stable |
| 22-30 s | Glasses on (if you have them), blink twice, glasses off | It still detects OPEN/CLOSED with glasses on (or shows where it fails, which is also a result) |

Say nothing, or narrate briefly ("normal", "blinking", "eyes closed", "head turn", "glasses").

## If the file is bigger than 20 MB (compress for email)

The script prints the size when it finishes. To get it under ~10 MB:

```bash
winget install --id Gyan.FFmpeg -e
ffmpeg -i demo_video.mp4 -vcodec libx264 -crf 30 -preset slow -vf "scale=960:-2" -an demo_video_small.mp4
```

Run it inside `module_sg2/midterm/`. If the result is still over 10 MB, raise `-crf` to 32-34
or use `scale=640:-2`. Attach `demo_video_small.mp4` to the email.
