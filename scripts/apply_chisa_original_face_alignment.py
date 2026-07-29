from __future__ import annotations

import json
from copy import deepcopy
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from chisa_model_rules import (
    FACE_RIG_BOXES,
    FACE_RIG_SUBPIXEL_OFFSETS,
    FACE_TARGET_BOXES,
    MANUAL_SOURCE_FEATURE_BOXES,
    ORIGINAL_SOURCE_FEATURE_CENTERS,
    RIG_RULES_VERSION,
    SOURCE_FACE_GUIDE,
    SOURCE_HEAD_GUIDE,
    SOURCE_RULES_VERSION,
    validate_rules,
)
from refresh_chisa_source_guided_parts import (
    LOCK_PATH,
    PLACEMENT_PATH,
    PREVIEW_DIR,
    SOURCE,
    compose_for_preview,
    fit_existing_brow_candidate,
    fit_existing_eye_candidate,
    isolate_source_detail_by_contrast,
    isolate_source_mouth_by_contrast,
    read_json,
    set_layer_transform,
    update_layer,
    write_json,
)


FACE_LAYER_NAMES = tuple(FACE_TARGET_BOXES)
PREVIEW_PATH = PREVIEW_DIR / "chisa_original_face_anchor_comparison.png"
REPORT_PATH = PREVIEW_DIR / "chisa_original_face_anchor_report.json"


def load_font(size: int) -> ImageFont.ImageFont:
    for path in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/arial.ttf")):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def on_white(image: Image.Image) -> Image.Image:
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    background.alpha_composite(image.convert("RGBA"))
    return background


def face_panel(image: Image.Image, crop: tuple[int, int, int, int], size: tuple[int, int]) -> Image.Image:
    return on_white(image).crop(crop).resize(size, Image.Resampling.LANCZOS)


def draw_guide(image: Image.Image) -> Image.Image:
    guided = on_white(image)
    draw = ImageDraw.Draw(guided)
    colors = {
        "face_brow_viewer_left": (235, 145, 35, 255),
        "face_brow_viewer_right": (235, 145, 35, 255),
        "face_eye_viewer_left": (35, 105, 245, 255),
        "face_eye_viewer_right": (35, 105, 245, 255),
        "face_nose": (245, 188, 35, 255),
        "face_mouth": (245, 55, 105, 255),
    }
    for name, box in FACE_TARGET_BOXES.items():
        draw.rectangle(box, outline=colors[name], width=1)
        cx = round((box[0] + box[2]) / 2)
        cy = round((box[1] + box[3]) / 2)
        draw.line((cx - 2, cy, cx + 2, cy), fill=colors[name], width=1)
        draw.line((cx, cy - 2, cx, cy + 2), fill=colors[name], width=1)
    return guided


def draw_comparison(source: Image.Image, before: Image.Image, after: Image.Image) -> None:
    crop = (430, 120, 595, 240)
    panel_size = (495, 360)
    label_height = 30
    panels = [
        ("original source", face_panel(source, crop, panel_size)),
        ("current before", face_panel(before, crop, panel_size)),
        ("original-anchor result", face_panel(after, crop, panel_size)),
        ("result anchor guide", face_panel(draw_guide(after), crop, panel_size)),
    ]
    canvas = Image.new("RGB", (panel_size[0] * 2, (panel_size[1] + label_height) * 2), (248, 248, 248))
    draw = ImageDraw.Draw(canvas)
    font = load_font(18)
    for index, (label, panel) in enumerate(panels):
        x = (index % 2) * panel_size[0]
        y = (index // 2) * (panel_size[1] + label_height)
        draw.text((x + 10, y + 5), label, fill=(25, 25, 25), font=font)
        canvas.paste(panel.convert("RGB"), (x, y + label_height))
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(PREVIEW_PATH, quality=96)


def build_face_files() -> dict[str, dict]:
    files: dict[str, dict] = {}
    for name, box in FACE_TARGET_BOXES.items():
        if name.startswith("face_brow_"):
            file_name, bbox, fit = fit_existing_brow_candidate(name, box)
        elif name.startswith("face_eye_"):
            file_name, bbox, fit = fit_existing_eye_candidate(name, box)
        elif name == "face_nose":
            file_name, bbox = isolate_source_detail_by_contrast(name, box)
            fit = {"target_box": list(box), "fitted_bbox": bbox, "fit_mode": "manual_source_detail_direct"}
        elif name == "face_mouth":
            file_name, bbox = isolate_source_mouth_by_contrast(name, box)
            fit = {"target_box": list(box), "fitted_bbox": bbox, "fit_mode": "manual_source_mouth_direct"}
        else:
            raise ValueError(f"Unsupported face layer: {name}")
        files[name] = {"file": file_name, "source_bbox": bbox, "fit": fit}
    return files


def center(box: list[float] | tuple[int, int, int, int]) -> list[float]:
    return [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3)]


