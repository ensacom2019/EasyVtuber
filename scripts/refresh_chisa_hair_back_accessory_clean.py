from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
ALPHA_DIR = GPT_DIR / "alpha"
SOURCE_DIR = GPT_DIR / "source"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
TRANSITION_MANIFEST_PATH = (
    ROOT / "outputs" / "generated" / "chisa" / "hair_transition_generated" / "generated_front_hair_manifest.json"
)
BASE_PATH = ALPHA_DIR / "gpt_hair_back_candidate_09_source_crown_patch_alpha.png"
RAW_GENERATED_PATH = SOURCE_DIR / "gpt_hair_back_candidate_10_accessory_clean_generated_raw.png"
OUTPUT_PATH = ALPHA_DIR / "gpt_hair_back_candidate_10_accessory_clean_alpha.png"
REPORT_PATH = GPT_DIR / "hair_back_accessory_clean_manifest.json"
PREVIEW_PATH = GPT_DIR / "previews" / "gpt_hair_back_candidate_10_accessory_clean_review.png"
CANVAS = (1024, 1536)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def alpha_bbox(image: Image.Image, threshold: int = 8) -> list[int]:
    alpha = np.asarray(image.convert("RGBA").getchannel("A"))
    ys, xs = np.where(alpha > threshold)
    if len(xs) == 0:
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def mask_bbox(mask: np.ndarray) -> list[int] | None:
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def clear_hidden_rgb(image: Image.Image, threshold: int = 8) -> tuple[Image.Image, int]:
    rgba = np.asarray(image.convert("RGBA")).copy()
    hidden_colored = (rgba[..., 3] <= threshold) & np.any(rgba[..., :3] != 0, axis=2)
    count = int(hidden_colored.sum())
    rgba[rgba[..., 3] <= threshold] = 0
    return Image.fromarray(rgba, "RGBA"), count


def strict_red_mask(rgba: np.ndarray) -> np.ndarray:
    rgb = rgba[..., :3].astype(np.float32)
    return (
        (rgba[..., 3] > 8)
        & (rgb[..., 0] > 90)
        & (rgb[..., 0] > rgb[..., 1] * 1.45)
        & (rgb[..., 0] > rgb[..., 2] * 1.25)
        & ((rgb[..., 0] - np.minimum(rgb[..., 1], rgb[..., 2])) > 42)
    )


def extract_generated_hair(raw: Image.Image) -> Image.Image:
    """Recover hair alpha from the baked light-gray checkerboard in the generated edit."""
    rgba = np.asarray(raw.convert("RGBA")).copy()
    rgb = rgba[..., :3].astype(np.float32)
    luminance = rgb.mean(axis=2)
    alpha = np.clip((232.0 - luminance) * 15.0, 0, 255).astype(np.uint8)
    alpha = np.asarray(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(0.35)))
    rgba[..., 3] = alpha
    return Image.fromarray(rgba, "RGBA")


def fit_to_bbox(image: Image.Image, target_bbox: list[int]) -> tuple[Image.Image, dict]:
    source_bbox = alpha_bbox(image)
    if source_bbox == [0, 0, 0, 0]:
        raise ValueError("Generated clean hair has no extractable foreground.")

    crop = image.crop(tuple(source_bbox))
    target_w = target_bbox[2] - target_bbox[0]
    target_h = target_bbox[3] - target_bbox[1]
    scale = min(target_w / crop.width, target_h / crop.height)
    size = (max(1, round(crop.width * scale)), max(1, round(crop.height * scale)))
    fitted = crop.resize(size, Image.Resampling.LANCZOS)
    left = round((target_bbox[0] + target_bbox[2] - fitted.width) / 2)
    top = round((target_bbox[1] + target_bbox[3] - fitted.height) / 2)
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    canvas.alpha_composite(fitted, (left, top))
    return canvas, {
        "source_bbox": source_bbox,
        "target_bbox": target_bbox,
        "scale": round(float(scale), 6),
        "left": int(left),
        "top": int(top),
        "fitted_bbox": alpha_bbox(canvas),
    }


