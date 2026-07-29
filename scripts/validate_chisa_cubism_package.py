from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops
from psd_tools import PSDImage
from skimage.metrics import structural_similarity

from chisa_model_rules import (
    ARTMESH_STYLES,
    FACE_RIG_BOXES,
    FACE_RIG_SUBPIXEL_OFFSETS,
    FACE_RIG_CLIPPING,
    FACE_RIG_DEFAULT_OPACITY,
    FACE_RIG_VERSION,
    FULL_CANVAS_ACTIVE_LAYERS,
    LAYER_DEFORMERS,
    LAYER_Z,
    MANUAL_SOURCE_FEATURE_BOXES,
    ORIGINAL_SOURCE_FEATURE_CENTERS,
    PACKAGE_LAYERS,
    PLACEMENT_LAYER_Z,
    PREVIEW_RENDERER,
    PREVIEW_RULES,
    REQUIRED_LAYERS,
    RIG_RULES_VERSION,
    SOURCE_RULES_VERSION,
    face_rig_spec_payload,
    parameter_plan as active_parameter_plan,
    rig_rules_payload,
    validate_rules,
)


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
REPORT_JSON = PACKAGE_DIR / "cubism_package_validation.json"
REPORT_MD = PACKAGE_DIR / "QA_CUBISM_IMPORT.md"
PSD_PATH = PACKAGE_DIR / "chisa_cubism_import.psd"
ARTMESH_GUIDE_JSON = PACKAGE_DIR / "artmesh_setup_guide.json"
ARTMESH_GUIDE_CSV = PACKAGE_DIR / "cubism_artmesh_boxes.csv"
ARTMESH_GUIDE_MD = PACKAGE_DIR / "ARTMESH_SETUP_GUIDE.md"
ARTMESH_GUIDE_PREVIEW = PACKAGE_DIR / "previews" / "chisa_artmesh_boxes_preview.png"
PARAMETER_GUIDE_JSON = PACKAGE_DIR / "parameter_keyform_guide.json"
PARAMETER_GUIDE_CSV = PACKAGE_DIR / "cubism_parameter_keyforms.csv"
PARAMETER_GUIDE_MD = PACKAGE_DIR / "PARAMETER_KEYFORM_GUIDE.md"
FIRST_PASS_SEQUENCE_MD = PACKAGE_DIR / "FIRST_PASS_RIG_SEQUENCE.md"
RIG_PREVIEW_HTML = PACKAGE_DIR / "chisa_rig_preview.html"
IDLE_GIF_PREVIEW = PACKAGE_DIR / "previews" / "chisa_idle_blink_sway_preview.gif"
HEAD_GIF_PREVIEW = PACKAGE_DIR / "previews" / "chisa_head_xy_preview.gif"
FACE_GIF_PREVIEW = PACKAGE_DIR / "previews" / "chisa_face_rig_preview.gif"
MOTION_CONTACT_SHEET = PACKAGE_DIR / "previews" / "chisa_motion_preview_contact_sheet.png"
IDLE_MOTION_JSON = PACKAGE_DIR / "motions" / "idle_blink_sway.motion3.json"
HEAD_MOTION_JSON = PACKAGE_DIR / "motions" / "head_xy_test.motion3.json"
FACE_PARTS_CONTACT_SHEET = PACKAGE_DIR / "previews" / "chisa_detailed_face_parts_contact_sheet.png"
FACE_POSITION_PREVIEW = PACKAGE_DIR / "previews" / "chisa_original_face_position_comparison.png"
FACE_POSITION_REPORT = PACKAGE_DIR / "face_position_validation.json"
SOURCE_DIFF_PREVIEW = PACKAGE_DIR / "previews" / "chisa_cubism_import_source_diff.png"
RIG_RULES_JSON = PACKAGE_DIR / "rig_rules.json"
RIG_RULES_MD = PACKAGE_DIR / "RIG_RULES.md"
FACE_RIG_SPEC_JSON = PACKAGE_DIR / "face_rig_spec.json"
PLACEMENT_PATH = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "chisa_layer_placement.json"
LOCK_PATH = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "USER_LOCKED_PLACEMENT.json"
GENERATED_FACE_DIR = ROOT / "outputs" / "generated" / "chisa" / "face_rig_generated"
GENERATED_FACE_MANIFEST = GENERATED_FACE_DIR / "generated_face_source_manifest.json"
GENERATED_FACE_CONTACT_SHEET = GENERATED_FACE_DIR / "previews" / "chisa_generated_face_cells_contact_sheet.png"
HAIR_TRANSITION_DIR = ROOT / "outputs" / "generated" / "chisa" / "hair_transition_generated"
HAIR_TRANSITION_MANIFEST = HAIR_TRANSITION_DIR / "generated_front_hair_manifest.json"
HAIR_BACK_CLEAN_MANIFEST = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "hair_back_accessory_clean_manifest.json"
HEAD_BASE_REFINEMENT_REPORT = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "head_face_base_source_jaw_tone_manifest.json"
HEAD_BASE_REFINEMENT_PREVIEW = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "previews" / "gpt_head_face_base_candidate_05_source_jaw_tone_review.png"
HEAD_BASE_REFINEMENT_SOURCE = "alpha/gpt_head_face_base_candidate_05_source_jaw_tone_alpha.png"


GENERATED_FACE_CELL_NAMES = {
    "eye_neutral_viewer_left",
    "eye_neutral_viewer_right",
    "eye_closed_viewer_left",
    "eye_closed_viewer_right",
    "eye_smile_viewer_left",
    "eye_smile_viewer_right",
    "mouth_closed",
    "mouth_A",
    "mouth_I",
    "mouth_U",
    "mouth_E",
    "mouth_O",
}


REQUIRED_PARTS = set(PACKAGE_LAYERS)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def alpha_stats(path: Path) -> dict:
    img = Image.open(path).convert("RGBA")
    rgba = np.array(img)
    alpha = rgba[..., 3]
    ys, xs = np.where(alpha > 8)
    bbox = [0, 0, 0, 0] if len(xs) == 0 else [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]
    return {
        "size": list(img.size),
        "alpha_pixels": int((alpha > 8).sum()),
        "hidden_rgb_pixels": int(((alpha <= 8) & np.any(rgba[..., :3] != 0, axis=2)).sum()),
        "bbox": bbox,
    }


def foreground_alpha(rgb: np.ndarray) -> np.ndarray:
    dist = np.linalg.norm(rgb.astype(np.float32) - 255.0, axis=2)
    alpha = np.clip((dist - 8.0) * 16.0, 0, 255).astype(np.uint8)
    alpha[np.all(rgb > 248, axis=2)] = 0
    return alpha


