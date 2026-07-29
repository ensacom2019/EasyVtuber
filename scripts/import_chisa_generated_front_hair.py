from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
GENERATED_DIR = ROOT / "outputs" / "generated" / "chisa" / "hair_transition_generated"
DEFAULT_INPUT = GENERATED_DIR / "chisa_hair_front_transition_v1_alpha.png"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
PACKAGE_MANIFEST = ROOT / "outputs" / "live2d" / "chisa_cubism_import" / "cubism_layer_manifest.json"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
FULL_OUT_PATH = GPT_DIR / "alpha" / "gpt_hair_crown_front_candidate_11_source_alpha.png"
CROWN_OUT_PATH = GPT_DIR / "alpha" / "gpt_hair_crown_candidate_03_back_lift_connector_alpha.png"
FRONT_OUT_PATH = GPT_DIR / "alpha" / "gpt_hair_front_candidate_11_guided_bangs_alpha.png"
FRONT_MASK_GUIDE = GPT_DIR / "alpha" / "gpt_hair_front_candidate_06_transition_blend_alpha.png"
MANIFEST_PATH = GENERATED_DIR / "generated_front_hair_manifest.json"
REVIEW_PATH = GENERATED_DIR / "previews" / "chisa_hair_front_candidate11_back_lift_review.png"
TARGET_BOX = [430, 61, 601, 176]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def alpha_bbox(image: Image.Image) -> list[int]:
    bbox = image.getchannel("A").getbbox()
    return [int(value) for value in bbox] if bbox else [0, 0, 0, 0]


def clean_alpha(image: Image.Image) -> Image.Image:
    rgba = np.array(image.convert("RGBA"))
    alpha = rgba[:, :, 3]
    binary = (alpha > 8).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    if count > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        largest = int(areas.max())
        minimum = max(20, round(largest * 0.0015))
        keep = np.zeros_like(binary, dtype=bool)
        for label in range(1, count):
            if int(stats[label, cv2.CC_STAT_AREA]) >= minimum:
                keep |= labels == label
        rgba[:, :, 3] = np.where(keep, alpha, 0).astype(np.uint8)
    rgba[rgba[:, :, 3] <= 8] = 0
    return Image.fromarray(rgba, "RGBA")


def robust_color_match(source: Image.Image, target_pixels: np.ndarray) -> tuple[Image.Image, dict]:
    rgba = np.array(source.convert("RGBA"))
    visible = rgba[:, :, 3] > 24
    source_pixels = rgba[:, :, :3][visible].astype(np.float32)
    if len(source_pixels) < 32 or len(target_pixels) < 32:
        return source, {"applied": False}

    source_low, source_high = np.percentile(source_pixels, (15, 86), axis=0)
    target_low, target_high = np.percentile(target_pixels, (15, 86), axis=0)
    scale = np.clip((target_high - target_low) / np.maximum(8, source_high - source_low), 0.62, 1.48)
    mapped = (rgba[:, :, :3].astype(np.float32) - source_low) * scale + target_low
    matched = rgba[:, :, :3].astype(np.float32) * 0.28 + mapped * 0.72
    rgba[:, :, :3] = np.clip(matched, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA"), {
        "applied": True,
        "source_low": [round(float(value), 2) for value in source_low],
        "source_high": [round(float(value), 2) for value in source_high],
        "target_low": [round(float(value), 2) for value in target_low],
        "target_high": [round(float(value), 2) for value in target_high],
        "scale": [round(float(value), 4) for value in scale],
    }


