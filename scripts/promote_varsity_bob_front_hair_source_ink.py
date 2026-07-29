"""Promote the clean front-hair source-ink trace across project metadata."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs" / "generated" / "varsity_bob"


def load(name: str) -> dict:
    return json.loads((OUTPUTS / name).read_text(encoding="utf-8"))


def save(name: str, payload: dict) -> None:
    (OUTPUTS / name).write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def append_once(values: list[str], item: str) -> None:
    if item not in values:
        values.append(item)


def main() -> None:
    measurement = load("hair_layer_measurement_v24.json")
    quality = load("front_hair_boundary_quality_v1.json")
    if quality.get("passed") is not True:
        raise SystemExit("front-hair promotion blocked: regression quality gate failed")

    guide = load("measured_semantic_guide_v3.json")
    guide["version"] = "measured_semantic_guide_v43_four_reviewed_return_edges"
    guide["measurement_method"] = (
        "the user boundary is registered to the source as a search prior; the active main fringe is a single "
        "parting-connected envelope whose top follows source hair ink and whose bottom follows the reviewed "
        "forehead hair/skin boundary; the false brow-following bridge remains rejected, and exactly four user-highlighted return seams are registered and snapped point-by-point to source ink"
    )
    for name in ("hair_front", "hair_side_left", "hair_side_right", "hair_back"):
        guide["groups"][name] = measurement[name]
    acceptance = guide["acceptance"]
    acceptance["hair_layout"] = "parting_connected_semantic_silhouette_with_four_reviewed_returns"
    acceptance["hair_measurement"] = "outputs/generated/varsity_bob/hair_layer_measurement_v24.json"
    acceptance["front_hair_source_ink_trace"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_mask.png"
    acceptance["front_hair_source_ink_review"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png"
    acceptance["front_hair_source_ink_report"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_report.json"
    acceptance["front_hair_quality_report"] = "outputs/generated/varsity_bob/front_hair_boundary_quality_v1.json"
    acceptance["front_hair_quality_metrics"] = quality["metrics"]
    acceptance["front_hair_semantic_silhouette_report"] = "outputs/generated/varsity_bob/front_hair_semantic_silhouette_report_v4.json"
    acceptance["front_hair_return_edge_report"] = "outputs/generated/varsity_bob/front_hair_return_edges_report_v7.json"
    acceptance.pop("front_hair_connected_strand_report", None)
    acceptance["front_hair_boundary_reference"] = "workspace/source_character/varsity_bob/user_front_hair_boundary_reference_v3.png"
    acceptance.pop("front_hair_inside_seed_mapping_report", None)
    save("measured_semantic_guide_v3.json", guide)

    manifest = load("character_manifest.json")
    manifest["guide"]["version"] = guide["version"]
    hair_layers = manifest["guide"]["hair_layers"]
    hair_layers["measurement"] = "outputs/generated/varsity_bob/hair_layer_measurement_v24.json"
    hair_layers["front_source_ink_overlay"] = "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_overlay.png"
    hair_layers["front_source_ink_review"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png"
    hair_layers["front_user_boundary_role"] = "registration guide only; red pixels are not rendered"
    hair_layers["front_semantic_silhouette_review"] = "outputs/generated/varsity_bob/front_hair_semantic_silhouette_review_v4.png"
    hair_layers["front_return_edges_review"] = "outputs/generated/varsity_bob/front_hair_return_edges_review_v7_material_aware.png"
    hair_layers["front_material_review"] = "outputs/generated/varsity_bob/front_hair_material_classification_review_v1.png"
    hair_layers.pop("front_connected_strand_review", None)
    hair_layers["state"] = "parting_connected_semantic_silhouette_with_four_reviewed_returns"
    save("character_manifest.json", manifest)

    status = load("project_status.json")
    status["guide_state"] = guide["version"]
    status["hair_guide_state"] = "parting_connected_semantic_silhouette_with_four_reviewed_returns"
    status["hair_measurement"] = "outputs/generated/varsity_bob/hair_layer_measurement_v24.json"
    status["front_hair_source_ink_trace"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_mask.png"
    status["front_hair_source_ink_overlay"] = "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_overlay.png"
    status["front_hair_source_ink_review"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png"
    status["front_hair_source_ink_report"] = "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_report.json"
    status["front_hair_quality_report"] = "outputs/generated/varsity_bob/front_hair_boundary_quality_v1.json"
    status["front_hair_semantic_silhouette_report"] = "outputs/generated/varsity_bob/front_hair_semantic_silhouette_report_v4.json"
    status["front_hair_return_edge_report"] = "outputs/generated/varsity_bob/front_hair_return_edges_report_v7.json"
    status.pop("front_hair_connected_strand_report", None)
    status["front_hair_boundary_reference"] = "workspace/source_character/varsity_bob/user_front_hair_boundary_reference_v3.png"
    status.pop("front_hair_inside_seed_mapping_report", None)
    status["next_gate"] = "visual_review_of_four_source_snapped_return_edges_before_part_generation"
    save("project_status.json", status)

    validation = load("preview_validation.json")
    validation["version"] = "varsity_bob_preview_validation_v43_four_reviewed_return_edges"
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_boundary_v3_mapped_review.png")
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png")
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_boundary_quality_review_v1.png")
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_semantic_silhouette_review_v4.png")
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_return_edges_review_v7_material_aware.png")
    append_once(validation["review_images"], "outputs/generated/varsity_bob/front_hair_material_classification_review_v1.png")
    append_once(validation["measurement_reports"], "outputs/generated/varsity_bob/hair_layer_measurement_v24.json")
    append_once(validation["measurement_reports"], "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_report.json")
    append_once(validation["measurement_reports"], "outputs/generated/varsity_bob/front_hair_boundary_quality_v1.json")
    append_once(validation["measurement_reports"], "outputs/generated/varsity_bob/front_hair_semantic_silhouette_report_v4.json")
    append_once(validation["measurement_reports"], "outputs/generated/varsity_bob/front_hair_return_edges_report_v7.json")
    validation["checks"]["user_red_annotation_is_reference_only_and_not_rendered"] = True
    validation["checks"]["front_hair_active_geometry_follows_source_ink"] = True
    validation["checks"].pop("front_hair_preserves_user_defined_minimum_extent", None)
    validation["checks"].pop("front_hair_internal_strand_seams_are_recorded", None)
    validation["checks"].pop("right_ear_front_lock_stops_at_source_side_hair_merge", None)
    validation["checks"]["front_hair_dark_mass_boundaries_are_source_pixel_derived"] = True
    validation["checks"]["manual_internal_hair_splines_are_inactive"] = True
    validation["checks"]["yellow_and_green_outer_guides_are_source_snapped"] = True
    validation["checks"]["source_snapped_outer_guides_are_smoothed_at_one_pixel"] = True
    validation["checks"].pop("front_hair_preview_renders_outer_boundaries_only", None)
    validation["checks"]["internal_dark_mass_analysis_is_not_rendered"] = True
    validation["checks"]["new_user_boundary_is_affine_mapped_with_sub_2px_error"] = True
    validation["checks"]["tiny_marker_loops_and_dangling_strokes_are_excluded"] = True
    validation["checks"]["front_hair_main_outline_is_one_connected_component"] = True
    validation["checks"].pop("both_user_marked_ear_front_locks_are_preserved", None)
    validation["checks"].pop("selected_flyaways_use_both_source_boundaries", None)
    validation["checks"].pop("forehead_detail_uses_hair_skin_gap_boundaries", None)
    validation["checks"]["face_feature_edges_are_not_promoted_as_hair_detail"] = True
    validation["checks"]["independent_edge_components_are_analysis_only"] = True
    validation["checks"]["active_front_hair_outline_is_rooted_at_parting"] = True
    validation["checks"].pop("lower_front_hair_edge_requires_hair_above_and_skin_below", None)
    validation["checks"]["lower_front_hair_edge_follows_reviewed_forehead_skin_boundary"] = True
    validation["checks"]["front_hair_quality_regression_passed"] = True
    validation["checks"]["brow_copy_run_is_limited"] = True
    validation["checks"]["hair_skin_column_coverage_is_validated"] = True
    validation["checks"]["front_hair_tips_and_skin_notches_share_one_ordered_silhouette"] = True
    validation["checks"]["false_horizontal_brow_bridge_is_rejected"] = True
    validation["checks"]["left_lock_has_faceward_and_hairward_source_inspected_arms"] = True
    validation["checks"]["exactly_four_user_highlighted_return_edges_are_source_snapped"] = True
    validation["checks"]["yellow_round_marker_dot_is_rejected"] = True
    validation["checks"]["yellow_highlighter_pixels_are_not_rendered"] = True
    validation["checks"]["user_annotation_defines_roi_only_not_path_geometry"] = True
    validation["checks"].pop("ear_front_locks_are_deferred_to_side_hair_review", None)
    validation["checks"].pop("new_user_filled_inside_seed_is_affine_mapped_with_sub_2px_error", None)
    validation["checks"].pop("front_hair_edges_are_searched_outward_from_the_new_inside_seed", None)
    validation["checks"]["face_and_ear_interior_noise_is_hair_context_filtered"] = True
    validation["next_gate"] = "visual review of the QA-passed outer silhouette and four source-snapped return seams before part generation"
    save("preview_validation.json", validation)


if __name__ == "__main__":
    main()