def main() -> None:
    errors = validate_rules()
    if errors:
        raise ValueError(f"Invalid active model rules: {errors}")

    placement = read_json(PLACEMENT_PATH)
    lock = read_json(LOCK_PATH)
    before = compose_for_preview(placement, lock)
    untouched_layers = {
        layer["name"]: deepcopy(layer)
        for layer in placement["layers"]
        if layer["name"] not in FACE_LAYER_NAMES
    }

    face_files = build_face_files()
    for name, info in face_files.items():
        update_layer(placement, name, info["file"], info["source_bbox"], "user_manual_original_face_anchor")
        set_layer_transform(placement, name, 0, 0, 1)

    for layer in placement["layers"]:
        if layer["name"] in untouched_layers and layer != untouched_layers[layer["name"]]:
            raise ValueError(f"Non-face layer changed during face-only alignment: {layer['name']}")

    previous_placement_version = placement.get("version")
    placement["version"] = "chisa_gpt_parts_layout_v17_source_shape_frontal_eye_line"
    placement["rig_rules_version"] = RIG_RULES_VERSION
    placement["source_rules_version"] = SOURCE_RULES_VERSION
    placement["rule"] = (
        "The user's reviewed manual original-face transforms define feature centers and spacing. "
        "Generated eye and mouth art preserves aspect ratio and jointly calibrates scale and visual-centroid translation. "
        "All non-face layers remain unchanged."
    )

    previous_lock_version = lock.get("version")
    next_lock_version = "chisa_placement_lock_v11_source_shape_frontal_eye_line"
    lock["version"] = next_lock_version
    if previous_lock_version != next_lock_version:
        lock["previous_version"] = previous_lock_version
    lock["updated_at"] = date.today().isoformat()
    lock["placement_mode"] = "manual_jaw_lock_with_user_original_face_anchors"
    lock["rig_rules_version"] = RIG_RULES_VERSION
    lock["source_rules_version"] = SOURCE_RULES_VERSION
    lock["source_guides"] = {
        "source_head": SOURCE_HEAD_GUIDE,
        "source_face": SOURCE_FACE_GUIDE,
        "manual_source_feature_boxes": deepcopy(MANUAL_SOURCE_FEATURE_BOXES),
        "original_source_feature_centers": deepcopy(ORIGINAL_SOURCE_FEATURE_CENTERS),
        "feature_target_boxes": {name: list(box) for name, box in FACE_TARGET_BOXES.items()},
        "generated_face_rig_boxes": deepcopy(FACE_RIG_BOXES),
        "generated_face_rig_subpixel_offsets": deepcopy(FACE_RIG_SUBPIXEL_OFFSETS),
    }
    lock["rules"] = {
        **lock.get("rules", {}),
        "placement_authority": "user_reviewed_manual_original_face_alignment",
        "detector_role": "diagnostic_only",
        "face_part_policy": "joint_scale_translation_fit_with_frontal_visual_and_alpha_centroid_eye_line",
        "non_face_update_policy": "preserve_exactly",
        "reason": (
            "Feature size changes must be followed by source-versus-rig visual-centroid measurement. "
            "The frontal neutral pose additionally requires one shared left/right eye line with subpixel compensation."
        ),
    }

    after = compose_for_preview(placement, lock)
    source = Image.open(SOURCE).convert("RGBA")
    draw_comparison(source, before, after)
    write_json(PLACEMENT_PATH, placement)
    write_json(LOCK_PATH, lock)

    report = {
        "version": "chisa_original_face_alignment_v9_source_shape_frontal_eye_line",
        "updated_at": date.today().isoformat(),
        "rig_rules_version": RIG_RULES_VERSION,
        "source_rules_version": SOURCE_RULES_VERSION,
        "previous_placement_version": previous_placement_version,
        "manual_source_feature_boxes": deepcopy(MANUAL_SOURCE_FEATURE_BOXES),
        "manual_feature_centers": {name: center(box) for name, box in MANUAL_SOURCE_FEATURE_BOXES.items()},
        "original_source_feature_centers": deepcopy(ORIGINAL_SOURCE_FEATURE_CENTERS),
        "target_boxes": {name: list(box) for name, box in FACE_TARGET_BOXES.items()},
        "generated_face_rig_boxes": deepcopy(FACE_RIG_BOXES),
        "generated_face_rig_subpixel_offsets": deepcopy(FACE_RIG_SUBPIXEL_OFFSETS),
        "generated_face_rig_centers": {name: center(box) for name, box in FACE_RIG_BOXES.items()},
        "face_files": face_files,
        "non_face_layers_preserved": sorted(untouched_layers),
        "preview": str(PREVIEW_PATH.relative_to(PREVIEW_PATH.parents[4])).replace("\\", "/"),
    }
    write_json(REPORT_PATH, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