def suppress_bright_root_rim(image: Image.Image, target_pixels: np.ndarray) -> Image.Image:
    rgba = np.array(image.convert("RGBA"))
    alpha = rgba[:, :, 3]
    visible = alpha > 8
    eroded = cv2.erode(visible.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1) > 0
    edge = visible & ~eroded
    height = rgba.shape[0]
    edge &= np.arange(height)[:, None] < height * 0.62
    luminance = 0.299 * rgba[:, :, 0] + 0.587 * rgba[:, :, 1] + 0.114 * rgba[:, :, 2]
    target_luminance = 0.299 * target_pixels[:, 0] + 0.587 * target_pixels[:, 1] + 0.114 * target_pixels[:, 2]
    bright_edge = edge & (luminance > np.percentile(target_luminance, 76))
    dark_tone = np.percentile(target_pixels, 30, axis=0)
    pixels = rgba[:, :, :3].astype(np.float32)
    pixels[bright_edge] = pixels[bright_edge] * 0.38 + dark_tone * 0.62
    rgba[:, :, :3] = np.clip(pixels, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def split_crown_and_bangs(
    image: Image.Image,
    front_mask_guide: Image.Image,
    active_back: Image.Image,
    head_face_base: Image.Image,
) -> tuple[Image.Image, Image.Image]:
    rgba = np.array(image.convert("RGBA"))
    bbox = alpha_bbox(image)
    if bbox == [0, 0, 0, 0]:
        raise ValueError("Cannot split an empty crown/front image")
    back_rgba = np.array(active_back.convert("RGBA"))
    head_alpha = np.array(head_face_base.convert("RGBA").getchannel("A"), dtype=np.float32)
    head_alpha = cv2.dilate(head_alpha.astype(np.uint8), np.ones((5, 5), np.uint8), iterations=1).astype(np.float32)
    yy = np.arange(rgba.shape[0], dtype=np.float32)[:, None]
    crown_fade = np.clip((yy - 142.0) / 34.0, 0, 1)
    crown_fade = crown_fade * crown_fade * (3 - 2 * crown_fade)
    crown_weight = 1 - crown_fade
    crown_alpha = back_rgba[:, :, 3].astype(np.float32) * (head_alpha / 255.0) * crown_weight
    back_rgb = back_rgba[:, :, :3].astype(np.int16)
    red_artifact = (
        (back_rgb[:, :, 0] > back_rgb[:, :, 1] + 34)
        & (back_rgb[:, :, 0] > back_rgb[:, :, 2] + 24)
        & (back_rgb[:, :, 0] > 92)
    )
    crown_alpha[red_artifact] = 0
    crown = back_rgba.copy()
    crown[:, :, 3] = np.round(crown_alpha).astype(np.uint8)
    front = rgba.copy()
    guide_alpha = np.array(front_mask_guide.convert("RGBA").getchannel("A"), dtype=np.float32) / 255.0
    if guide_alpha.shape != rgba.shape[:2]:
        raise ValueError("Front silhouette guide must use the canonical canvas size")
    front[:, :, 3] = np.round(rgba[:, :, 3].astype(np.float32) * guide_alpha).astype(np.uint8)
    return clean_alpha(Image.fromarray(crown, "RGBA")), clean_alpha(Image.fromarray(front, "RGBA"))


def place_in_box(source: Image.Image, box: list[int], canvas: tuple[int, int]) -> Image.Image:
    bbox = alpha_bbox(source)
    if bbox == [0, 0, 0, 0]:
        raise ValueError("Generated front hair has no visible pixels")
    cropped = source.crop(tuple(bbox))
    target_size = (max(1, box[2] - box[0]), max(1, box[3] - box[1]))
    fitted = ImageOps.fit(cropped, target_size, Image.Resampling.LANCZOS, centering=(0.5, 0.52))
    left = box[0]
    top = box[1]
    full = Image.new("RGBA", canvas, (0, 0, 0, 0))
    full.alpha_composite(fitted, (left, top))
    return full


def load_font(size: int) -> ImageFont.ImageFont:
    for path in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/arial.ttf")):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def checker(size: tuple[int, int], tile: int = 18) -> Image.Image:
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], tile):
        for x in range(0, size[0], tile):
            value = 54 if ((x // tile) + (y // tile)) % 2 == 0 else 38
            draw.rectangle((x, y, x + tile, y + tile), fill=(value, value, value, 255))
    return image


def package_base_without_front(canvas: tuple[int, int]) -> Image.Image | None:
    if not PACKAGE_MANIFEST.exists():
        return None
    manifest = read_json(PACKAGE_MANIFEST)
    base = Image.new("RGBA", canvas, (0, 0, 0, 0))
    package_dir = PACKAGE_MANIFEST.parent
    for layer in manifest.get("layers", []):
        if layer["name"] in {"hair_crown", "hair_front"} or float(layer.get("default_opacity", 1)) <= 0:
            continue
        path = package_dir / layer["full_canvas_png"]
        if path.exists():
            base.alpha_composite(Image.open(path).convert("RGBA"))
    return base


def package_layer_image(name: str) -> Image.Image | None:
    if not PACKAGE_MANIFEST.exists():
        return None
    manifest = read_json(PACKAGE_MANIFEST)
    layer = next((item for item in manifest.get("layers", []) if item["name"] == name), None)
    if layer is None:
        return None
    path = PACKAGE_MANIFEST.parent / layer["full_canvas_png"]
    return Image.open(path).convert("RGBA") if path.exists() else None


def save_review(
    old_front: Image.Image,
    new_crown: Image.Image,
    new_front: Image.Image,
    canvas: tuple[int, int],
) -> None:
    crop_box = (350, 20, 680, 300)
    base = package_base_without_front(canvas)
    if base is None:
        base = Image.new("RGBA", canvas, (0, 0, 0, 0))
    source = Image.open(SOURCE_PATH).convert("RGBA")
    panels = []
    for image, layers in ((source, ()), (base, (old_front,)), (base, (new_crown, new_front))):
        composed = image.copy()
        for layer in layers:
            composed.alpha_composite(layer)
        panels.append(composed.crop(crop_box).resize((495, 420), Image.Resampling.LANCZOS))

    labels = ("SOURCE", "BEFORE", "NEW CROWN + BANGS")
    sheet = Image.new("RGBA", (1485, 468), (19, 21, 24, 255))
    draw = ImageDraw.Draw(sheet)
    font = load_font(19)
    for index, (panel, label) in enumerate(zip(panels, labels)):
        x = index * 495
        backdrop = checker(panel.size)
        backdrop.alpha_composite(panel)
        sheet.alpha_composite(backdrop, (x, 0))
        draw.text((x + 14, 434), label, fill=(242, 244, 246, 255), font=font)
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(REVIEW_PATH)


def import_candidate(input_path: Path) -> dict:
    placement = read_json(PLACEMENT_PATH)
    canvas = tuple(int(value) for value in placement["canvas"])
    by_name = {layer["name"]: layer for layer in placement["layers"]}
    front_layer = by_name["hair_front"]
    back_layer = by_name["hair_back"]
    target_box = TARGET_BOX.copy()
    old_front_path = GPT_DIR / front_layer["file"]
    back_path = GPT_DIR / back_layer["file"]

    generated = Image.open(input_path).convert("RGBA")
    if min(generated.size) < 512:
        raise ValueError(f"Generated front hair source is too small: {generated.size}")
    generated = clean_alpha(generated)
    bbox = alpha_bbox(generated)
    if bbox == [0, 0, 0, 0]:
        raise ValueError("Generated front hair source is empty after chroma removal")
    generated = generated.crop(tuple(bbox))
    generated = clean_alpha(generated)

    back = Image.open(back_path).convert("RGBA")
    sample_bottom = target_box[1] + round((target_box[3] - target_box[1]) * 0.72)
    sample_box = (
        max(0, target_box[0] - 14),
        max(0, target_box[1] - 8),
        min(canvas[0], target_box[2] + 14),
        min(canvas[1], sample_bottom),
    )
    back_sample = np.array(back.crop(sample_box).convert("RGBA"))
    target_pixels = back_sample[:, :, :3][back_sample[:, :, 3] > 64].astype(np.float32)
    if len(target_pixels) < 32:
        raise ValueError("Active back hair does not provide enough crown pixels for tone matching")

    generated, color_match = robust_color_match(generated, target_pixels)
    generated = suppress_bright_root_rim(generated, target_pixels)
    candidate = place_in_box(generated, target_box, canvas)
    candidate_bbox = alpha_bbox(candidate)
    if not FRONT_MASK_GUIDE.exists():
        raise FileNotFoundError(f"Front silhouette guide is missing: {FRONT_MASK_GUIDE}")
    front_mask_guide = Image.open(FRONT_MASK_GUIDE).convert("RGBA")
    head_face_base = package_layer_image("head_face_base")
    if head_face_base is None:
        raise FileNotFoundError("Packaged head_face_base is required to build the crown connector mask")
    crown_candidate, front_candidate = split_crown_and_bangs(candidate, front_mask_guide, back, head_face_base)
    crown_bbox = alpha_bbox(crown_candidate)
    front_bbox = alpha_bbox(front_candidate)
    FULL_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    candidate.save(FULL_OUT_PATH)
    crown_candidate.save(CROWN_OUT_PATH)
    front_candidate.save(FRONT_OUT_PATH)

    old_front = Image.open(old_front_path).convert("RGBA")
    save_review(old_front, crown_candidate, front_candidate, canvas)

    rgba = np.array(candidate)
    alpha = rgba[:, :, 3]
    visible = alpha > 8
    greenish = visible & (rgba[:, :, 1] > rgba[:, :, 0] + 50) & (rgba[:, :, 1] > rgba[:, :, 2] + 50)
    local = alpha[candidate_bbox[1] : candidate_bbox[3], candidate_bbox[0] : candidate_bbox[2]] > 8
    row_widths = np.array([np.count_nonzero(row) for row in local]) if local.size else np.array([0])
    top_rows = row_widths[: max(1, round(len(row_widths) * 0.18))]
    top_width_ratio = float(top_rows.mean() / max(1, row_widths.max()))

    errors = []
    warnings = []
    if int(visible.sum()) < 350:
        errors.append("Placed front hair has too few visible pixels")
    if float(greenish.sum() / max(1, visible.sum())) > 0.008:
        errors.append("Visible chroma-green contamination remains")
    if candidate_bbox[2] - candidate_bbox[0] < round((target_box[2] - target_box[0]) * 0.72):
        errors.append("Generated crown/front layer leaves uncovered skin gaps inside the existing target box")

    overlap = visible & (np.array(back.getchannel("A")) > 64)
    front_lum = 0.299 * rgba[:, :, 0] + 0.587 * rgba[:, :, 1] + 0.114 * rgba[:, :, 2]
    back_rgb = np.array(back)[:, :, :3]
    back_lum = 0.299 * back_rgb[:, :, 0] + 0.587 * back_rgb[:, :, 1] + 0.114 * back_rgb[:, :, 2]
    luminance_gap = float(np.median(np.abs(front_lum[overlap] - back_lum[overlap]))) if np.any(overlap) else None
    if luminance_gap is not None and luminance_gap > 48:
        warnings.append("Front/back overlap luminance gap is high; inspect the review sheet")

    manifest = {
        "version": "chisa_generated_front_hair_transition_v5_back_lift_crown_guided_bangs",
        "active": not errors,
        "review_status": "auto_applied_candidate_pending_user_review" if not errors else "rejected_by_structural_validation",
        "source_type": "reference_guided_new_generation_not_legacy_crop",
        "source_atlas": str(input_path.relative_to(ROOT)).replace("\\", "/"),
        "previous_front_file": front_layer["file"],
        "active_back_file": back_layer["file"],
        "candidate_file": str(FRONT_OUT_PATH.relative_to(GPT_DIR)).replace("\\", "/"),
        "full_candidate_file": str(FULL_OUT_PATH.relative_to(GPT_DIR)).replace("\\", "/"),
        "crown_candidate_file": str(CROWN_OUT_PATH.relative_to(GPT_DIR)).replace("\\", "/"),
        "target_box": target_box,
        "candidate_bbox": front_bbox,
        "full_candidate_bbox": candidate_bbox,
        "crown_candidate_bbox": crown_bbox,
        "rules": {
            "preserve_existing_head_size_and_target_box": True,
            "preserve_crown_coverage_above_head_face_base": True,
            "avoid_transparent_skin_gaps_between_front_and_back_hair": True,
            "split_fixed_crown_connector_from_swaying_bangs": True,
            "crown_connector_uses_active_back_rgb_above_head_face_base": True,
            "reuse_previous_front_alpha_only_as_silhouette_guide": True,
            "do_not_reuse_previous_front_rgb_pixels": True,
            "match_active_back_hair_tone": True,
            "suppress_bright_outer_root_rim": True,
            "keep_lower_bangs_above_face_features": True,
        },
        "metrics": {
            "alpha_pixels": int(visible.sum()),
            "top_root_width_ratio": round(top_width_ratio, 4),
            "green_contamination_ratio": round(float(greenish.sum() / max(1, visible.sum())), 6),
            "overlap_luminance_median_gap": round(luminance_gap, 3) if luminance_gap is not None else None,
            "color_match": color_match,
        },
        "validation": {"ok": not errors, "errors": errors, "warnings": warnings},
        "review_preview": str(REVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
    }
    write_json(MANIFEST_PATH, manifest)

    if errors:
        return manifest

    front_layer.update(
        {
            "file": str(FRONT_OUT_PATH.relative_to(GPT_DIR)).replace("\\", "/"),
            "left": 0,
            "top": 0,
            "scale": 1,
            "source_bbox": front_bbox,
            "anchor_source": "generated_split_crown_connector_and_front_bangs",
        }
    )
    placement["version"] = "chisa_gpt_parts_layout_v17_sanitized_back_lift_crown_guided_bangs"
    placement["rule"] = (
        "Reviewed manual source guides define face targets. Detector output is diagnostic only. "
        "Full-canvas face and hair parts use canonical identity transforms. A fixed generated crown connector "
        "preserves scalp coverage above the face base while separate front bangs keep local sway."
    )
    placement["hair_transition_manifest"] = str(MANIFEST_PATH.relative_to(ROOT)).replace("\\", "/")
    write_json(PLACEMENT_PATH, placement)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    manifest = import_candidate(args.input.resolve())
    print(
        json.dumps(
            {
                "ok": manifest["validation"]["ok"],
                "active": manifest["active"],
                "candidate": manifest["candidate_file"],
                "target_box": manifest["target_box"],
                "metrics": manifest["metrics"],
                "warnings": manifest["validation"]["warnings"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if manifest["validation"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
