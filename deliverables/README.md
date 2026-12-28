# Demo — complete end-to-end system (G2-D1 Driver Drowsiness Monitoring)

[`end_to_end_demo_jetson.mp4`](end_to_end_demo_jetson.mp4) (60 s, 848×546, 12 MB)

The full pipeline running live on the **Jetson Orin Nano**:
camera → face & landmarks (SG-1) → eye state (SG-2) and yawn cues (SG-3) →
temporal analysis (SG-4) → drowsiness decision & alert (SG-5).

The overlay shows the tracked face, eye and mouth landmarks, the per-module console
with FPS, and live CPU/GPU usage, temperature, power and RAM on the Jetson.

Per-module demos: [SG-2](../module_sg2/lab11/demo/) · [SG-3](../module_sg3/demo/) ·
[SG-4](../module_sg4/demo/)
