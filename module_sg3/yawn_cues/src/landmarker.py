"""The ONE place where the MediaPipe face landmarker is created, so extraction, evaluation, the live demo and the
video analyser all use identical landmarks.
refine_landmarks=True switches on MediaPipe's refined (attention) mesh. On your videos it keeps the LOWER-lip points on the
lower lip when the mouth is wide open; the default mesh left them stuck near the upper lip."""
import mediapipe as mp


def make_mesh():
    return mp.solutions.face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=True)