def match_patch_tone(generated: Image.Image, base: Image.Image) -> Image.Image:
    generated_arr = np.asarray(generated).astype(np.float32)
    base_arr = np.asarray(base).astype(np.float32)
    generated_rgb = generated_arr[..., :3]
    base_rgb = base_arr[..., :3]
    generated_mean = generated_rgb.mean(axis=2)
    base_mean = base_rgb.mean(axis=2)
    generated_mask = (generated_arr[..., 3] > 96) & (generated_mean > 18) & (generated_mean < 145)
    base_mask = (base_arr[..., 3] > 96) & (base_mean > 18) & (base_mean < 145) & ~strict_red_mask(base_arr)
    if generated_mask.sum() < 100 or base_mask.sum() < 100:
        return generated

    source_median = np.median(generated_rgb[generated_mask], axis=0)
    target_median = np.median(base_rgb[base_mask], axis=0)
    shift = np.clip(target_median - source_median, -18, 18)
    generated_rgb[generated_arr[..., 3] > 0] = np.clip(
        generated_rgb[generated_arr[..., 3] > 0] + shift,
        0,
        255,
    )
    generated_arr[..., :3] = generated_rgb
    return Image.fromarray(generated_arr.astype(np.uint8), "RGBA")


def build_clean_candidate(base: Image.Image, generated: Image.Image) -> tuple[Image.Image, dict]:
    base_arr = np.asarray(base).copy()
    red_before = strict_red_mask(base_arr)
    red_bbox = mask_bbox(red_before)
    if red_bbox is None:
        raise ValueError("The source hair_back no longer contains the expected baked ribbon region.")
    patch_box = [
        max(0, red_bbox[0] - 24),
        max(0, red_bbox[1] - 20),
        min(CANVAS[0], red_bbox[2] + 60),
        min(CANVAS[1], red_bbox[3] + 40),
    ]

    generated = match_patch_tone(generated, base)
    patch_mask = Image.new("L", CANVAS, 0)
    draw = ImageDraw.Draw(patch_mask)
    draw.rounded_rectangle(tuple(patch_box), radius=30, fill=255)
    patch_mask = patch_mask.filter(ImageFilter.GaussianBlur(11))

    # Remove the baked accessory completely before laying generated hair over the area.
    expanded_red = Image.fromarray(red_before.astype(np.uint8) * 255, "L")
    expanded_red = expanded_red.filter(ImageFilter.MaxFilter(11))
    clear_mask = np.asarray(expanded_red) > 0
    base_arr[clear_mask, 3] = 0
    base_arr[clear_mask, :3] = 0
    cleaned_base = Image.fromarray(base_arr, "RGBA")

    overlay = generated.copy()
    overlay_alpha = np.asarray(overlay.getchannel("A")).astype(np.float32)
    blend = np.asarray(patch_mask).astype(np.float32) / 255.0
    overlay.putalpha(Image.fromarray(np.clip(overlay_alpha * blend, 0, 255).astype(np.uint8), "L"))
    cleaned_base.alpha_composite(overlay)
    cleaned_base, hidden_rgb_pixels_removed = clear_hidden_rgb(cleaned_base)

    result_arr = np.asarray(cleaned_base)
    red_after = strict_red_mask(result_arr)
    return cleaned_base, {
        "red_pixels_before": int(red_before.sum()),
        "red_pixels_after": int(red_after.sum()),
        "cleared_red_region_pixels": int(clear_mask.sum()),
        "hidden_rgb_pixels_removed": hidden_rgb_pixels_removed,
        "hidden_rgb_pixels_after": int(
            ((result_arr[..., 3] <= 8) & np.any(result_arr[..., :3] != 0, axis=2)).sum()
        ),
        "detected_red_bbox": red_bbox,
        "patch_box": patch_box,
        "source_bbox": alpha_bbox(cleaned_base),
    }


