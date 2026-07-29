"""Reject the guide when the right brow is not the source-reviewed line."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "brow_anchor_measurement_v3.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    actual = guide["groups"]["face_features"]["brow_right"]
    expected = measurement["recommended_right_brow"]
    errors: list[str] = []
    if actual != expected:
        errors.append("right brow differs from the source-inked recommendation")
    eye_top = min(point[1] for point in guide["groups"]["face_features"]["eye_right_upper_lid"])
    brow_mean_y = sum(point[1] for point in actual) / len(actual)
    if brow_mean_y > eye_top - 12:
        errors.append("right brow is too close to the eye and likely follows eyelash/upper-lid ink")
    if "browRight: [[438.537, 199.331]" not in preview:
        errors.append("preview is missing the source-reviewed right brow literal")
    if errors:
        for error in errors:
            print(f"BROW GUIDE REJECTED: {error}")
        raise SystemExit(1)
    print("BROW GUIDE ACCEPTED AS A REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