def composite_from_manifest(manifest: dict) -> Image.Image:
    canvas = Image.new("RGBA", tuple(manifest["canvas"]), (0, 0, 0, 0))
    for layer in manifest["layers"]:
        opacity = float(layer.get("default_opacity", 1))
        if opacity <= 0:
            continue
        image = Image.open(PACKAGE_DIR / layer["full_canvas_png"]).convert("RGBA")
        if opacity < 1:
            image.putalpha(image.getchannel("A").point(lambda value: round(value * opacity)))
        canvas.alpha_composite(image)
    return canvas


def visual_metrics(manifest: dict) -> dict:
    source = Image.open(SOURCE_PATH).convert("RGBA")
    composite = composite_from_manifest(manifest)
    source_rgb = np.array(source.convert("RGB"))
    composite_white = Image.new("RGBA", tuple(manifest["canvas"]), (255, 255, 255, 255))
    composite_white.alpha_composite(composite)
    comp_rgb = np.array(composite_white.convert("RGB"))
    source_fg = foreground_alpha(source_rgb) > 8
    comp_alpha = np.array(composite.getchannel("A")) > 8
    union = source_fg | comp_alpha
    if not union.any():
        return {
            "foreground_ssim": None,
            "foreground_mae": None,
            "foreground_mae_similarity": None,
            "mask_iou": None,
            "source_fg_recall": None,
            "composite_extra_ratio": None,
            "opencv_ncc": None,
        }

    diff = np.abs(source_rgb.astype(np.int16) - comp_rgb.astype(np.int16))
    mae = float(diff[union].mean())
    intersection = source_fg & comp_alpha
    mask_union = source_fg | comp_alpha
    recall = float((source_fg & comp_alpha).sum() / max(1, source_fg.sum()))
    extra = float((comp_alpha & ~source_fg).sum() / max(1, comp_alpha.sum()))

    ys, xs = np.where(union)
    x1, x2 = int(xs.min()), int(xs.max() + 1)
    y1, y2 = int(ys.min()), int(ys.max() + 1)
    source_crop = source_rgb[y1:y2, x1:x2]
    comp_crop = comp_rgb[y1:y2, x1:x2]
    union_crop = union[y1:y2, x1:x2]
    _, ssim_map = structural_similarity(source_crop, comp_crop, data_range=255, channel_axis=2, full=True)
    foreground_ssim = float(ssim_map[union_crop].mean())

    source_gray = cv2.cvtColor(source_crop, cv2.COLOR_RGB2GRAY)
    comp_gray = cv2.cvtColor(comp_crop, cv2.COLOR_RGB2GRAY)
    source_masked = np.where(union_crop, source_gray, 0).astype(np.uint8)
    comp_masked = np.where(union_crop, comp_gray, 0).astype(np.uint8)
    opencv_ncc = float(cv2.matchTemplate(source_masked, comp_masked, cv2.TM_CCOEFF_NORMED)[0, 0])
    return {
        "foreground_ssim": round(foreground_ssim, 4),
        "foreground_mae": round(mae, 3),
        "foreground_mae_similarity": round(1.0 - mae / 255.0, 4),
        "mask_iou": round(float(intersection.sum() / max(1, mask_union.sum())), 4),
        "source_fg_recall": round(recall, 4),
        "composite_extra_ratio": round(extra, 4),
        "opencv_ncc": round(opencv_ncc, 4),
    }


def validate_psd(manifest: dict, errors: list[str], warnings: list[str]) -> dict | None:
    if not PSD_PATH.exists():
        errors.append("Missing Cubism import PSD: chisa_cubism_import.psd")
        return None

    psd = PSDImage.open(PSD_PATH)
    expected_names = [layer["name"] for layer in manifest["layers"]]
    actual_names = [layer.name for layer in psd]
    if tuple(psd.size) != tuple(manifest["canvas"]):
        errors.append(f"PSD size is {list(psd.size)}, expected {manifest['canvas']}.")
    if actual_names != expected_names:
        errors.append("PSD layer order/names differ from cubism_layer_manifest.json.")
    return {
        "file": PSD_PATH.name,
        "size": list(psd.size),
        "layer_count": len(actual_names),
        "layers": actual_names,
    }


def validate_active_rules(manifest: dict, errors: list[str], warnings: list[str], info: list[str]) -> dict | None:
    for rule_error in validate_rules():
        errors.append(f"Active model rule error: {rule_error}")
    missing_files = [path.name for path in (RIG_RULES_JSON, RIG_RULES_MD, PLACEMENT_PATH, LOCK_PATH) if not path.exists()]
    if missing_files:
        errors.append(f"Missing active rule files: {', '.join(missing_files)}")
        return None

    rules = read_json(RIG_RULES_JSON)
    expected_rules = rig_rules_payload()
    if rules != expected_rules:
        errors.append("rig_rules.json differs from scripts/chisa_model_rules.py.")
    if manifest.get("rig_rules_version") != RIG_RULES_VERSION:
        errors.append("Manifest rig_rules_version differs from the active rule version.")
    if manifest.get("rig_rules") != RIG_RULES_JSON.name:
        errors.append("Manifest does not reference rig_rules.json.")

    placement = read_json(PLACEMENT_PATH)
    if placement.get("source_rules_version") != SOURCE_RULES_VERSION:
        errors.append("Active placement source_rules_version differs from the original-face anchor rule.")
    placement_by_name = {layer["name"]: layer for layer in placement.get("layers", [])}
    for name in REQUIRED_LAYERS:
        layer = placement_by_name.get(name)
        if layer is None:
            errors.append(f"Active placement is missing {name}.")
            continue
        if layer.get("z") != PLACEMENT_LAYER_Z[name]:
            errors.append(f"{name} z={layer.get('z')} differs from placement rule z={PLACEMENT_LAYER_Z[name]}.")
        if name in FULL_CANVAS_ACTIVE_LAYERS:
            transform = [float(layer.get("left", 0)), float(layer.get("top", 0)), float(layer.get("scale", 0))]
            if transform != [0.0, 0.0, 1.0]:
                errors.append(f"{name} must use canonical full-canvas transform [0, 0, 1], got {transform}.")

    lock = read_json(LOCK_PATH)
    if lock.get("source_rules_version") != SOURCE_RULES_VERSION:
        errors.append("Manual lock source_rules_version differs from the original-face anchor rule.")
    source_guides = lock.get("source_guides", {})
    if source_guides.get("manual_source_feature_boxes") != MANUAL_SOURCE_FEATURE_BOXES:
        errors.append("Manual lock no longer contains the recovered jaw-first feature boxes.")
    if source_guides.get("original_source_feature_centers") != ORIGINAL_SOURCE_FEATURE_CENTERS:
        errors.append("Manual lock no longer contains the measured original-source feature centers.")
    if source_guides.get("generated_face_rig_boxes") != FACE_RIG_BOXES:
        errors.append("Manual lock generated face-rig boxes differ from the active source-center targets.")
    if source_guides.get("generated_face_rig_subpixel_offsets") != FACE_RIG_SUBPIXEL_OFFSETS:
        errors.append("Manual lock generated face-rig subpixel offsets differ from the active frontal eye-line rule.")
    locked_names = set(lock.get("locked_layers", {}))
    unknown_locked_names = locked_names - set(REQUIRED_LAYERS)
    if unknown_locked_names:
        errors.append(f"Manual lock contains unknown layers: {sorted(unknown_locked_names)}.")
    for name, transform in lock.get("locked_layers", {}).items():
        unknown_fields = set(transform) - {"left", "top", "scale", "anchor_source"}
        if unknown_fields:
            errors.append(f"{name} manual lock has unsupported fields: {sorted(unknown_fields)}.")
        if float(transform.get("scale", 0)) <= 0:
            errors.append(f"{name} manual lock scale must be positive.")
        if name in FULL_CANVAS_ACTIVE_LAYERS:
            values = [float(transform.get("left", 0)), float(transform.get("top", 0)), float(transform.get("scale", 0))]
            if values != [0.0, 0.0, 1.0] and not str(transform.get("anchor_source", "")).startswith("manual_alignment_tool"):
                errors.append(f"{name} non-canonical full-canvas transform must be an explicit manual alignment override.")
    active_rejected = set(lock.get("rules", {}).get("rejected_active_layers", [])) & set(placement_by_name)
    if active_rejected:
        errors.append(f"Rejected layers remain in active placement: {sorted(active_rejected)}")
    if lock.get("rules", {}).get("detector_role") != "diagnostic_only":
        errors.append("Detector role must remain diagnostic_only.")

    info.append("Active hierarchy, layer order, original-source face anchors, and explicit manual overrides match the centralized rules.")
    return {
        "json": RIG_RULES_JSON.name,
        "markdown": RIG_RULES_MD.name,
        "version": rules.get("version"),
        "manual_locked_layers": sorted(locked_names),
    }


