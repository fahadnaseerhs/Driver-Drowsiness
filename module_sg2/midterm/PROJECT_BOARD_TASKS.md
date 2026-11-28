# SG-2 project board tasks (copy onto the GitHub Project)

`gh` (GitHub CLI) is not installed or authenticated on this machine, so these were not
created automatically. Copy each row into the team's GitHub Project as one card, or install
`gh` (`winget install --id GitHub.cli -e`, then `gh auth login`) and create them from there.

Owners: **Anss Ahmad** = code, **Abdul Sammi Khan** = docs / data / recording.

| Task | Owner | Status | Blockers |
|---|---|---|---|
| EAR eye-state analyser (`module_sg2/src/eye_state.py`), blink vs closure, hysteresis | Anss Ahmad | Done | - |
| Unit tests for analyser + live demo helpers (19 tests) | Anss Ahmad | Done | - |
| Live webcam demo with HUD (`module_sg2/live_demo.py`) | Anss Ahmad | Done | - |
| Backup algorithm: dlib HOG + 68-landmark EAR, `--algo backup` | Anss Ahmad | Done | dlib model (95 MB) downloads on first run; not in git |
| Midterm demo script with `--record` / `--duration` | Anss Ahmad | Done | - |
| Latency benchmark primary vs backup (`benchmark.py`, `latency.md`) | Anss Ahmad | Done | Jetson Orin Nano numbers pending (no SG-6 pair, risk R10) |
| Module + midterm READMEs, interface table for SG-4 | Abdul Sammi Khan | Done (review) | - |
| Record 30 s demo video (`RECORD_DEMO.md`) | Abdul Sammi Khan | To do | Needs a well-lit room; glasses for the last segment |
| Send midterm email to TA with video attached (`EMAIL_DRAFT.md`) | Abdul Sammi Khan | To do | Video must be recorded (and compressed if > 20 MB) |
| Record labelled real clips incl. glasses + dim light (`datasets/clips/`) | Abdul Sammi Khan | To do | Risk R1: no glasses / night coverage yet |
| Baseline accuracy on real clips (blink F1, closure F1) | Anss Ahmad | To do | Blocked by labelled clips |
| EAR threshold study / per-driver normalisation | Anss Ahmad | To do | Blocked by labelled clips |
| MobileNetV2 open/closed classifier comparison (Labs 5-6) | Anss Ahmad | To do | Needs eye-ROI training data |
| Failure analysis: glasses, glare, squinting, head yaw (Lab 7) | Abdul Sammi Khan | To do | Blocked by labelled clips |
| Jetson Orin Nano latency run | Anss Ahmad | Blocked | No SG-6 owner / Jetson environment yet (risk R10) |
