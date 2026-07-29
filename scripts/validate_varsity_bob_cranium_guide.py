"""Validate that the cranium estimate is face-anchored and hair-independent."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "head_cranium_measurement_v4.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    base = guide["groups"]["head_face_base"]
    face = base["visible_face_contour"]
    hidden = base.get("hidden_cranium_contour", [])
    errors: list[str] = []

    if hidden != measurement["hidden_cranium_contour"]:
        errors.append("hidden cranium differs from the measured candidate")
    if not hidden or hidden[0] != face[-1] or hidden[-1] != face[0]:
        errors.append("hidden cranium does not attach to both locked cheek endpoints")
    if base.get("full_head_boundary") != measurement["full_head_boundary"]:
        errors.append("full head boundary differs from the measured candidate")
    bbox = measurement["bbox"]
    cheek_width = face[-1][0] - face[0][0]
    skull_width = bbox[2] - bbox[0]
    if not 1.10 <= skull_width / cheek_width <= 1.28:
        errors.append("cranium width is not constrained by the locked cheek span")
    parting = measurement.get("visible_parting_reference", [])
    top = measurement["cranium_top"]
    if not parting or ((parting[0] - top[0]) ** 2 + (parting[1] - top[1]) ** 2) ** 0.5 > 35:
        errors.append("cranium top does not reach the visible parting vicinity")
    if abs(float(measurement.get("cranium_roll_degrees", 0)) - float(guide["face_frame"]["roll_degrees"])) > 0.001:
        errors.append("cranium does not inherit the measured face roll")
    if hidden[1][1] >= hidden[-2][1] - 10:
        errors.append("right and left temple heights do not preserve the rolled face asymmetry")
    if measurement.get("classification") != "hidden_anatomical_estimate_not_visible_hair_silhouette":
        errors.append("cranium is not classified separately from hair")
    for literal in ("head-volume", "hiddenCranium", "[423, 82]", "partingReference"):
        if literal not in preview:
            errors.append(f"preview is missing cranium literal: {literal}")

    if errors:
        for error in errors:
            print(f"CRANIUM GUIDE REJECTED: {error}")
        raise SystemExit(1)
    print("CRANIUM GUIDE ACCEPTED AS A REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
