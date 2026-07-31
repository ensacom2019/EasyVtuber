"""Validate the selected generated fox-mage parts at the assembly gate.

This is intentionally a geometry and provenance check, not a claim of pixel
identity with the source. Source pixels remain prohibited in final parts.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
SOURCE = OUT / "step_01_face_analysis.json"
CANDIDATE = OUT / "step_03_candidate_face_analysis.json"
MANIFEST = OUT / "candidate_part_manifest.json"
REPORT = OUT / "step_03_validation.json"


def center(feature: dict) -> tuple[float, float]:
    value = feature["center"]
    return float(value[0]), float(value[1])


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    source_left = center(source["features"]["viewer_left"])
    source_right = center(source["features"]["viewer_right"])
    candidate_left = center(candidate["features"]["viewer_left"])
    candidate_right = center(candidate["features"]["viewer_right"])

    source_mid = ((source_left[0] + source_right[0]) / 2, (source_left[1] + source_right[1]) / 2)
    candidate_mid = ((candidate_left[0] + candidate_right[0]) / 2, (candidate_left[1] + candidate_right[1]) / 2)
    eye_anchor_error = max(abs(source_mid[0] - candidate_mid[0]), abs(source_mid[1] - candidate_mid[1]))
    eye_level_delta = abs(candidate_left[1] - candidate_right[1])
    roll_delta = abs(source["face_axis"]["roll_degrees"] - candidate["face_axis"]["roll_degrees"])
    provenance_ok = all(
        item["material_origin"] == "reference_guided_new_generation"
        and not item["source_pixel_reuse"]
        and not item["source_extraction_used_for_final_art"]
        for item in manifest["placements"]
    )
    z_order = [item["z_order"] for item in manifest["placements"]]
    by_id = {item["id"]: item for item in manifest["placements"]}
    required_ears = {"ear_viewer_left", "ear_viewer_right"}
    non_human_ear_split = (
        required_ears.issubset(by_id)
        and all(by_id[part]["parent_deformer"] == "Head" for part in required_ears)
        and all(by_id[part]["contains_non_human_ear"] for part in required_ears)
        and by_id["head_face_base"]["contains_non_human_ear"] is False
    )
    checks = {
        "single_face": candidate["acceptance"]["single_face_detected"],
        "eye_confidence": candidate["acceptance"]["minimum_eye_confidence"] >= 0.75,
        "front_roll": roll_delta <= 1.5,
        "eye_level": eye_level_delta <= 3.0,
        "eye_anchor": eye_anchor_error <= 30.0,
        "generated_only": provenance_ok,
        "layer_order": z_order == sorted(z_order),
        "non_human_ears_are_independent": non_human_ear_split,
    }
    passed = all(checks.values())
    report = {
        "version": "fox_mage_reference_first_v1_stage_03",
        "passed": passed,
        "checks": checks,
        "measurements": {
            "roll_delta_degrees": round(roll_delta, 3),
            "eye_level_delta_px": round(eye_level_delta, 3),
            "eye_anchor_error_px": round(eye_anchor_error, 3),
            "candidate_minimum_eye_confidence": candidate["acceptance"]["minimum_eye_confidence"],
        },
        "rule": "Stage 3 permits newly generated reference-guided art only; it never promotes a source crop.",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
