from __future__ import annotations

import json
from pathlib import Path

from chisa_model_rules import RIG_RULES_VERSION, validate_rules


ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "README.md",
    "project_status.json",
    "docs/00_direction.md",
    "docs/01_reference_first_pipeline.md",
    "docs/02_part_taxonomy.md",
    "docs/03_validation_policy.md",
    "docs/04_body_construction_reference.md",
    "docs/05_chisa_character_source.md",
    "docs/06_production_playbook.md",
    "docs/07_detailed_face_rigging.md",
    "docs/templates/character_project_spec.template.json",
    "tools/joint_marker.html",
    "tools/dataset_server.py",
    "datasets/joint_annotations/README.md",
    "references/reference_links.json",
    "references/body_construction/body_construction_refs.json",
    "references/body_construction/body_construction_pose_progression.png",
    "references/body_construction/body_construction_female_cylinder_notes.png",
    "references/body_construction/body_construction_simplified_blocks.png",
    "references/body_construction/body_construction_colored_mannequin_outline.png",
    "references/body_construction/body_construction_front_side_mannequin.png",
    "references/body_construction/body_construction_pose_sketch_study.png",
    "references/body_construction/body_construction_skeleton_mannequin_overlay.png",
    "workspace/source_character/chisa/source_character_refs.json",
    "workspace/source_character/chisa/ref_character_sheet.png",
    "workspace/source_character/chisa/ref_key_art_pose.png",
    "workspace/source_character/chisa/ref_side_weapon_pose.png",
    "workspace/source_character/chisa/chisa_a_pose_source.png",
    "outputs/generated/chisa/chisa_process_report.md",
    "outputs/generated/chisa/chisa_preview_submission.md",
    "outputs/generated/chisa/gpt_image_parts/USER_LOCKED_PLACEMENT.json",
    "outputs/generated/chisa/gpt_image_parts/chisa_layer_placement.json",
    "outputs/generated/chisa/chisa_source_based_joint_evidence.json",
    "outputs/generated/chisa/chisa_user_joint_coordinates.json",
    "outputs/generated/chisa/chisa_body_construction_from_user_joints.json",
    "outputs/generated/chisa/chisa_part_plan_from_user_joints.json",
    "outputs/generated/chisa/chisa_user_joint_pipeline_validation.json",
    "outputs/generated/chisa/chisa_separated_parts_manifest.json",
    "outputs/generated/chisa/chisa_parts_validation.json",
    "outputs/generated/chisa/chisa_recomposed_from_separated_parts.png",
    "outputs/generated/chisa/chisa_rigging_fill_candidate_manifest.json",
    "outputs/generated/chisa/chisa_rigging_candidate_source_pose_composite.png",
    "outputs/generated/chisa/chisa_rigging_candidate_raw_composite.png",
    "outputs/generated/chisa/chisa_color_preserved_rigging_guides_manifest.json",
    "outputs/generated/chisa/chisa_color_preserved_rigging_composite.png",
    "outputs/generated/chisa/chisa_single_body_parts_manifest.json",
    "outputs/generated/chisa/chisa_single_body_composite.png",
    "outputs/generated/chisa/previews/01_reference_intake_preview.png",
    "outputs/generated/chisa/previews/02_character_consistency_preview.png",
    "outputs/generated/chisa/previews/02b_body_construction_preview.png",
    "outputs/generated/chisa/previews/03_a_pose_source.png",
    "outputs/generated/chisa/previews/04_source_based_joint_evidence_preview.png",
    "outputs/generated/chisa/previews/04_user_joint_coordinates_preview.png",
    "outputs/generated/chisa/previews/05_body_construction_from_user_joints.png",
    "outputs/generated/chisa/previews/06_part_groups_from_user_joints.png",
    "outputs/generated/chisa/previews/07_candidate_masks_from_user_joints.png",
    "outputs/generated/chisa/previews/08_layer_order_from_user_joints.png",
    "outputs/generated/chisa/previews/09_pipeline_check_from_user_joints.png",
    "outputs/generated/chisa/previews/10_part_masks_separated.png",
    "outputs/generated/chisa/previews/11_separated_parts_contact_sheet.png",
    "outputs/generated/chisa/previews/12_source_vs_recomposed_parts.png",
    "outputs/generated/chisa/previews/13_layer_stack_preview.png",
    "outputs/generated/chisa/previews/14_hidden_fill_areas_overlay.png",
    "outputs/generated/chisa/previews/15_hidden_fill_masks_contact_sheet.png",
    "outputs/generated/chisa/previews/16_rigging_candidate_parts_contact_sheet.png",
    "outputs/generated/chisa/previews/17_rigging_candidate_composite_check.png",
    "outputs/generated/chisa/previews/18_color_preserved_parts_contact_sheet.png",
    "outputs/generated/chisa/previews/19_redraw_needed_masks_contact_sheet.png",
    "outputs/generated/chisa/previews/20_redraw_needed_areas_overlay.png",
    "outputs/generated/chisa/previews/21_color_preserved_composite_check.png",
    "outputs/generated/chisa/previews/22_rejected_vs_color_preserved_comparison.png",
    "outputs/generated/chisa/previews/23_single_body_parts_contact_sheet.png",
    "outputs/generated/chisa/previews/24_single_body_masks_contact_sheet.png",
    "outputs/generated/chisa/previews/25_single_body_composite_check.png",
    "outputs/generated/chisa/previews/26_single_body_layer_plan.png",
    "outputs/generated/chisa/parts/full_canvas/010_hair_back.png",
    "outputs/generated/chisa/parts/full_canvas/020_body_lower.png",
    "outputs/generated/chisa/parts/full_canvas/022_leg_right.png",
    "outputs/generated/chisa/parts/full_canvas/023_leg_left.png",
    "outputs/generated/chisa/parts/full_canvas/024_skirt_pelvis.png",
    "outputs/generated/chisa/parts/full_canvas/030_body_upper.png",
    "outputs/generated/chisa/parts/full_canvas/040_arm_right.png",
    "outputs/generated/chisa/parts/full_canvas/041_arm_left.png",
    "outputs/generated/chisa/parts/full_canvas/050_head_face_base.png",
    "outputs/generated/chisa/parts/full_canvas/060_hair_side_right.png",
    "outputs/generated/chisa/parts/full_canvas/061_hair_side_left.png",
    "outputs/generated/chisa/parts/full_canvas/070_hair_front.png",
    "outputs/generated/chisa/parts/full_canvas/080_face_features.png",
    "outputs/generated/chisa/parts/full_canvas/085_accessory_necktie.png",
    "outputs/generated/chisa/parts/full_canvas/090_accessory_hair_ribbon.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/010_hair_back.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/020_body_lower.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/022_leg_right.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/023_leg_left.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/024_skirt_pelvis.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/030_body_upper.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/040_arm_right.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/041_arm_left.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/050_head_face_base.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/060_hair_side_right.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/061_hair_side_left.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/070_hair_front.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/080_face_features.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/085_accessory_necktie.png",
    "outputs/generated/chisa/parts_rigging_candidates/full_canvas/090_accessory_hair_ribbon.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/010_hair_back.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/020_body_lower.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/022_leg_right.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/023_leg_left.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/024_skirt_pelvis.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/030_body_upper.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/040_arm_right.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/041_arm_left.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/050_head_face_base.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/060_hair_side_right.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/061_hair_side_left.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/070_hair_front.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/080_face_features.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/085_accessory_necktie.png",
    "outputs/generated/chisa/parts_rigging_color_preserved/full_canvas/090_accessory_hair_ribbon.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/010_hair_back.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/030_body_merged.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/050_head_face_base.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/060_hair_side_right.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/061_hair_side_left.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/070_hair_front.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/080_face_features.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/085_accessory_necktie.png",
    "outputs/generated/chisa/parts_single_body/full_canvas/090_accessory_hair_ribbon.png",
    "outputs/live2d/chisa_cubism_import/chisa_cubism_import.psd",
    "outputs/live2d/chisa_cubism_import/rig_rules.json",
    "outputs/live2d/chisa_cubism_import/RIG_RULES.md",
    "outputs/live2d/chisa_cubism_import/face_rig_spec.json",
    "outputs/live2d/chisa_cubism_import/artmesh_setup_guide.json",
    "outputs/live2d/chisa_cubism_import/cubism_artmesh_boxes.csv",
    "outputs/live2d/chisa_cubism_import/ARTMESH_SETUP_GUIDE.md",
    "outputs/live2d/chisa_cubism_import/previews/chisa_artmesh_boxes_preview.png",
    "outputs/live2d/chisa_cubism_import/previews/chisa_cubism_import_source_diff.png",
    "outputs/live2d/chisa_cubism_import/parameter_keyform_guide.json",
    "outputs/live2d/chisa_cubism_import/cubism_parameter_keyforms.csv",
    "outputs/live2d/chisa_cubism_import/PARAMETER_KEYFORM_GUIDE.md",
    "outputs/live2d/chisa_cubism_import/FIRST_PASS_RIG_SEQUENCE.md",
    "outputs/live2d/chisa_cubism_import/chisa_rig_preview.html",
    "outputs/live2d/chisa_cubism_import/previews/chisa_idle_blink_sway_preview.gif",
    "outputs/live2d/chisa_cubism_import/previews/chisa_head_xy_preview.gif",
    "outputs/live2d/chisa_cubism_import/previews/chisa_face_rig_preview.gif",
    "outputs/live2d/chisa_cubism_import/previews/chisa_detailed_face_parts_contact_sheet.png",
    "outputs/live2d/chisa_cubism_import/motions/face_rig_test.motion3.json",
    "outputs/live2d/chisa_cubism_import/previews/chisa_motion_preview_contact_sheet.png",
    "outputs/live2d/chisa_cubism_import/INSTALL_CUBISM_AND_RESUME.md",
    "outputs/live2d/chisa_cubism_import/cubism_launcher_report.json",
    "outputs/live2d/chisa_cubism_import/CUBISM_OPEN_STATUS.md",
    "outputs/live2d/chisa_cubism_import/CUBISM_SAVE_STATUS.md",
    "outputs/live2d/chisa_cubism_export/README_EXPECTED_EXPORT.md",
    "outputs/live2d/chisa_cubism_export/CHISA_EXPORT_QA.md",
    "outputs/live2d/chisa_cubism_export/chisa_export_validation.json",
    "outputs/live2d/chisa_cubism_export/motions/idle_blink_sway.motion3.json",
    "outputs/live2d/chisa_cubism_export/motions/head_xy_test.motion3.json",
    "outputs/live2d/chisa_vtube_studio_package/vts_handoff_plan.json",
    "outputs/live2d/chisa_vtube_studio_package/README_VTUBE_STUDIO_HANDOFF.md",
    "outputs/live2d/chisa_vtube_studio_package/POST_EXPORT_QA_CHECKLIST.md",
    "references/live2d_reference_reset_package_20260701_104727.zip",
]


