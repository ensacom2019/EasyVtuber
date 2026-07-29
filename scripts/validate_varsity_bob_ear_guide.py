"""Validate ear guides against the source-reviewed face frame and occlusion policy."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "ear_anchor_measurement_v2.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    actual = guide["groups"]["head_face_base"]["ears"]
    expected = measurement["ears"]
    errors: list[str] = []
    if actual != expected:
        errors.append("ear guides differ from the source-reviewed measurement")
    left = actual["viewer_left_character_right"]
    right = actual["viewer_right_character_left"]
    if not left["hidden_upper_outer_estimate"]:
        errors.append("viewer-left ear loses its hair-occluded upper anatomy")
    if right["hidden_upper_outer_estimate"]:
        errors.append("viewer-right visible ear must not be replaced by a hidden estimate")
    if max(point[0] for point in right["visible_outer"]) != 513:
        errors.append("viewer-right outer edge does not match the source skin-to-hair maximum")
    if right["visible_outer"][0] == right["face_attachment"][0]:
        errors.append("viewer-right outer edge is still mixed with its face attachment")
    if len(right.get("hidden_root_connection", [])) < 4:
        errors.append("viewer-right hidden root connection is missing")
    left_top = left["anatomical_bbox_estimate"][1]
    right_top = right["anatomical_bbox_estimate"][1]
    if not 6 <= left_top - right_top <= 14:
        errors.append("ear heights do not preserve the locked face roll")
    nose_y = guide["landmarks"]["nose_tip"][1]
    for name, ear in actual.items():
        bottom = ear["anatomical_bbox_estimate"][3]
        if abs(bottom - nose_y) > 14:
            errors.append(f"{name} lobe does not terminate near the nose baseline")
    for literal in ('id="ears"', "viewerRightCharacterLeft", "faceAttachment", "drawEarGuides"):
        if literal not in preview:
            errors.append(f"preview is missing ear-guide literal: {literal}")
    if errors:
        for error in errors:
            print(f"EAR GUIDE REJECTED: {error}")
        raise SystemExit(1)
    print("EAR GUIDE ACCEPTED AS A REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
