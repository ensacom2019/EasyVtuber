"""Reject nose or mouth guides that drift from their source-reviewed anchors."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "nose_mouth_anchor_measurement_v1.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"
TOLERANCE = 0.001


def same_point(actual: list[float], expected: list[float]) -> bool:
    return len(actual) == len(expected) and all(math.isclose(float(a), float(e), abs_tol=TOLERANCE) for a, e in zip(actual, expected))


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    landmarks = guide["landmarks"]
    features = guide["groups"]["face_features"]
    errors: list[str] = []

    if not same_point(landmarks["nose_tip"], measurement["recommended_nose_tip"]):
        errors.append("nose_tip differs from the source-reviewed anchor")
    if not same_point(features["nose"][0], measurement["recommended_nose_tip"]):
        errors.append("nose mark differs from the source-reviewed anchor")
    if features["mouth"] != measurement["recommended_mouth_curve"]:
        errors.append("mouth curve differs from the source-reviewed anchors")
    if not same_point(landmarks["mouth_center"], measurement["recommended_mouth_center"]):
        errors.append("mouth center differs from the source-reviewed anchor")
    if not same_point(features["mouth_center"], measurement["recommended_mouth_center"]):
        errors.append("face-feature mouth center differs from the source-reviewed anchor")
    for literal in ("noseTip: [426.966, 250.703]", "mouthCenter: [430.761, 272.924]", "mouth: [[415.884, 270.594]"):
        if literal not in preview:
            errors.append(f"preview is missing reviewed feature literal: {literal}")

    if errors:
        for error in errors:
            print(f"NOSE-MOUTH GUIDE REJECTED: {error}")
        raise SystemExit(1)
    print("NOSE-MOUTH GUIDE ACCEPTED AS A REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