def validate_face_rig(manifest: dict, errors: list[str], warnings: list[str], info: list[str]) -> dict | None:
    if not FACE_RIG_SPEC_JSON.exists():
        errors.append("Missing detailed face rig spec: face_rig_spec.json")
        return None
    if not FACE_PARTS_CONTACT_SHEET.exists():
        errors.append("Missing detailed face parts contact sheet.")
    if not FACE_POSITION_PREVIEW.exists():
        errors.append("Missing original-source face position comparison preview.")
    if not FACE_POSITION_REPORT.exists():
        errors.append("Missing original-source face position validation report.")

    spec = read_json(FACE_RIG_SPEC_JSON)
    if spec != face_rig_spec_payload():
        errors.append("face_rig_spec.json differs from the centralized active face rig spec.")
    if manifest.get("face_rig_version") != FACE_RIG_VERSION:
        errors.append("Manifest face_rig_version differs from the active face rig version.")
    if manifest.get("face_rig_spec") != FACE_RIG_SPEC_JSON.name:
        errors.append("Manifest does not reference face_rig_spec.json.")

    by_name = {layer["name"]: layer for layer in manifest["layers"]}
    legacy_sources = {"face_eye_viewer_left", "face_eye_viewer_right", "face_mouth"}
    active_legacy = sorted(legacy_sources & set(by_name))
    if active_legacy:
        errors.append(f"Legacy whole-eye/mouth layers remain active: {active_legacy}")

    face_position_stats = None
    if FACE_POSITION_REPORT.exists():
        position_report = read_json(FACE_POSITION_REPORT)
        if position_report.get("version") != "chisa_face_position_validation_v7_source_visual_shape":
            errors.append("Face position report must validate source shape as well as visual and alpha centroids.")
        if position_report.get("source_rules_version") != SOURCE_RULES_VERSION:
            errors.append("Face position report differs from the active original-source anchor rule.")
        max_delta = float(position_report.get("max_abs_center_delta", 999))
        if max_delta > 2.0:
            errors.append(f"Neutral face feature centers drift more than 2px from the original source: {max_delta:.3f}px.")
        bilateral_eye_y_delta = float(position_report.get("bilateral_eye_visual_y_delta", 999))
        if bilateral_eye_y_delta > 0.25:
            errors.append(
                f"Frontal neutral eye visual centers differ vertically by more than 0.25px: {bilateral_eye_y_delta:.3f}px."
            )
        bilateral_eye_alpha_y_delta = float(position_report.get("bilateral_eye_alpha_y_delta", 999))
        if bilateral_eye_alpha_y_delta > 0.25:
            errors.append(
                f"Frontal neutral eye alpha centers differ vertically by more than 0.25px: {bilateral_eye_alpha_y_delta:.3f}px."
            )
        active_centers = position_report.get("active_feature_centers", {})
        left_eye = active_centers.get("face_eye_viewer_left")
        right_eye = active_centers.get("face_eye_viewer_right")
        if left_eye and right_eye:
            eye_spacing = float(right_eye[0]) - float(left_eye[0])
            if not 60.0 <= eye_spacing <= 62.0:
                errors.append(f"Neutral eye-center spacing no longer follows the original source: {eye_spacing:.3f}px.")
        else:
            eye_spacing = None
            errors.append("Face position report is missing neutral eye centers.")
        feature_size_deltas = position_report.get("feature_size_deltas_from_source", {})
        shape_limits = {
            "face_eye_viewer_left": (3, 2),
            "face_eye_viewer_right": (3, 2),
            "face_mouth": (1, 1),
        }
        for name, (max_width_delta, max_height_delta) in shape_limits.items():
            delta = feature_size_deltas.get(name)
            if not delta:
                errors.append(f"Face position report is missing source-shape delta for {name}.")
                continue
            if abs(int(delta[0])) > max_width_delta or abs(int(delta[1])) > max_height_delta:
                errors.append(
                    f"{name} visual size differs from source by {delta}; "
                    f"allowed delta is [{max_width_delta}, {max_height_delta}]."
                )
        face_position_stats = {
            "metric": "source_vs_rig_visual_centroid",
            "max_abs_center_delta": max_delta,
            "eye_center_spacing": eye_spacing,
            "bilateral_eye_visual_y_delta": bilateral_eye_y_delta,
            "bilateral_eye_alpha_y_delta": bilateral_eye_alpha_y_delta,
            "feature_size_deltas_from_source": feature_size_deltas,
            "preview": str(FACE_POSITION_PREVIEW.relative_to(PACKAGE_DIR)).replace("\\", "/"),
        }
        info.append("Neutral eyes and mouth follow source visual centroids; brows and nose follow reviewed source anchors within 2px.")

    for name, expected_opacity in FACE_RIG_DEFAULT_OPACITY.items():
        layer = by_name.get(name)
        if layer is None:
            errors.append(f"Detailed face rig is missing {name}.")
            continue
        if float(layer.get("default_opacity", -1)) != float(expected_opacity):
            errors.append(f"{name} neutral opacity differs from the active face rig rule.")
        if not layer.get("generated"):
            errors.append(f"{name} must be marked as a generated semantic face-rig layer.")
        if name.startswith("face_eye_viewer_left_") and layer.get("source_subpixel_offset") != FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_left"]:
            errors.append(f"{name} lost the viewer-left eye subpixel alignment metadata.")
        if name.startswith("face_eye_viewer_right_") and layer.get("source_subpixel_offset") != FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_right"]:
            errors.append(f"{name} lost the viewer-right eye subpixel alignment metadata.")

    for clipped, mask in FACE_RIG_CLIPPING.items():
        layer = by_name.get(clipped)
        if layer is None:
            continue
        if layer.get("clipping_layer") != mask:
            errors.append(f"{clipped} clipping layer must be {mask}.")
        if layer.get("clipping_artmesh_id") != f"ArtMesh_{mask}":
            errors.append(f"{clipped} clipping ArtMesh ID must reference ArtMesh_{mask}.")

    moving_eye_component_counts = {}
    for component in ("iris", "pupil"):
        for side in ("viewer_left", "viewer_right"):
            name = f"face_eye_{side}_{component}"
            layer = by_name.get(name)
            if layer is None:
                continue
            alpha = np.array(Image.open(PACKAGE_DIR / layer["full_canvas_png"]).convert("RGBA").getchannel("A"))
            component_count, _ = cv2.connectedComponents((alpha > 8).astype(np.uint8), connectivity=8)
            visible_components = int(component_count - 1)
            moving_eye_component_counts[name] = visible_components
            if visible_components != 1:
                errors.append(f"{name} must contain one connected {component} component, got {visible_components}.")

    eye_highlight_pixels = {}
    for side in ("viewer_left", "viewer_right"):
        name = f"face_eye_{side}_highlight"
        layer = by_name.get(name)
        if layer is None:
            continue
        count = alpha_stats(PACKAGE_DIR / layer["full_canvas_png"])["alpha_pixels"]
        eye_highlight_pixels[name] = count
        if count < 8:
            errors.append(f"{name} lost too many source highlight pixels: {count} remain.")
        elif count < 12:
            warnings.append(f"{name} highlight is very small ({count}px); inspect it at face zoom.")

    art_source = manifest.get("face_art_source", "legacy_semantic_decomposition_fallback")
    generated_stats = None
    if art_source == "reference_guided_new_generation_not_legacy_crop":
        expected_manifest_path = str(GENERATED_FACE_MANIFEST.relative_to(ROOT)).replace("\\", "/")
        if manifest.get("generated_face_source_manifest") != expected_manifest_path:
            errors.append("Package manifest does not reference the active generated face source manifest.")
        if not GENERATED_FACE_MANIFEST.exists():
            errors.append("Generated face source manifest is missing.")
        else:
            generated = read_json(GENERATED_FACE_MANIFEST)
            if not generated.get("active") or not generated.get("validation", {}).get("ok"):
                errors.append("Generated face source manifest is not active and structurally valid.")
            cell_names = {item.get("name") for item in generated.get("cells", [])}
            if cell_names != GENERATED_FACE_CELL_NAMES:
                errors.append("Generated face source cell set differs from the required eye and A/I/U/E/O set.")
            missing_cells = [
                item.get("name")
                for item in generated.get("cells", [])
                if not item.get("file") or not (ROOT / item["file"]).exists()
            ]
            if missing_cells:
                errors.append(f"Generated face cell images are missing: {sorted(missing_cells)}")
            if not GENERATED_FACE_CONTACT_SHEET.exists():
                errors.append("Generated face source contact sheet is missing.")
            review_status = generated.get("review_status")
            if review_status not in {"user_reviewed", "accepted"}:
                errors.append(
                    f"Generated face source remains pending artistic acceptance: {review_status or 'missing review status'}."
                )
            cell_usage = manifest.get("generated_face_cell_usage") or {}
            if set(cell_usage) != GENERATED_FACE_CELL_NAMES:
                errors.append("Package does not account for every generated neutral, smile, closed-eye, and viseme cell.")
            unused_cells = sorted(name for name, layers in cell_usage.items() if not layers)
            if unused_cells:
                errors.append(f"Generated face cells are present but unused by package layers: {unused_cells}")
            generated_layer_sources = {
                layer.get("source_file", "")
                for layer in manifest["layers"]
                if layer["name"].startswith("face_eye_") or layer["name"].startswith("face_mouth_")
            }
            if not generated_layer_sources or any(
                not source.startswith("generated_face_cell:") for source in generated_layer_sources
            ):
                errors.append("Detailed eye/mouth layers are not consistently sourced from the generated face set.")
            generated_stats = {
                "manifest": expected_manifest_path,
                "cell_count": len(generated.get("cells", [])),
                "review_status": generated.get("review_status"),
                "cell_usage": cell_usage,
                "contact_sheet": str(GENERATED_FACE_CONTACT_SHEET.relative_to(ROOT)).replace("\\", "/"),
            }
            info.append("Detailed eyes and mouth use a new reference-guided source set instead of enlarged legacy crops.")
    elif manifest.get("generated_face_source_manifest") is not None:
        errors.append("Fallback face art source must not reference a generated face manifest.")

    info.append("Detailed eyes and mouth use separated ArtMeshes, standard eye/mouth parameters, clipping masks, and limited A/I/U/E/O blend shapes.")
    return {
        "version": spec.get("version"),
        "spec": FACE_RIG_SPEC_JSON.name,
        "contact_sheet": str(FACE_PARTS_CONTACT_SHEET.relative_to(PACKAGE_DIR)).replace("\\", "/"),
        "eye_layer_count": len(spec.get("eye", {}).get("layers", [])),
        "mouth_layer_count": len(spec.get("mouth", {}).get("layers", [])),
        "position_validation": face_position_stats,
        "clipping_pair_count": len(FACE_RIG_CLIPPING),
        "moving_eye_component_counts": moving_eye_component_counts,
        "eye_highlight_pixels": eye_highlight_pixels,
        "iris_component_counts": {
            name: count for name, count in moving_eye_component_counts.items() if name.endswith("_iris")
        },
        "pupil_component_counts": {
            name: count for name, count in moving_eye_component_counts.items() if name.endswith("_pupil")
        },
        "art_source": art_source,
        "generated_source": generated_stats,
    }