def checker(size: tuple[int, int]) -> Image.Image:
    width, height = size
    yy, xx = np.mgrid[0:height, 0:width]
    tiles = ((xx // 18) + (yy // 18)) % 2
    rgb = np.where(tiles[..., None] == 0, 238, 207).astype(np.uint8)
    return Image.fromarray(np.repeat(rgb, 3, axis=2), "RGB").convert("RGBA")


def save_review(base: Image.Image, cleaned: Image.Image) -> None:
    crop_box = (360, 35, 665, 265)
    panel_size = (457, 345)
    header_height = 38
    panels = []
    for image in (base, cleaned):
        crop = image.crop(crop_box).resize(panel_size, Image.Resampling.LANCZOS)
        panel = checker(panel_size)
        panel.alpha_composite(crop)
        panels.append(panel)
    review = Image.new("RGB", (panel_size[0] * 2, panel_size[1] + header_height), (27, 30, 34))
    review.paste(panels[0].convert("RGB"), (0, header_height))
    review.paste(panels[1].convert("RGB"), (panel_size[0], header_height))
    draw = ImageDraw.Draw(review)
    draw.text((12, 12), "BEFORE: ribbon and face remnants baked into hair_back", fill=(245, 111, 123))
    draw.text((panel_size[0] + 12, 12), "AFTER: clean generated hair_back", fill=(75, 214, 188))
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    review.save(PREVIEW_PATH)


def main() -> None:
    for path in (BASE_PATH, RAW_GENERATED_PATH, PLACEMENT_PATH):
        if not path.exists():
            raise FileNotFoundError(path)

    base = Image.open(BASE_PATH).convert("RGBA")
    if base.size != CANVAS:
        raise ValueError(f"Base hair size must be {CANVAS}, got {base.size}.")
    raw = Image.open(RAW_GENERATED_PATH).convert("RGBA")
    extracted = extract_generated_hair(raw)
    fitted, fit_stats = fit_to_bbox(extracted, alpha_bbox(base))
    cleaned, cleanup_stats = build_clean_candidate(base, fitted)
    cleaned.save(OUTPUT_PATH)
    save_review(base, cleaned)

    placement = read_json(PLACEMENT_PATH)
    hair_back = next(layer for layer in placement["layers"] if layer["name"] == "hair_back")
    hair_back.update(
        {
            "file": "alpha/gpt_hair_back_candidate_10_accessory_clean_alpha.png",
            "left": 0,
            "top": 0,
            "scale": 1,
            "source_bbox": cleanup_stats["source_bbox"],
            "anchor_source": "generated_accessory_clean_back_hair_with_locked_outer_silhouette",
        }
    )
    placement["version"] = "chisa_gpt_parts_layout_v18_accessory_clean_sanitized_hair_back"
    placement["rule"] = (
        "User-reviewed face placement remains authoritative. hair_back preserves the locked outer silhouette and uses "
        "newly generated hair to reconstruct the ribbon-occluded region; accessory_hair_ribbon is a separate layer only."
    )
    write_json(PLACEMENT_PATH, placement)

    if TRANSITION_MANIFEST_PATH.exists():
        transition = read_json(TRANSITION_MANIFEST_PATH)
        transition["active_back_file"] = "alpha/gpt_hair_back_candidate_10_accessory_clean_alpha.png"
        transition.setdefault("rules", {})["separate_hair_accessory_from_hair_back"] = True
        write_json(TRANSITION_MANIFEST_PATH, transition)

    report = {
        "version": "chisa_hair_back_accessory_clean_v2_hidden_rgb_sanitized",
        "ok": cleanup_stats["red_pixels_after"] == 0 and cleanup_stats["hidden_rgb_pixels_after"] == 0,
        "source_type": "reference_guided_generated_reconstruction_not_crop",
        "base_file": str(BASE_PATH.relative_to(ROOT)).replace("\\", "/"),
        "generated_raw_file": str(RAW_GENERATED_PATH.relative_to(ROOT)).replace("\\", "/"),
        "candidate_file": str(OUTPUT_PATH.relative_to(GPT_DIR)).replace("\\", "/"),
        "separate_accessory_file": "alpha/gpt_accessory_hair_ribbon_candidate_02_alpha.png",
        "rules": {
            "preserve_locked_outer_hair_silhouette": True,
            "replace_only_contaminated_upper_hair_region": True,
            "remove_accessory_from_hair_back": True,
            "keep_accessory_as_separate_layer": True,
            "clear_rgb_where_alpha_is_hidden": True,
        },
        "fit": fit_stats,
        "cleanup": cleanup_stats,
        "review_preview": str(PREVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
    }
    write_json(REPORT_PATH, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        raise RuntimeError("Accessory-red pixels remain in the cleaned hair_back candidate.")


if __name__ == "__main__":
    main()
