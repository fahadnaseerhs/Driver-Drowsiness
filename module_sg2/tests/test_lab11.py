"""Lab 11: file exchange, blink-score method, prompts and scoring (no camera, no models)."""

from __future__ import annotations

import csv

import pytest

from interfaces.contracts import BBox, EyeState, FaceResult, validate
from module_sg2.lab11.landmark_files import read_faces, write_eye_csv, write_face_csv
from module_sg2.lab11.methods import Method, bad_image
from module_sg2.lab11.record_clip import schedule
from module_sg2.lab11.scoring import auc, failures, score, score_events


def face(i: int, opening: float = 12.0) -> FaceResult:
    """A face whose eyes are 40 px wide and ``opening`` px high, so EAR = opening / 40."""
    lm = [(float(k), float(k)) for k in range(68)]
    for base, x in ((36, 100.0), (42, 200.0)):
        h = opening / 2
        lm[base:base + 6] = [(x, 100.0), (x + 13, 100 - h), (x + 27, 100 - h),
                             (x + 40, 100.0), (x + 27, 100 + h), (x + 13, 100 + h)]
    return FaceResult(frame_id=i, timestamp=i / 30, valid=True, reason="",
                      face_box=BBox(0, 0, 300, 300), landmarks=lm, confidence=0.5)


def test_landmark_csv_round_trip_gives_the_same_eye_state(tmp_path):
    rows = [(face(0), (0.1, 0.1)), (face(1, 2.0), (0.8, 0.9)),
            (FaceResult.empty(2, 2 / 30, reason="no_face"), None)]
    path = write_face_csv(tmp_path / "lm.csv", rows)
    back = list(read_faces(path))
    assert [f.valid for f, _ in back] == [True, True, False]
    assert back[2][0].reason == "no_face"
    for key in ("ear", "blink"):
        m = Method(key)
        eyes = [m.from_face(f, s) for f, s in back]
        assert [e.eye_state for e in eyes] == [EyeState.OPEN, EyeState.CLOSED, EyeState.UNKNOWN]
        assert not any(validate(e) for e in eyes)


def test_malformed_csv_rows_become_invalid_results_not_crashes(tmp_path):
    path = write_face_csv(tmp_path / "lm.csv", [(face(i), None) for i in range(4)])
    with open(path, newline="") as fh:
        table = list(csv.reader(fh))
    table[1][6] = "abc"             # text in a coordinate
    table[2][10] = "nan"            # not a number
    table[3][0] = ""                # no frame id
    with open(path, "w", newline="") as fh:
        csv.writer(fh).writerows(table)
    faces = [f for f, _ in read_faces(path)]
    assert [f.reason for f in faces] == ["malformed_row"] * 3 + [""]
    eyes = [Method("ear").from_face(f) for f in faces]
    assert not any(validate(e) for e in eyes)
    assert all(e.closure_duration_s == 0.0 for e in eyes)


def test_wrong_csv_is_refused_with_a_clear_message(tmp_path):
    path = tmp_path / "other.csv"
    path.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError, match="missing column"):
        list(read_faces(path))


def test_blink_method_without_scores_says_so():
    eye = Method("blink").from_face(face(0), None)
    assert not eye.valid and eye.reason == "no_eye_score"


def test_blink_method_ignores_the_ear_and_counts_a_blink():
    m = Method("blink")
    scores = [0.0] * 3 + [0.9] * 4 + [0.0] * 3          # EAR stays wide open throughout
    eyes = [m.from_face(face(i), (s, s)) for i, s in enumerate(scores)]
    assert [e.eye_state is EyeState.CLOSED for e in eyes] == [s > 0.5 for s in scores]
    assert sum(e.blink_event for e in eyes) == 1


def test_bad_images_are_named():
    np = pytest.importorskip("numpy")
    assert bad_image(None) == "no_image"
    assert bad_image(np.zeros((0, 0, 3), np.uint8)) == "bad_image_shape"
    assert bad_image(np.zeros((10, 10), np.uint8)) == "bad_image_shape"
    assert bad_image(np.zeros((10, 10, 3), np.float32)) == "bad_image_dtype"
    assert bad_image(np.zeros((10, 10, 3), np.uint8)) is None


def test_eye_csv_has_one_row_per_frame(tmp_path):
    m = Method("ear")
    path = write_eye_csv(tmp_path / "eye.csv", [m.from_face(face(i)) for i in range(5)])
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 5 and rows[0]["eye_state"] == "OPEN" and float(rows[0]["ear"]) == 0.3


def test_prompt_schedule_has_no_gaps_and_five_cues_per_blink_block():
    segs = schedule()
    assert all(a["end_s"] == b["start_s"] for a, b in zip(segs, segs[1:], strict=False))
    assert [len(s["cues_s"]) for s in segs if s["label"] == "blink"] == [5, 5]


def rows_for(states: str) -> list[dict]:
    """One frame per 0.1 s. C closed, O open, x face lost, b open with a blink event."""
    return [{"frame_id": i, "t": i / 10, "valid": c != "x", "closed": c == "C",
             "blink": c == "b", "closure_s": 1.0 if c == "C" else 0.0,
             "signal": None if c == "x" else 0.1 if c == "C" else 0.3}
            for i, c in enumerate(states)]


def test_scoring_counts_lost_faces_in_a_closure_as_missed():
    segs = [{"label": "open", "start_s": 0.0, "end_s": 1.0},
            {"label": "closed", "start_s": 1.0, "end_s": 2.0}]
    s = score(rows_for("OOOOOOOOCC" + "CCCCCCxxOO"), segs, margin=0.0)
    f = s["closed_frames"]
    assert (f["tp"], f["fp"], f["fn"], f["tn"]) == (6, 2, 4, 8)
    assert f["precision"] == 0.75 and f["recall"] == 0.6
    assert s["face_found"] == pytest.approx(0.9)


def test_blink_scoring_separates_hits_from_extra_events():
    segs = [{"label": "blink", "start_s": 0.0, "end_s": 3.2, "cues_s": [0.0, 1.6]}]
    s = score(rows_for("OOOObObOOO" + "O" * 22), segs, margin=0.0)["blinks"]
    assert (s["cued"], s["detected"], s["events"]) == (2, 1, 2)


def test_event_scoring_counts_found_missed_and_false_events():
    truth = {"blinks_s": [[0.2, 0.3], [1.0, 1.1]], "slow_blinks_s": [],
             "long_closures_s": [[2.0, 3.0]], "segments": []}
    rows = rows_for("OOOObOOOOO" + "OOOOOOObOO" + "CCCCCCCCCCCO" + "CCCCCCCCCCCC")
    out = score_events(rows, truth)
    assert out["blinks"] == {"true": 2, "found": 1, "false": 1}     # 1.7 s is too late for 1.1 s
    assert out["long"] == {"true": 1, "found": 1, "false": 1}


def test_failures_report_runs_not_single_frames():
    segs = [{"label": "open", "condition": "smile", "start_s": 0.0, "end_s": 1.0}]
    out = failures(rows_for("OCOOCCCCOO"), segs, margin=0.0)
    assert [(f["frames"], f["start_s"], f["condition"]) for f in out] == [(4, 0.4, "smile")]


def test_auc():
    assert auc([3, 4], [1, 2]) == 1.0
    assert auc([1, 2], [1, 2]) == 0.5
    assert auc([], [1]) is None