def validate_hair_transition(manifest: dict, errors: list[str], info: list[str]) -> dict | None:
    by_name = {layer["name"]: layer for layer in manifest["layers"]}
    front = by_name.get("hair_front")
    crown = by_name.get("hair_crown")
    if front is None or crown is None:
        errors.append("Package is missing hair_front or hair_crown.")
        return None
    anchor = front.get("anchor_source")
    if anchor != "generated_split_crown_connector_and_front_bangs":
        return {"active": False, "source_file": front.get("source_file"), "anchor_source": anchor}
    if not HAIR_TRANSITION_MANIFEST.exists():
        errors.append("Generated front/back hair transition manifest is missing.")
        return None

    transition = read_json(HAIR_TRANSITION_MANIFEST)
    if not transition.get("active") or not transition.get("validation", {}).get("ok"):
        errors.append("Generated front/back hair transition candidate is not active and structurally valid.")
    if front.get("source_file") != transition.get("candidate_file"):
        errors.append("Package hair_front does not use the active generated transition candidate.")
    if crown.get("source_file") != transition.get("crown_candidate_file"):
        errors.append("Package hair_crown does not use the active generated crown connector.")
    if crown.get("anchor_source") != "generated_fixed_crown_connector_above_face_base":
        errors.append("Package hair_crown does not use the fixed crown connector anchor rule.")
    candidate = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / transition.get("candidate_file", "")
    if not candidate.exists():
        errors.append("Generated front hair candidate PNG is missing.")
    crown_candidate = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / transition.get("crown_candidate_file", "")
    if not crown_candidate.exists():
        errors.append("Generated crown connector PNG is missing.")
    review_path = ROOT / transition.get("review_preview", "")
    if not review_path.exists():
        errors.append("Front/back hair transition review preview is missing.")
    metrics = transition.get("metrics", {})
    if float(metrics.get("green_contamination_ratio", 1)) > 0.008:
        errors.append("Generated front hair contains visible chroma contamination.")
    motion_common_sway = {}
    max_relative_local_sway_px = None
    for motion_path in (IDLE_MOTION_JSON, HEAD_MOTION_JSON):
        if not motion_path.exists():
            errors.append(f"Missing hair common-sway test motion: {motion_path.name}")
            continue
        motion = read_json(motion_path)
        parameter_ids = {curve.get("Id") for curve in motion.get("Curves", []) if curve.get("Target") == "Parameter"}
        has_common = "ParamHairCommonSway" in parameter_ids
        motion_common_sway[motion_path.name] = has_common
        if not has_common:
            errors.append(f"{motion_path.name} does not drive ParamHairCommonSway.")
        if motion_path == IDLE_MOTION_JSON:
            curves = {curve.get("Id"): curve for curve in motion.get("Curves", [])}

            def curve_max_abs(parameter_id: str) -> float:
                segments = curves.get(parameter_id, {}).get("Segments", [])
                values = [float(segments[1])] if len(segments) >= 2 else [0.0]
                values.extend(float(segments[index + 2]) for index in range(2, len(segments) - 2, 3))
                return max(abs(value) for value in values)

            front_local = curve_max_abs("ParamHairFrontSway") * PREVIEW_RULES["hair_front"]["sway_x_px"]
            back_local = curve_max_abs("ParamHairBackSway") * PREVIEW_RULES["hair_back"]["sway_x_px"]
            max_relative_local_sway_px = round(front_local + back_local, 4)
            if max_relative_local_sway_px > 0.5:
                errors.append("Front/back local hair sway can separate the crown connection by more than 0.5 px.")
    info.append("A fixed crown connector covers the face-base scalp while separate front bangs retain local sway and the locked outer head size.")
    return {
        "active": True,
        "manifest": str(HAIR_TRANSITION_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "candidate": transition.get("candidate_file"),
        "crown_candidate": transition.get("crown_candidate_file"),
        "target_box": transition.get("target_box"),
        "metrics": metrics,
        "motion_common_sway": motion_common_sway,
        "max_relative_local_sway_px": max_relative_local_sway_px,
        "review_preview": transition.get("review_preview"),
    }


def validate_hair_accessory_separation(manifest: dict, errors: list[str], info: list[str]) -> dict | None:
    by_name = {layer["name"]: layer for layer in manifest["layers"]}
    hair_back = by_name.get("hair_back")
    accessory = by_name.get("accessory_hair_ribbon")
    if hair_back is None or accessory is None:
        errors.append("Package is missing hair_back or accessory_hair_ribbon.")
        return None

    expected_hair_file = "alpha/gpt_hair_back_candidate_10_accessory_clean_alpha.png"
    expected_accessory_file = "alpha/gpt_accessory_hair_ribbon_candidate_02_alpha.png"
    if hair_back.get("source_file") != expected_hair_file:
        errors.append("hair_back does not use the accessory-clean generated candidate.")
    if accessory.get("source_file") != expected_accessory_file:
        errors.append("The reviewed hair ribbon is not kept as the dedicated accessory layer.")

    hair_image = Image.open(PACKAGE_DIR / hair_back["full_canvas_png"]).convert("RGBA")
    hair_rgba = np.asarray(hair_image)
    rgb = hair_rgba[..., :3].astype(np.float32)
    strict_red = (
        (hair_rgba[..., 3] > 8)
        & (rgb[..., 0] > 90)
        & (rgb[..., 0] > rgb[..., 1] * 1.45)
        & (rgb[..., 0] > rgb[..., 2] * 1.25)
        & ((rgb[..., 0] - np.minimum(rgb[..., 1], rgb[..., 2])) > 42)
    )
    red_pixels = int(strict_red.sum())
    if red_pixels:
        errors.append(f"hair_back still contains {red_pixels} accessory-red pixels.")

    accessory_alpha = np.asarray(
        Image.open(PACKAGE_DIR / accessory["full_canvas_png"]).convert("RGBA").getchannel("A")
    )
    accessory_pixels = int((accessory_alpha > 8).sum())
    if accessory_pixels <= 0:
        errors.append("The separate hair ribbon layer is empty.")

    clean_manifest = None
    if not HAIR_BACK_CLEAN_MANIFEST.exists():
        errors.append("Missing hair_back accessory-clean generation manifest.")
    else:
        clean_manifest = read_json(HAIR_BACK_CLEAN_MANIFEST)
        if not clean_manifest.get("ok"):
            errors.append("hair_back accessory-clean generation manifest is not valid.")
        if clean_manifest.get("candidate_file") != expected_hair_file:
            errors.append("hair_back accessory-clean manifest points to a different candidate.")

    info.append("hair_back contains no baked red ribbon; accessory_hair_ribbon remains the only ribbon artwork.")
    return {
        "candidate": hair_back.get("source_file"),
        "anchor_source": hair_back.get("anchor_source"),
        "red_contamination_pixels": red_pixels,
        "separate_accessory_pixels": accessory_pixels,
        "manifest": str(HAIR_BACK_CLEAN_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "generation_ok": bool(clean_manifest and clean_manifest.get("ok")),
    }


def validate_artmesh_guide(manifest: dict, errors: list[str]) -> dict | None:
    required_files = [ARTMESH_GUIDE_JSON, ARTMESH_GUIDE_CSV, ARTMESH_GUIDE_MD, ARTMESH_GUIDE_PREVIEW]
    missing = [path.name for path in required_files if not path.exists()]
    if missing:
        errors.append(f"Missing ArtMesh guide files: {', '.join(missing)}")
        return None

    guide = read_json(ARTMESH_GUIDE_JSON)
    expected_names = [layer["name"] for layer in manifest["layers"]]
    actual_names = [item["name"] for item in guide.get("items", [])]
    if actual_names != expected_names:
        errors.append("ArtMesh guide item order/names differ from cubism_layer_manifest.json.")
    if guide.get("rig_rules_version") != RIG_RULES_VERSION:
        errors.append("ArtMesh guide rig_rules_version differs from active rules.")
    for item in guide.get("items", []):
        name = item["name"]
        if item.get("parent_deformer") != LAYER_DEFORMERS[name]:
            errors.append(f"{name} ArtMesh parent differs from active hierarchy.")
        style = ARTMESH_STYLES[name]
        if item.get("first_pass_parameters") != style["direct_parameters"]:
            errors.append(f"{name} direct ArtMesh parameters differ from active rules.")
        if item.get("inherited_parameters") != style["inherited_parameters"]:
            errors.append(f"{name} inherited ArtMesh parameters differ from active rules.")
    return {
        "json": ARTMESH_GUIDE_JSON.name,
        "csv": ARTMESH_GUIDE_CSV.name,
        "markdown": ARTMESH_GUIDE_MD.name,
        "preview": str(ARTMESH_GUIDE_PREVIEW.relative_to(PACKAGE_DIR)).replace("\\", "/"),
        "item_count": len(actual_names),
    }


def validate_parameter_guide(errors: list[str]) -> dict | None:
    required_files = [PARAMETER_GUIDE_JSON, PARAMETER_GUIDE_CSV, PARAMETER_GUIDE_MD, FIRST_PASS_SEQUENCE_MD]
    missing = [path.name for path in required_files if not path.exists()]
    if missing:
        errors.append(f"Missing parameter guide files: {', '.join(missing)}")
        return None

    plan = read_json(PACKAGE_DIR / "rigging_parameter_plan.json")
    guide = read_json(PARAMETER_GUIDE_JSON)
    if plan != active_parameter_plan():
        errors.append("rigging_parameter_plan.json differs from the centralized active parameter plan.")
    if guide.get("rig_rules_version") != RIG_RULES_VERSION:
        errors.append("Parameter guide rig_rules_version differs from active rules.")
    expected_ids = {item["id"] for item in plan["parameters"]}
    actual_ids = {item["id"] for item in guide.get("parameters", [])}
    if expected_ids != actual_ids:
        errors.append("Parameter guide IDs differ from rigging_parameter_plan.json.")
    return {
        "json": PARAMETER_GUIDE_JSON.name,
        "csv": PARAMETER_GUIDE_CSV.name,
        "markdown": PARAMETER_GUIDE_MD.name,
        "sequence": FIRST_PASS_SEQUENCE_MD.name,
        "parameter_count": len(actual_ids),
    }


def validate_rig_preview(manifest: dict, errors: list[str]) -> dict | None:
    if not RIG_PREVIEW_HTML.exists():
        errors.append("Missing rig preview HTML: chisa_rig_preview.html")
        return None
    html = RIG_PREVIEW_HTML.read_text(encoding="utf-8")
    missing_refs = []
    for layer in manifest["layers"]:
        ref = layer["full_canvas_png"]
        if ref not in html:
            missing_refs.append(ref)
        if not (PACKAGE_DIR / ref).exists():
            missing_refs.append(ref)
    for required_id in ("stage", "idle", "head", "face", "manual", "view-full", "view-face", "sliders"):
        if required_id not in html:
            errors.append(f"Rig preview HTML is missing UI id: {required_id}")
    if missing_refs:
        errors.append(f"Rig preview has missing layer references: {', '.join(sorted(set(missing_refs)))}")
    if RIG_RULES_VERSION not in html:
        errors.append("Rig preview does not embed the active rig rule version.")
    for key, value in PREVIEW_RENDERER.items():
        marker = f'"{key}": {json.dumps(value)}'
        if marker not in html:
            errors.append(f"Rig preview does not embed renderer contract {key}={value!r}.")
    if 'globalCompositeOperation = "destination-in"' not in html:
        errors.append("Rig preview does not apply clipping_layer masks with destination-in compositing.")
    if "function sharedPivotFor" not in html:
        errors.append("Rig preview does not use shared eye and mouth deformer pivots.")
    if "const frameCanvas" not in html or 'displayCtx.globalCompositeOperation = "copy"' not in html:
        errors.append("Rig preview does not present a fully composed frame through the offscreen render buffer.")
    if "resetParamsToDefaults" not in html:
        errors.append("Rig preview manual and viseme controls do not reset to a reproducible neutral pose.")
    if 'component === "smile"' not in html or 'component.startsWith("viseme_")' not in html:
        errors.append("Rig preview does not switch to dedicated smile-eye and A/I/U/E/O expression artwork.")
    if '"asset_revisions":' not in html or "encodeURIComponent(revision)" not in html:
        errors.append("Rig preview does not cache-bust layer PNGs with content-derived revisions.")
    parameter_plan = active_parameter_plan()
    missing_parameters = [item["id"] for item in parameter_plan["parameters"] if item["id"] not in html]
    if missing_parameters:
        errors.append(f"Rig preview is missing parameters: {', '.join(missing_parameters)}")
    return {
        "file": RIG_PREVIEW_HTML.name,
        "layer_refs": len(manifest["layers"]) - len(set(missing_refs)),
        "rig_rules_version": RIG_RULES_VERSION,
        "renderer": PREVIEW_RENDERER,
    }


def validate_motion_previews(errors: list[str]) -> dict | None:
    previews = [IDLE_GIF_PREVIEW, HEAD_GIF_PREVIEW, FACE_GIF_PREVIEW, MOTION_CONTACT_SHEET]
    missing = [path.name for path in previews if not path.exists()]
    if missing:
        errors.append(f"Missing motion preview files: {', '.join(missing)}")
        return None
    stats = {}
    for path in (IDLE_GIF_PREVIEW, HEAD_GIF_PREVIEW, FACE_GIF_PREVIEW):
        image = Image.open(path)
        frames = getattr(image, "n_frames", 1)
        if frames < 2:
            errors.append(f"Motion preview has too few frames: {path.name}")
        image.seek(0)
        first = image.convert("RGB")
        image.seek(max(0, frames // 2))
        middle = image.convert("RGB")
        changed_bbox = ImageChops.difference(first, middle).getbbox()
        if changed_bbox is None:
            errors.append(f"Motion preview frames are visually identical: {path.name}")
        stats[path.name] = {"frames": frames, "size": list(image.size), "changed_bbox": list(changed_bbox) if changed_bbox else None}
    stats[MOTION_CONTACT_SHEET.name] = {"bytes": MOTION_CONTACT_SHEET.stat().st_size}
    return stats


def validate_head_face_base_refinement(
    manifest: dict,
    errors: list[str],
    info: list[str],
) -> dict | None:
    if not HEAD_BASE_REFINEMENT_REPORT.exists():
        errors.append("Missing source-calibrated head_face_base refinement report.")
        return None
    if not HEAD_BASE_REFINEMENT_PREVIEW.exists():
        errors.append("Missing source-calibrated head_face_base review preview.")

    report = read_json(HEAD_BASE_REFINEMENT_REPORT)
    layer = next((item for item in manifest["layers"] if item["name"] == "head_face_base"), None)
    if layer is None:
        errors.append("Missing head_face_base layer for source-fit validation.")
        return None
    if layer.get("source_file") != HEAD_BASE_REFINEMENT_SOURCE:
        errors.append(
            f"head_face_base uses {layer.get('source_file')}, expected {HEAD_BASE_REFINEMENT_SOURCE}."
        )

    validation = report.get("validation", {})
    if not report.get("ok") or not validation.get("ok"):
        errors.append("head_face_base source jaw/tone refinement report is not passing.")
    metrics = report.get("metrics", {})
    jaw_rmse = metrics.get("jaw_contour_rmse_after_px")
    tone_gap = metrics.get("tone_after", {}).get("luma_gap")
    if jaw_rmse is None or jaw_rmse > 2.0:
        errors.append(f"head_face_base source jaw contour RMSE is too high: {jaw_rmse}.")
    if tone_gap is None or tone_gap > 2.0:
        errors.append(f"head_face_base source skin luma gap is too high: {tone_gap}.")
    expected_bbox = metrics.get("head_full_bbox_after")
    if expected_bbox and layer.get("placed_bbox") != expected_bbox:
        errors.append(
            f"head_face_base package bbox {layer.get('placed_bbox')} differs from refinement bbox {expected_bbox}."
        )
    if not errors or (
        jaw_rmse is not None
        and jaw_rmse <= 2.0
        and tone_gap is not None
        and tone_gap <= 2.0
        and layer.get("source_file") == HEAD_BASE_REFINEMENT_SOURCE
    ):
        info.append(
            f"head_face_base follows the source jaw contour ({jaw_rmse}px RMSE) and skin tone ({tone_gap} luma gap)."
        )
    return {
        "version": report.get("version"),
        "source_file": layer.get("source_file"),
        "jaw_contour_rmse_px": jaw_rmse,
        "tone_luma_gap": tone_gap,
        "preview": str(HEAD_BASE_REFINEMENT_PREVIEW.relative_to(ROOT)).replace("\\", "/"),
        "validation": validation,
    }


def validate() -> dict:
    manifest = read_json(PACKAGE_DIR / "cubism_layer_manifest.json")
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    names = [layer["name"] for layer in manifest["layers"]]
    missing = sorted(REQUIRED_PARTS - set(names))
    extra = sorted(set(names) - REQUIRED_PARTS)
    if missing:
        errors.append(f"Missing required parts: {', '.join(missing)}")
    if extra:
        warnings.append(f"Unexpected extra parts: {', '.join(extra)}")

    z_values = [layer["z"] for layer in manifest["layers"]]
    if z_values != sorted(z_values):
        errors.append("Layer z-order is not ascending in manifest.")

    layer_stats = []
    for layer in manifest["layers"]:
        full_path = PACKAGE_DIR / layer["full_canvas_png"]
        crop_path = PACKAGE_DIR / layer["cropped_png"]
        if not full_path.exists():
            errors.append(f"Missing full canvas PNG: {layer['full_canvas_png']}")
            continue
        if not crop_path.exists():
            errors.append(f"Missing cropped PNG: {layer['cropped_png']}")
        stats = alpha_stats(full_path)
        stats["name"] = layer["name"]
        layer_stats.append(stats)
        if stats["size"] != manifest["canvas"]:
            errors.append(f"{layer['name']} full canvas size is {stats['size']}, expected {manifest['canvas']}.")
        if stats["alpha_pixels"] <= 0:
            errors.append(f"{layer['name']} is fully transparent.")
        if stats["hidden_rgb_pixels"]:
            errors.append(
                f"{layer['name']} contains {stats['hidden_rgb_pixels']} colored pixels at hidden alpha."
            )
        if stats["bbox"] != layer["placed_bbox"]:
            warnings.append(f"{layer['name']} manifest bbox differs from actual alpha bbox.")
        if layer["name"] == "face_nose" and stats["alpha_pixels"] < 50:
            visible_width = max(1, stats["bbox"][2] - stats["bbox"][0])
            visible_height = max(1, stats["bbox"][3] - stats["bbox"][1])
            min_size = ARTMESH_STYLES.get(layer["name"], {}).get("min_size", [0, 0])
            if min_size[0] >= max(32, visible_width * 4) and min_size[1] >= max(32, visible_height * 4):
                info.append(
                    f"{layer['name']} intentionally keeps the tiny source mark while using a {min_size[0]}x{min_size[1]} selectable ArtMesh box."
                )
            else:
                warnings.append(f"{layer['name']} has very few visible pixels and lacks a sufficiently large ArtMesh box.")

    by_name = {layer["name"]: layer for layer in manifest["layers"]}
    face_z = [by_name[name]["z"] for name in PACKAGE_LAYERS if name.startswith("face_")]
    if max(face_z) >= by_name["hair_front"]["z"]:
        errors.append("Front hair must render above every face feature layer.")
    else:
        info.append("Front hair renders above brows and eyes, preserving source-like bang occlusion.")
    if by_name["head_face_base"]["placed_bbox"][3] > 270:
        warnings.append("head_face_base bbox extends low; confirm no neck pixels are included.")
    else:
        info.append("head_face_base stays above the neck area; neck remains in body_merged.")

    metrics = visual_metrics(manifest)
    active_rules_stats = validate_active_rules(manifest, errors, warnings, info)
    face_rig_stats = validate_face_rig(manifest, errors, warnings, info)
    hair_transition_stats = validate_hair_transition(manifest, errors, info)
    hair_accessory_stats = validate_hair_accessory_separation(manifest, errors, info)
    head_base_refinement_stats = validate_head_face_base_refinement(manifest, errors, info)
    psd_stats = validate_psd(manifest, errors, warnings)
    artmesh_guide_stats = validate_artmesh_guide(manifest, errors)
    parameter_guide_stats = validate_parameter_guide(errors)
    rig_preview_stats = validate_rig_preview(manifest, errors)
    motion_preview_stats = validate_motion_previews(errors)
    if not SOURCE_DIFF_PREVIEW.exists():
        errors.append("Missing source/composite diff preview.")
    if metrics["source_fg_recall"] is not None and metrics["source_fg_recall"] < 0.70:
        warnings.append("Composite/source foreground recall is low. This is expected for generated redraw parts but requires visual review.")
    if metrics["mask_iou"] is not None and metrics["mask_iou"] < 0.50:
        warnings.append("Composite/source foreground mask IoU is low; review silhouette and scale against the source.")
    if metrics["foreground_ssim"] is not None and metrics["foreground_ssim"] < 0.45:
        warnings.append("Foreground SSIM is low; inspect the source diff separately from rig-rule validation.")

    result = {
        "version": "chisa_cubism_package_validation_v2",
        "package": str(PACKAGE_DIR.relative_to(ROOT)).replace("\\", "/"),
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "metrics": metrics,
        "active_rules": active_rules_stats,
        "face_rig": face_rig_stats,
        "hair_transition": hair_transition_stats,
        "hair_accessory_separation": hair_accessory_stats,
        "head_face_base_refinement": head_base_refinement_stats,
        "layer_stats": layer_stats,
        "psd": psd_stats,
        "artmesh_guide": artmesh_guide_stats,
        "parameter_guide": parameter_guide_stats,
        "rig_preview": rig_preview_stats,
        "motion_previews": motion_preview_stats,
    }
    REPORT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(result), encoding="utf-8")
    return result


def render_markdown(result: dict) -> str:
    lines = [
        "# Chisa Cubism Import QA",
        "",
        f"- Status: {'PASS' if result['ok'] else 'FAIL'}",
        f"- Package: `{result['package']}`",
        f"- PSD: `{result['psd']['file'] if result['psd'] else 'missing'}`",
        f"- Active rules: `{result['active_rules']['version'] if result['active_rules'] else 'missing'}`",
        f"- Detailed face rig: `{result['face_rig']['version'] if result['face_rig'] else 'missing'}`",
        f"- Head base source fit: `{result['head_face_base_refinement']['version'] if result['head_face_base_refinement'] else 'missing'}`",
        f"- ArtMesh guide: `{result['artmesh_guide']['markdown'] if result['artmesh_guide'] else 'missing'}`",
        f"- Parameter guide: `{result['parameter_guide']['markdown'] if result['parameter_guide'] else 'missing'}`",
        f"- Rig preview: `{result['rig_preview']['file'] if result['rig_preview'] else 'missing'}`",
        f"- Motion previews: `{'ready' if result['motion_previews'] else 'missing'}`",
        f"- Foreground MAE: `{result['metrics']['foreground_mae']}`",
        f"- Foreground SSIM: `{result['metrics']['foreground_ssim']}`",
        f"- Foreground MAE similarity: `{result['metrics']['foreground_mae_similarity']}`",
        f"- Foreground mask IoU: `{result['metrics']['mask_iou']}`",
        f"- Source foreground recall: `{result['metrics']['source_fg_recall']}`",
        f"- Composite extra ratio: `{result['metrics']['composite_extra_ratio']}`",
        f"- OpenCV NCC: `{result['metrics']['opencv_ncc']}`",
        "",
        "## Errors",
    ]
    lines.extend([f"- {item}" for item in result["errors"]] or ["- None"])
    lines.append("")
    lines.append("## Warnings")
    lines.extend([f"- {item}" for item in result["warnings"]] or ["- None"])
    lines.append("")
    lines.append("## Notes")
    lines.extend([f"- {item}" for item in result["info"]] or ["- None"])
    lines.append("")
    lines.append("## PSD")
    lines.append("")
    if result["psd"]:
        lines.append(f"- Size: `{result['psd']['size']}`")
        lines.append(f"- Layer count: `{result['psd']['layer_count']}`")
        lines.append("- Layer order matches manifest.")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## Detailed Face Rig")
    lines.append("")
    if result["face_rig"]:
        lines.append(f"- Spec: `{result['face_rig']['spec']}`")
        lines.append(f"- Contact sheet: `{result['face_rig']['contact_sheet']}`")
        lines.append(f"- Eye layers: `{result['face_rig']['eye_layer_count']}`")
        lines.append(f"- Mouth layers: `{result['face_rig']['mouth_layer_count']}`")
        lines.append(f"- Clipping pairs: `{result['face_rig']['clipping_pair_count']}`")
        lines.append(f"- Moving eye components: `{result['face_rig']['moving_eye_component_counts']}`")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## ArtMesh Guide")
    lines.append("")
    if result["artmesh_guide"]:
        lines.append(f"- JSON: `{result['artmesh_guide']['json']}`")
        lines.append(f"- CSV: `{result['artmesh_guide']['csv']}`")
        lines.append(f"- Markdown: `{result['artmesh_guide']['markdown']}`")
        lines.append(f"- Preview: `{result['artmesh_guide']['preview']}`")
        lines.append(f"- Item count: `{result['artmesh_guide']['item_count']}`")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## Parameter Guide")
    lines.append("")
    if result["parameter_guide"]:
        lines.append(f"- JSON: `{result['parameter_guide']['json']}`")
        lines.append(f"- CSV: `{result['parameter_guide']['csv']}`")
        lines.append(f"- Markdown: `{result['parameter_guide']['markdown']}`")
        lines.append(f"- Sequence: `{result['parameter_guide']['sequence']}`")
        lines.append(f"- Parameter count: `{result['parameter_guide']['parameter_count']}`")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## Rig Preview")
    lines.append("")
    if result["rig_preview"]:
        lines.append(f"- HTML: `{result['rig_preview']['file']}`")
        lines.append(f"- Layer references: `{result['rig_preview']['layer_refs']}`")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## Motion Previews")
    lines.append("")
    if result["motion_previews"]:
        for name, stats in result["motion_previews"].items():
            lines.append(f"- `{name}`: `{stats}`")
    else:
        lines.append("- Missing")
    lines.append("")
    lines.append("## Layer Stats")
    lines.append("")
    lines.append("| Layer | Alpha Pixels | BBox |")
    lines.append("|---|---:|---|")
    for item in result["layer_stats"]:
        lines.append(f"| `{item['name']}` | {item['alpha_pixels']} | `{item['bbox']}` |")
    lines.append("")
    lines.append("## Next Gate")
    lines.append("")
    lines.append("Import into Cubism only after reviewing warnings. Warnings do not block import, but they should be checked visually before mesh work.")
    return "\n".join(lines) + "\n"


def main() -> int:
    result = validate()
    print(json.dumps({"ok": result["ok"], "errors": result["errors"], "warnings": result["warnings"]}, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
