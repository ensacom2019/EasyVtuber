"""Promote only source-verified nose and mouth anchors from face landmarks."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "anime_face_detector_raw_v1.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "nose_mouth_anchor_measurement_v1.json"


def point(raw: list[list[float]], index: int) -> list[float]:
    return [float(raw[index][0]), float(raw[index][1])]


def main() -> None:
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    points = raw["raw_keypoints"]
    # HRNet's source-space anchors match the small inked nose mark and the
    # three-point mouth curve on this immutable reference.
    payload = {
        "version": "varsity_bob_nose_mouth_anchor_measurement_v1",
        "source": raw["source"],
        "method": "anime-face-detector HRNet landmark anchors reviewed against source ink marks; no center-axis substitution",
        "recommended_nose_tip": point(points, 23),
        "recommended_mouth_curve": [point(points, 24), point(points, 25), point(points, 26)],
        "recommended_mouth_center": point(points, 27),
        "review_status": "candidate_pending_visual_overlay_review",
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