def main() -> int:
    missing = [rel for rel in REQUIRED if not (ROOT / rel).exists()]
    status = json.loads((ROOT / "project_status.json").read_text(encoding="utf-8"))
    template = json.loads(
        (ROOT / "docs/templates/character_project_spec.template.json").read_text(
            encoding="utf-8"
        )
    )
    errors = []
    if missing:
        errors.append({"missing": missing})
    if status.get("approach") != "reference_first":
        errors.append({"approach": status.get("approach")})
    if status.get("old_process") != "discarded":
        errors.append({"old_process": status.get("old_process")})
    if status.get("production_playbook") != "docs/06_production_playbook.md":
        errors.append({"production_playbook": status.get("production_playbook")})
    if (
        status.get("new_character_spec_template")
        != "docs/templates/character_project_spec.template.json"
    ):
        errors.append(
            {"new_character_spec_template": status.get("new_character_spec_template")}
        )
    if template.get("approach") != "reference_first":
        errors.append({"template_approach": template.get("approach")})
    rule_errors = validate_rules()
    if rule_errors:
        errors.append({"active_rig_rules": rule_errors})
    active_version = status.get("current_character", {}).get("active_rig_rules_version")
    if active_version != RIG_RULES_VERSION:
        errors.append({"active_rig_rules_version": active_version, "expected": RIG_RULES_VERSION})
    result = {
        "project": str(ROOT),
        "ok": not errors,
        "errors": errors,
        "required_count": len(REQUIRED),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
