"""Regression validation for the active semantic front-hair silhouette."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTER_ALPHA = OUTPUT_DIR / "front_hair_boundary_v7_semantic_silhouette_alpha.png"
ACTIVE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v15_darkest_ink_alpha.png"
HAIR_SKIN = OUTPUT_DIR / "front_hair_boundary_v3_hair_skin_edge_mask.png"
TRACE_REPORT = OUTPUT_DIR / "front_hair_boundary_v3_source_edge_report.json"
SEMANTIC_REPORT = OUTPUT_DIR / "front_hair_semantic_silhouette_report_v4.json"
RETURN_REPORT = OUTPUT_DIR / "front_hair_return_edges_report_v7.json"
BLUE_MINUS_BROW_REPORT = OUTPUT_DIR / "front_hair_blue_minus_brow_report_v1.json"
FULL_BLUE_REPORT = OUTPUT_DIR / "front_hair_full_blue_source_ink_report_v2.json"
SMOOTH_REPORT = OUTPUT_DIR / "front_hair_smoothed_source_ink_report_v1.json"
DARKEST_REPORT = OUTPUT_DIR / "front_hair_darkest_ink_report_v1.json"
REPORT_OUTPUT = OUTPUT_DIR / "front_hair_boundary_quality_v1.json"
REVIEW_OUTPUT = OUTPUT_DIR / "front_hair_boundary_quality_review_v1.png"
X_RANGE = (364, 504)
BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.float32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.float32)


def longest_true_run(values: list[bool]) -> int:
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return longest


def brow_copy_run(alpha: np.ndarray, points: np.ndarray) -> dict:
    xs = np.arange(int(points[0, 0]), int(points[-1, 0]) + 1)
    brow_y = np.interp(xs, points[:, 0], points[:, 1])
    within_two: list[bool] = []
    distances: list[float] = []
    for x, expected_y in zip(xs, brow_y):
        rows = np.flatnonzero(alpha[:, x] >= 8)
        if rows.size == 0:
            within_two.append(False)
            continue
        distance = abs(float(rows.max()) - float(expected_y))
        distances.append(distance)
        within_two.append(distance <= 2.0)
    return {
        "longest_run_within_2px": longest_true_run(within_two),
        "columns_within_2px": int(sum(within_two)),
        "median_distance_px": round(float(np.median(distances)), 3) if distances else None,
    }


def point_covered(mask: np.ndarray, point: list[int], radius: int = 2) -> bool:
    x, y = point
    return bool(np.any(mask[max(0, y - radius):y + radius + 1, max(0, x - radius):x + radius + 1] >= 8))


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_NEAREST)
    header = np.full((40, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.47, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    outer = cv2.imread(str(OUTER_ALPHA), cv2.IMREAD_GRAYSCALE)
    active = cv2.imread(str(ACTIVE_ALPHA), cv2.IMREAD_GRAYSCALE)
    hair_skin = cv2.imread(str(HAIR_SKIN), cv2.IMREAD_GRAYSCALE)
    if source is None or outer is None or active is None or hair_skin is None:
        raise FileNotFoundError("front-hair QA input is missing")
    trace = json.loads(TRACE_REPORT.read_text(encoding="utf-8"))
    semantic = json.loads(SEMANTIC_REPORT.read_text(encoding="utf-8"))
    return_edges = json.loads(RETURN_REPORT.read_text(encoding="utf-8"))
    blue_minus_brow = json.loads(BLUE_MINUS_BROW_REPORT.read_text(encoding="utf-8"))
    full_blue = json.loads(FULL_BLUE_REPORT.read_text(encoding="utf-8"))
    smooth_report = json.loads(SMOOTH_REPORT.read_text(encoding="utf-8"))
    darkest_report = json.loads(DARKEST_REPORT.read_text(encoding="utf-8"))

    support = np.where(active >= 8, 255, 0).astype(np.uint8)
    component_count = cv2.connectedComponents(support, connectivity=8)[0] - 1
    outer_support = np.where(outer >= 8, 255, 0).astype(np.uint8)
    outer_component_count = cv2.connectedComponents(outer_support, connectivity=8)[0] - 1
    ys, xs = np.where(support > 0)
    root_distance = float(np.min(np.hypot(xs.astype(np.float32) - 441, ys.astype(np.float32) - 94)))

    distances: list[int] = []
    covered_columns = 0
    total_columns = X_RANGE[1] - X_RANGE[0] + 1
    for x in range(X_RANGE[0], X_RANGE[1] + 1):
        alpha_rows = np.flatnonzero(outer[:, x] >= 8)
        skin_rows = np.flatnonzero(hair_skin[:, x] > 0)
        if alpha_rows.size and skin_rows.size:
            covered_columns += 1
            distances.append(abs(int(alpha_rows.max()) - int(skin_rows[0])))
    coverage = covered_columns / total_columns
    within_four = float(np.mean(np.asarray(distances) <= 4)) if distances else 0.0
    p95 = float(np.percentile(distances, 95)) if distances else 999.0
    left_brow = brow_copy_run(active, BROW_LEFT)
    right_brow = brow_copy_run(active, BROW_RIGHT)

    anchors = semantic.get("left_lock_source_anchors", [])
    anchor_coverage = float(np.mean([point_covered(active, point, radius=5) for point in anchors])) if anchors else 0.0
    semantic_checks = semantic.get("checks", {})
    return_checks = return_edges.get("checks", {})
    blue_checks = blue_minus_brow.get("checks", {})
    full_blue_checks = full_blue.get("checks", {})
    smooth_checks = smooth_report.get("checks", {})
    darkest_checks = darkest_report.get("checks", {})
    checks = {
        "single_outer_silhouette_component": outer_component_count == 1,
        "active_component_count_matches_darkest_report": component_count == darkest_report.get("metrics", {}).get("active_component_count"),
        "active_outline_rooted_within_5px_of_parting": root_distance <= 5.0,
        "old_paired_internal_fragments_are_not_rendered": semantic_checks.get("old_paired_internal_fragments_rendered") is False,
        "false_horizontal_brow_bridge_is_not_rendered": semantic_checks.get("false_horizontal_brow_bridge_rendered") is False,
        "left_lock_has_faceward_and_hairward_arms": semantic_checks.get("left_lock_has_faceward_and_hairward_arms") is True,
        "central_tips_and_notches_share_one_silhouette": semantic_checks.get("central_hair_tips_and_skin_notches_share_one_silhouette") is True,
        "annotation_geometry_is_not_rendered": semantic_checks.get("annotation_pixels_rendered") is False,
        "all_left_lock_anchors_reach_darkest_ink_within_5px": anchor_coverage == 1.0,
        "left_lock_tip_is_reached": point_covered(active, semantic.get("left_lock_tip", [-99, -99])),
        "left_lock_return_rejoins_silhouette": point_covered(active, semantic.get("left_lock_return_join", [-99, -99])),
        "left_brow_not_copied_for_more_than_6px": left_brow["longest_run_within_2px"] <= 6,
        "right_brow_not_copied_for_more_than_6px": right_brow["longest_run_within_2px"] <= 6,
        "hair_skin_column_coverage_at_least_80pct": coverage >= 0.80,
        "hair_skin_distance_within_4px_at_least_85pct": within_four >= 0.85,
        "hair_skin_distance_p95_at_most_8px": p95 <= 8.0,
        "source_registration_stays_sub_2px": trace.get("affine_fit", {}).get("max_inlier_error_px", 999) < 2.0,
        "exactly_four_reviewed_return_edges": return_edges.get("reviewed_region_count") == 4,
        "return_edges_are_source_snapped": return_checks.get("all_paths_snap_within_5_5px") is True,
        "return_edges_have_continuous_source_paths": return_checks.get("all_paths_have_at_least_8_source_points") is True,
        "round_yellow_marker_is_rejected": return_checks.get("round_marker_dot_rejected") is True,
        "yellow_annotation_pixels_are_not_rendered": return_checks.get("yellow_marker_pixels_rendered") is False,
        "return_edges_do_not_copy_brows": return_checks.get("brow_curves_not_copied") is True,
        "return_edges_share_outer_boundary_color": return_checks.get("return_edges_share_outer_boundary_color") is True,
        "return_edges_are_material_classified": return_checks.get("return_edges_are_material_classified") is True,
        "skin_fill_is_not_traced_as_hair": return_checks.get("skin_fill_is_not_traced_as_hair") is True,
        "reviewed_blue_is_preserved": blue_checks.get("at_least_95_percent_of_blue_is_preserved") is True,
        "only_brow_overlap_is_removed": blue_checks.get("only_brow_overlap_was_removed") is True,
        "active_brow_overlap_is_zero": blue_checks.get("brow_overlap_is_zero") is True,
        "full_user_blue_registration_is_stable": full_blue_checks.get("registration_max_error_below_2px") is True,
        "prior_blue_is_preserved_in_full_guide": full_blue_checks.get("base_blue_is_preserved_except_brow") is True,
        "full_guide_brow_overlap_is_zero": full_blue_checks.get("active_brow_overlap_is_zero") is True,
        "added_geometry_comes_from_source_dark_ink": full_blue_checks.get("all_added_geometry_comes_from_source_dark_ink") is True,
        "source_trace_is_dark_ink": full_blue_checks.get("all_source_trace_pixels_are_dark_ink") is True,
        "user_guide_is_supported_by_source_ink": full_blue_checks.get("user_guide_supported_by_source_ink") is True,
        "smoothed_core_is_preserved": smooth_checks.get("all_clean_core_pixels_are_preserved") is True,
        "smoothing_drift_is_bounded": smooth_checks.get("smoothed_support_max_within_2px") is True,
        "smoothing_keeps_brows_excluded": smooth_checks.get("brow_overlap_is_zero") is True,
        "active_trace_uses_only_darkest_ink": darkest_checks.get("all_trace_pixels_are_luma_42_or_darker") is True,
        "darkest_core_is_preserved": darkest_checks.get("all_darkest_core_pixels_are_preserved") is True,
        "darkest_trace_keeps_brows_excluded": darkest_checks.get("brow_overlap_is_zero") is True,
    }
    passed = all(checks.values())
    payload = {
        "version": "varsity_bob_front_hair_boundary_quality_v11_darkest_ink",
        "passed": passed,
        "metrics": {
            "active_component_count": int(component_count),
            "outer_component_count": int(outer_component_count),
            "active_root_distance_px": round(root_distance, 3),
            "left_lock_anchor_coverage": round(anchor_coverage, 4),
            "hair_skin_column_coverage": round(coverage, 4),
            "hair_skin_within_4px_ratio": round(within_four, 4),
            "hair_skin_p95_distance_px": round(p95, 3),
            "left_brow_copy": left_brow,
            "right_brow_copy": right_brow,
            "reviewed_return_edge_count": return_edges.get("reviewed_region_count"),
            "return_edge_snap_maxima_px": [item.get("maximum_snap_distance_px") for item in return_edges.get("paths", [])],
        },
        "checks": checks,
        "artifacts": {
            "active_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_alpha.png",
            "semantic_report": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_report_v4.json",
            "return_edge_report": "outputs/generated/varsity_bob/front_hair_return_edges_report_v7.json",
            "blue_minus_brow_report": "outputs/generated/varsity_bob/front_hair_blue_minus_brow_report_v1.json",
            "full_blue_report": "outputs/generated/varsity_bob/front_hair_full_blue_source_ink_report_v2.json",
            "smooth_report": "outputs/generated/varsity_bob/front_hair_smoothed_source_ink_report_v1.json",
            "darkest_report": "outputs/generated/varsity_bob/front_hair_darkest_ink_report_v1.json",
            "review": "outputs/generated/varsity_bob/front_hair_boundary_quality_review_v1.png",
        },
    }
    REPORT_OUTPUT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")

    crop = (325, 135, 500, 240)
    x0, y0, x1, y1 = crop
    active_panel = source.copy()
    active_panel[active >= 8] = (235, 190, 76)
    brow_panel = active_panel.copy()
    for points in (BROW_LEFT, BROW_RIGHT):
        curve = np.round(points).astype(np.int32)
        cv2.polylines(brow_panel, [curve.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    left = labelled_panel(active_panel[y0:y1, x0:x1], "ACTIVE OUTER + FOUR RETURNS")
    right = labelled_panel(brow_panel[y0:y1, x0:x1], "ACTIVE HAIR / RED BROW EXCLUSION")
    footer = np.full((34, left.shape[1] * 2 + 7, 3), 24, dtype=np.uint8)
    text = f"PASS={passed}  component={component_count}  anchors={anchor_coverage:.2f}  brow runs={left_brow['longest_run_within_2px']}/{right_brow['longest_run_within_2px']}px"
    cv2.putText(footer, text, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (100, 235, 100) if passed else (60, 80, 245), 1, cv2.LINE_AA)
    separator = np.full((left.shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([np.hstack([left, separator, right]), footer]))
    print(REPORT_OUTPUT)
    print(REVIEW_OUTPUT)
    if not passed:
        for name, ok in checks.items():
            if not ok:
                print(f"FRONT HAIR QA REJECTED: {name}")
        raise SystemExit(1)
    print("FRONT HAIR QA ACCEPTED")


if __name__ == "__main__":
    main()
