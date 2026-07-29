"""Reject a varsity_bob eye guide that drifts from the reviewed detector result."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "anime_face_detector_raw_v1.json"
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"
TOLERANCE = 0.001


def fail(message: str) -> None:
    print(f"EYE GUIDE REJECTED: {message}")
    raise SystemExit(1)


def assert_points(label: str, actual: list[list[float]], expected: list[list[float]]) -> None:
    if len(actual) != len(expected):
        fail(f"{label} point count differs: {len(actual)} != {len(expected)}")
    for index, (actual_point, expected_point) in enumerate(zip(actual, expected)):
        if any(abs(float(a) - float(e)) > TOLERANCE for a, e in zip(actual_point, expected_point)):
            fail(f"{label}[{index}] differs: {actual_point} != {expected_point}")


def assert_point(label: str, actual: list[float], expected: list[float]) -> None:
    if any(abs(float(a) - float(e)) > TOLERANCE for a, e in zip(actual, expected)):
        fail(f"{label} differs: {actual} != {expected}")


def main() -> None:
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    if not raw["acceptance"]["automatic_landmarks_allowed_as_review_candidate"]:
        fail("raw detector measurement did not pass the review-candidate gate")

    raw_eyes = raw["eye_measurements"]
    left = raw_eyes["viewer_left"]
    right = raw_eyes["viewer_right"]
    expected = {
        "eye_left_upper_lid": left["points"][:3],
        "eye_left_lower_lid": [left["points"][2], *left["points"][3:], left["points"][0]],
        "eye_right_upper_lid": right["points"][:3],
        "eye_right_lower_lid": [right["points"][2], *right["points"][3:], right["points"][0]],
    }
    face = guide["groups"]["face_features"]
    for key, value in expected.items():
        assert_points(key, face[key], value)
    assert_point("iris_left", face["iris_left"], left["iris_color_center"])
    assert_point("iris_right", face["iris_right"], right["iris_color_center"])

    measured_roll = float(raw_eyes["roll_degrees"])
    stored_roll = float(guide["face_frame"]["roll_degrees"])
    if not math.isclose(stored_roll, measured_roll, abs_tol=TOLERANCE):
        fail(f"face roll differs: {stored_roll} != {measured_roll}")
    for literal in ("eyeLeftUpper: [[371.076, 224.3]", "irisRight: [463.918, 220.163]", "eyeBaseline: [[390.092, 228.474], [464.649, 221.491]]"):
        if literal not in preview:
            fail(f"preview is missing the reviewed literal: {literal}")

    print("EYE GUIDE ACCEPTED AS A REVIEW CANDIDATE")
    print(f"roll={stored_roll:+.3f} deg, left iris={face['iris_left']}, right iris={face['iris_right']}")


if __name__ == "__main__":
    main()
