"""Validate the selected generated fox-mage parts at the assembly gate.

This is intentionally a geometry and provenance check, not a claim of pixel
identity with the source. Source pixels remain prohibited in final parts.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
SOURCE = OUT / "step_01_face_analysis.json"
CANDIDATE = OUT / "step_03_candidate_face_analysis.json"
JAW_ALIGNMENT = OUT / "step_03b_head_jaw_alignment.json"
MANIFEST = OUT / "candidate_part_manifest.json"
REPORT = OUT / "step_03_validation.json"
ARTISTIC_REVIEW = OUT / "artistic_quality_review.json"
ASSEMBLY = OUT / "step_03_assembled_candidate.png"
PREVIEW = ROOT / "outputs/live2d/fox_mage_reference_first_v1_preview/index.html"
REFERENCE_IMAGE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"


def center(feature: dict) -> tuple[float, float]:
    value = feature["center"]
    return float(value[0]), float(value[1])


def head_silhouette_iou() -> float:
    """Compare the full head region, not only face landmarks."""
    reference = np.asarray(Image.open(REFERENCE_IMAGE).convert("RGB"))
    candidate = np.asarray(Image.open(ASSEMBLY).convert("RGBA"))
    x0, y0, x1, y1 = 260, 40, 640, 510
    source_crop = reference[y0:y1, x0:x1]
    hsv = cv2.cvtColor(source_crop, cv2.COLOR_RGB2HSV)
    source_mask = ~((hsv[:, :, 1] < 30) & (hsv[:, :, 2] > 225))
    candidate_mask = candidate[y0:y1, x0:x1, 3] > 32
    union = int(np.logical_or(source_mask, candidate_mask).sum())
    return float(np.logical_and(source_mask, candidate_mask).sum() / union) if union else 0.0


def body_neck_center(manifest: dict) -> float:
    """Measure the body part at its neck, never from its wand-inclusive bounds."""
    body = next(item for item in manifest["placements"] if item["id"] == "body_full_attached_neck")
    part = Image.open(ROOT / body["file"]).convert("RGBA")
    visible = part.crop(part.getchannel("A").getbbox())
    width, height = body["placed_size"]
    alpha = np.asarray(
        visible.resize((width, height), Image.Resampling.LANCZOS).getchannel("A")
    ) > 32
    samples = []
    for y in range(min(70, alpha.shape[0])):
        xs = np.where(alpha[y])[0]
        if len(xs):
            samples.append(float(body["placed_top_left"][0] + xs.mean()))
    if not samples:
        raise RuntimeError("Body part has no visible neck samples")
    return float(np.median(samples))


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))
    jaw_alignment = json.loads(JAW_ALIGNMENT.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    artistic_review = json.loads(ARTISTIC_REVIEW.read_text(encoding="utf-8"))

    source_left = center(source["features"]["viewer_left"])
    source_right = center(source["features"]["viewer_right"])
    candidate_left = center(candidate["features"]["viewer_left"])
    candidate_right = center(candidate["features"]["viewer_right"])

    source_mid = ((source_left[0] + source_right[0]) / 2, (source_left[1] + source_right[1]) / 2)
    candidate_mid = ((candidate_left[0] + candidate_right[0]) / 2, (candidate_left[1] + candidate_right[1]) / 2)
    neck_center_x = body_neck_center(manifest)
    eye_anchor_error = max(abs(source_mid[0] - candidate_mid[0]), abs(source_mid[1] - candidate_mid[1]))
    eye_level_delta = abs(candidate_left[1] - candidate_right[1])
    roll_delta = abs(source["face_axis"]["roll_degrees"] - candidate["face_axis"]["roll_degrees"])
    accepted_origins = {
        "reference_guided_new_generation",
        "generated_feature_atlas_cell_isolation",
    }
    provenance_ok = all(
        item["material_origin"] in accepted_origins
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
    alpha = np.asarray(Image.open(ASSEMBLY).convert("RGBA"))[:, :, 3]
    silhouette_iou = head_silhouette_iou()
    components, _, stats, _ = cv2.connectedComponentsWithStats((alpha > 32).astype(np.uint8), 8)
    silhouette_component_count = sum(
        int(stats[label, cv2.CC_STAT_AREA]) >= 200
        for label in range(1, components)
    )
    center_x = alpha.shape[1] // 2
    neck_column = alpha[350:430, center_x] > 32
    longest_neck_gap = 0
    current_gap = 0
    for visible in neck_column:
        current_gap = 0 if visible else current_gap + 1
        longest_neck_gap = max(longest_neck_gap, current_gap)
    checks = {
        "single_face": candidate["acceptance"]["single_face_detected"],
        "eye_confidence": candidate["acceptance"]["minimum_eye_confidence"] >= 0.75,
        "front_roll": roll_delta <= 1.5,
        "eye_level": eye_level_delta <= 3.0,
        # Facial assets are now separate and positioned from the source guide,
        # so a loose whole-face detector tolerance is no longer acceptable.
        "eye_anchor": eye_anchor_error <= 5.0,
        "generated_only": provenance_ok,
        "layer_order": z_order == sorted(z_order),
        "non_human_ears_are_independent": non_human_ear_split,
        "continuous_character_silhouette": silhouette_component_count == 1,
        "jaw_neck_has_no_visible_gap": longest_neck_gap <= 2,
        "head_silhouette_matches_reference": silhouette_iou >= 0.82,
        "detailed_cheek_jaw_matches_reference": jaw_alignment["acceptance"]["passed"],
        "head_neck_share_vertical_axis": abs(candidate_mid[0] - neck_center_x) <= 2.0,
        # Geometry can be correct while a generic fringe or feature atlas is
        # visibly unlike the reference. Never promote on metrics alone.
        "artistic_part_quality_reviewed": artistic_review["approved"],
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
            "silhouette_component_count": silhouette_component_count,
            "longest_center_neck_gap_px": longest_neck_gap,
            "head_silhouette_iou": round(silhouette_iou, 4),
            "jaw_contour_mean_edge_error_px": jaw_alignment["mean_edge_error_px"],
            "jaw_contour_max_edge_error_px": jaw_alignment["max_edge_error_px"],
            "head_to_neck_axis_delta_px": round(abs(candidate_mid[0] - neck_center_x), 3),
        },
        "rule": "Stage 3 permits newly generated reference-guided art only; it never promotes a source crop.",
        "artistic_quality_review": artistic_review,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["assembly_status"] = "passed_stage_03_geometry" if passed else "blocked_stage_03_validation"
    manifest["accepted_final_live2d_parts"] = passed
    manifest["reason"] = (
        "Selected parts passed the reference geometry, provenance, and visible-continuity gate."
        if passed
        else "Stage 3 is blocked: one or more geometry, provenance, or visible-continuity checks failed."
    )
    for part in manifest["placements"]:
        part["review_state"] = "accepted_stage_03" if passed else "candidate_review"
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if PREVIEW.exists():
        html = PREVIEW.read_text(encoding="utf-8")
        status = (
            "Stage 3 accepted: source anchors, generated-only provenance, and visible continuity passed."
            if passed
            else "Stage 3 blocked: correct the failed geometry, provenance, or visible-continuity check."
        )
        PREVIEW.write_text(
            html.replace(
                "Stage 3 requires geometry, provenance, and visible-continuity validation before promotion.",
                status,
            ),
            encoding="utf-8",
        )
    print(json.dumps(report, ensure_ascii=False))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
