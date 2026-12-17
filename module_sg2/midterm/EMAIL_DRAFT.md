# Email draft (not sent: send it yourself)

**To:** unawaz.msee25seecs@seecs.edu.pk
**Subject:** CS-477 Midterm Demo – Group G2-D1 – SG-2
**Attachment:** `demo_video.mp4` (or `demo_video_small.mp4` if you compressed it; see `RECORD_DEMO.md`)

---

Dear Sir,

Please find attached the midterm demo video for Group G2-D1, Sub-group SG-2 (Eye State & Blink Analysis) of the Driver Drowsiness Monitoring project.

**Group:** G2-D1
**Sub-group:** SG-2: Eye State & Blink Analysis
**Members:** Anss Ahmad, Abdul Sammi Khan

**Summary:** Our module takes the 68 facial landmarks from SG-1 (MediaPipe Face Mesh), computes the Eye Aspect Ratio (EAR) for each eye, and outputs the eye state (OPEN/CLOSED), blink events and continuous closure duration to SG-4. A dlib 68-landmark backup algorithm is selectable with `--algo backup`.

**Code and documentation:** https://github.com/fahadnaseerhs/Driver-Drowsiness/tree/sg2-midterm/module_sg2/midterm

**Latency (CPU, 1280x720):** primary (MediaPipe Face Mesh + EAR) 5.7 ms/frame mean, 6.3 ms p95 (~175 FPS); backup (dlib) 23.8 ms/frame (~42 FPS); the SG-2 EAR stage itself costs ~0.02 ms/frame. Measured on an Intel i9-10885H laptop CPU, no GPU.

The demo video (attached) shows the live annotated output: eye landmarks, EAR value, OPEN/CLOSED label, live FPS and the algorithm in use.

Regards,
Anss Ahmad & Abdul Sammi Khan
CS-477 Computer Vision, Group G2-D1, SG-2
