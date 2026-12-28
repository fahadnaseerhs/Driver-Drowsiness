# Deliverables — G2-D1 Driver Drowsiness Monitoring

Final project deliverables, collected in one place.

| Deliverable | File |
|---|---|
| System Engineering Document (OEL) | [`OEL_System_Engineering_Document_G2-D1.docx`](OEL_System_Engineering_Document_G2-D1.docx) |
| SEECS CV Face-Off presentation | [`FaceOff_Presentation_Vigil_Driver_Monitoring.pptx`](FaceOff_Presentation_Vigil_Driver_Monitoring.pptx) |
| Complete end-to-end demo video | [`end_to_end_demo_jetson.mp4`](end_to_end_demo_jetson.mp4) |

## End-to-end demo video

`end_to_end_demo_jetson.mp4` (60 s, 848×546, 12 MB): SG-1 face detection and 68-landmark
tracking running on the **Jetson Orin Nano** (TensorRT FP16, about 20 FPS) on a recorded
clip. The right panel lists every landmark by region (jaw, brows, nose, eyes, lips); the
bottom panel shows live CPU and GPU usage, temperature, power and RAM from `tegrastats`.

Per-module demos: [SG-2](../module_sg2/lab11/demo/) · [SG-3](../module_sg3/demo/) ·
[SG-4](../module_sg4/demo/)
