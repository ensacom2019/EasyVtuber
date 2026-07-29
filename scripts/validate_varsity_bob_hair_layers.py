"""Validate that coarse hair groups remain distinct and source anchored."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v24.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"
TRACE_REPORT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_boundary_v3_source_edge_report.json"
QUALITY_REPORT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_boundary_quality_v1.json"


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    trace_report = json.loads(TRACE_REPORT_PATH.read_text(encoding="utf-8"))
    quality_report = json.loads(QUALITY_REPORT_PATH.read_text(encoding="utf-8"))
    groups = guide["groups"]
    errors: list[str] = []
    for name in ("hair_front", "hair_side_left", "hair_side_right", "hair_back"):
        if groups.get(name) != measurement[name]:
            errors.append(f"{name} differs from the source-traced measurement")
    front = groups["hair_front"]
    if front["parting_root"] != guide["landmarks"]["visible_parting_reference"]:
        errors.append("front hair is not rooted at the reviewed parting")
    if front["parting_root"] != [441, 94]:
        errors.append("front hair is still anchored to the outer silhouette apex instead of the source ink convergence")
    if len(front["bang_tip_sections"]) < 8:
        errors.append("front bang silhouette is simplified past the measured skin-transition sections")
    if front.get("front_side_seam_left", [None])[0] != front["parting_root"] or front.get("front_side_seam_right", [None])[0] != front["parting_root"]:
        errors.append("front hair coverage does not begin at the measured parting")
    expected_front_regions = ["main_fringe", "viewer_left_temple_lock", "viewer_right_ear_front_lock"]
    if front.get("user_boundary_reference", {}).get("ownership_regions") != expected_front_regions:
        errors.append("front hair does not include all three user-defined ownership regions")
    if front.get("user_boundary_reference", {}).get("state") != "coarse_ownership_reference_only_not_rendered":
        errors.append("the user annotation is still treated as rendered geometry")
    source_ink = front.get("source_ink_trace", {})
    if source_ink.get("state") != "active_darkest_source_ink_v12":
        errors.append("the clean source-ink trace is not the active front-hair candidate")
    if "faceward hair tips and hairward skin notches" not in source_ink.get("outline_construction", ""):
        errors.append("the lower front-hair edge is not represented as one semantic hair/skin silhouette")
    if source_ink.get("ownership_regions") != ["main_fringe", "viewer_left_temple_lock"]:
        errors.append("the active source-ink trace does not include the reviewed left temple lock")
    if source_ink.get("analysis_only_independent_regions") != ["viewer_right_ear_front_lock"]:
        errors.append("the unreviewed right ear-front lock is not explicitly analysis-only")
    if source_ink.get("mapped_boundary_bbox") != [321, 91, 512, 289]:
        errors.append("the reviewed user boundary mapping changed unexpectedly")
    if source_ink.get("source_edge_component_count") != 1 or source_ink.get("outline_is_single_connected_component") is not True:
        errors.append("the main-fringe source outline is not one connected component")
    if source_ink.get("invented_internal_splines_rendered") is not False:
        errors.append("manually interpolated internal hair splines are still active")
    if source_ink.get("outer_boundaries_source_snapped") is not True:
        errors.append("yellow and green outer guides are still manually interpolated")
    if source_ink.get("outer_boundary_line_width_px") != 1:
        errors.append("source-snapped outer guides are not rendered at the clean 1px width")
    if source_ink.get("internal_dark_mass_boundaries_rendered") is not False:
        errors.append("internal dark-mass analysis is still rendered")
    if source_ink.get("outer_boundaries_only_rendered") is not False:
        errors.append("the active front-hair overlay still claims to omit reviewed return seams")
    if source_ink.get("user_reviewed_connected_strand_seams_rendered") is not True:
        errors.append("the four user-reviewed return seams are not active")
    semantic = source_ink.get("semantic_silhouette_trace", {})
    if semantic.get("state") != "active_single_silhouette_with_source_inspected_left_lock_v4":
        errors.append("the single semantic silhouette is not active")
    returns = source_ink.get("reviewed_return_edges", {})
    if returns.get("state") != "active_darkest_source_ink_with_brow_subtraction_v12":
        errors.append("the four highlighted return edges are not active")
    if source_ink.get("independent_edge_components_rendered") is not False:
        errors.append("independent edge components are still rendered")
    if source_ink.get("face_feature_edges_rendered_as_hair_detail") is not False:
        errors.append("face-feature edges are still being promoted as front-hair detail")
    if source_ink.get("active_outline_root") != front["parting_root"]:
        errors.append("the active front-hair outline is not rooted at the reviewed parting")
    if trace_report.get("path_rendering", {}).get("final_render_component_count") != 1:
        errors.append("the rendered front-hair alpha is split into independent components")
    if trace_report.get("active_root_distance_px", 999) > 5:
        errors.append("the rendered outline is too far from the reviewed parting root")
    if trace_report.get("detail_candidates_rendered") is not False:
        errors.append("analysis-only detail candidates are still rendered")
    if quality_report.get("passed") is not True:
        errors.append("the active front-hair boundary failed the regression quality gate")
    quality_checks = quality_report.get("checks", {})
    for check in (
        "single_outer_silhouette_component",
        "active_component_count_matches_darkest_report",
        "active_outline_rooted_within_5px_of_parting",
        "old_paired_internal_fragments_are_not_rendered",
        "false_horizontal_brow_bridge_is_not_rendered",
        "left_lock_has_faceward_and_hairward_arms",
        "central_tips_and_notches_share_one_silhouette",
        "all_left_lock_anchors_reach_darkest_ink_within_5px",
        "left_lock_tip_is_reached",
        "left_lock_return_rejoins_silhouette",
        "hair_skin_column_coverage_at_least_80pct",
        "hair_skin_distance_within_4px_at_least_85pct",
        "left_brow_not_copied_for_more_than_6px",
        "right_brow_not_copied_for_more_than_6px",
        "exactly_four_reviewed_return_edges",
        "return_edges_are_source_snapped",
        "return_edges_have_continuous_source_paths",
        "round_yellow_marker_is_rejected",
        "yellow_annotation_pixels_are_not_rendered",
        "return_edges_do_not_copy_brows",
        "reviewed_blue_is_preserved",
        "only_brow_overlap_is_removed",
        "active_brow_overlap_is_zero",
        "full_user_blue_registration_is_stable",
        "prior_blue_is_preserved_in_full_guide",
        "full_guide_brow_overlap_is_zero",
        "added_geometry_comes_from_source_dark_ink",
        "source_trace_is_dark_ink",
        "user_guide_is_supported_by_source_ink",
        "smoothed_core_is_preserved",
        "smoothing_drift_is_bounded",
        "smoothing_keeps_brows_excluded",
        "active_trace_uses_only_darkest_ink",
        "darkest_core_is_preserved",
        "darkest_trace_keeps_brows_excluded",
    ):
        if quality_checks.get(check) is not True:
            errors.append(f"front-hair quality check failed: {check}")
    if source_ink.get("source_edge_snap_radius_px") != 5.5:
        errors.append("source edges are not snapped within the reviewed boundary radius")
    if "front_hair_boundary_v15_darkest_ink_overlay.png" not in preview:
        errors.append("preview does not render the semantic silhouette with four reviewed returns")
    if "front_hair_user_boundary_overlay_v1.png" in preview:
        errors.append("preview still renders the user's rough red annotation")
    if "viewer-left temple lock" not in front.get("coverage_policy", "") or "analysis-only" not in front.get("coverage_policy", ""):
        errors.append("the reviewed left lock and deferred right lock are not distinguished in coverage policy")
    for name in ("hair_side_left", "hair_side_right"):
        side = groups[name]
        width = side["bbox"][2] - side["bbox"][0]
        if width < 110:
            errors.append(f"{name} is still a narrow ear-adjacent lock instead of the full non-bang side mass")
        if not side["draw_through_required"]:
            errors.append(f"{name} lacks draw-through behind its ear")
        if side["parting_root"] != guide["landmarks"]["visible_parting_reference"]:
            errors.append(f"{name} is not split from the reviewed parting root")
        if "all visible non-bang hair" not in side["definition"]:
            errors.append(f"{name} does not own the full non-bang hair mass")
    back = groups["hair_back"]
    if not back["draw_through_required"] or not back["hidden_head_overlap"]:
        errors.append("back hair lacks hidden draw-through behind the head")
    if back["bbox"] != [281, 53, 552, 311]:
        errors.append("back-hair exterior bbox differs from the pixel trace")
    if back.get("lower_inner_boundary", [None])[0] != back["outer_left"][-1] or back.get("lower_inner_boundary", [None])[-1] != back["outer_right"][-1]:
        errors.append("back-hair lower closure does not join both source-traced hair endpoints")
    if len(back["outer_left"]) < 45 or len(back["outer_right"]) < 55:
        errors.append("back-hair exterior was simplified past the visible strand tips")
    if back["separate_wisp_candidates"]:
        errors.append("back-hair exterior still duplicates wisps outside the traced contour")
    if back.get("role") != "hidden draw-through underlay, not a third visible front-view hair region":
        errors.append("back hair is still treated as a third visible front-view hair region")
    if groups["hair_side_left"]["outer_edge"] != back["outer_left"]:
        errors.append("viewer-left side hair does not inherit the full viewer-left outer silhouette")
    if groups["hair_side_right"]["outer_edge"] != back["outer_right"][1:]:
        errors.append("viewer-right side hair does not inherit the full viewer-right outer silhouette")
    if measurement["layer_order"][:3] != ["hair_back", "head_face_base", "ears"]:
        errors.append("back hair is not behind the head and ears")
    for literal in ('id="hair-front"', 'id="hair-side"', 'id="hair-back"', "drawHairFront", "drawHairSide", "drawHairBack"):
        if literal not in preview:
            errors.append(f"preview is missing hair review literal: {literal}")
    if errors:
        for error in errors:
            print(f"HAIR GUIDE REJECTED: {error}")
        raise SystemExit(1)
    print("HAIR GUIDE ACCEPTED AS A SEPARATE-PANEL REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
