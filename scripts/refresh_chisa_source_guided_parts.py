from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from chisa_model_rules import (
    BASE_HAIR_BACK_TRANSFORM,
    BASE_HAIR_FRONT_TRANSFORM,
    CANVAS,
    FACE_TARGET_BOXES,
    FULL_CANVAS_ACTIVE_LAYERS,
    PLACEMENT_LAYER_Z,
    RIG_RULES_VERSION,
    SOURCE_FACE_GUIDE,
    SOURCE_HEAD_GUIDE,
    SOURCE_RULES_VERSION,
    validate_rules,
)


ROOT = Path(__file__).resolve().parents[1]
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
ALPHA_DIR = GPT_DIR / "alpha"
PREVIEW_DIR = ROOT / "outputs" / "generated" / "chisa" / "anime_face_detector"
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
LOCK_PATH = GPT_DIR / "USER_LOCKED_PLACEMENT.json"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def bbox_from_alpha(image: Image.Image, threshold: int = 8) -> list[int]:
    alpha = np.array(image.convert("RGBA").getchannel("A"))
    ys, xs = np.where(alpha > threshold)
    if len(xs) == 0:
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def dark_hair_mask(rgba: np.ndarray) -> np.ndarray:
    rgb = rgba[..., :3].astype(np.float32)
    alpha = rgba[..., 3] > 8
    mean = rgb.mean(axis=2)
    red_ribbon = (rgb[..., 0] > 95) & (rgb[..., 0] > rgb[..., 1] * 1.35) & (rgb[..., 0] > rgb[..., 2] * 1.15)
    skin = (rgb[..., 0] > 150) & (rgb[..., 1] > 105) & (rgb[..., 2] > 95) & (rgb[..., 0] > rgb[..., 2] * 1.08)
    return alpha & (mean < 145) & ~red_ribbon & ~skin


def hair_highlight_mask(rgba: np.ndarray) -> np.ndarray:
    rgb = rgba[..., :3].astype(np.float32)
    alpha = rgba[..., 3] > 8
    mean = rgb.mean(axis=2)
    red_ribbon = (rgb[..., 0] > 95) & (rgb[..., 0] > rgb[..., 1] * 1.35) & (rgb[..., 0] > rgb[..., 2] * 1.15)
    skin = (rgb[..., 0] > 150) & (rgb[..., 1] > 105) & (rgb[..., 2] > 95) & (rgb[..., 0] > rgb[..., 2] * 1.08)
    return alpha & (mean > 78) & (mean < 175) & ~red_ribbon & ~skin


def source_head_highlight_mean() -> np.ndarray:
    source = Image.open(SOURCE).convert("RGBA")
    arr = np.array(source).astype(np.float32)
    rgb = arr[..., :3]
    alpha = arr[..., 3] > 8
    mean = rgb.mean(axis=2)
    region = np.zeros(mean.shape, dtype=bool)
    region[40:260, 250:760] = True
    red_ribbon = (rgb[..., 0] > 95) & (rgb[..., 0] > rgb[..., 1] * 1.35) & (rgb[..., 0] > rgb[..., 2] * 1.15)
    skin = (rgb[..., 0] > 150) & (rgb[..., 1] > 105) & (rgb[..., 2] > 95) & (rgb[..., 0] > rgb[..., 2] * 1.08)
    mask = region & alpha & (mean > 78) & (mean < 175) & ~red_ribbon & ~skin
    if mask.sum() < 100:
        return np.array([110, 104, 105], dtype=np.float32)
    return rgb[mask].mean(axis=0)


def align_hair_highlights(candidate: Path, out: Path, target_rgb: np.ndarray, strength: float) -> dict:
    image = Image.open(candidate).convert("RGBA")
    arr = np.array(image).astype(np.float32)
    mask = hair_highlight_mask(arr)
    if mask.sum() < 100:
        image.save(out)
        return {"changed": False, "highlight_pixels": int(mask.sum())}

    before = arr[..., :3][mask].mean(axis=0)
    shift = (target_rgb - before) * strength
    arr[..., :3][mask] = np.clip(arr[..., :3][mask] + shift, 0, 255)
    Image.fromarray(arr.astype(np.uint8), "RGBA").save(out)
    after = arr[..., :3][mask].mean(axis=0)
    return {
        "changed": True,
        "highlight_pixels": int(mask.sum()),
        "target_rgb": [round(float(v), 2) for v in target_rgb],
        "highlight_mean_before": [round(float(v), 2) for v in before],
        "highlight_mean_after": [round(float(v), 2) for v in after],
    }


def build_source_crown_hair_back(base_part: Path, placement: dict, out: Path) -> dict:
    base_layer = next(layer for layer in placement["layers"] if layer["name"] == "hair_back")
    placed_layer = {
        **base_layer,
        **BASE_HAIR_BACK_TRANSFORM,
        "file": f"alpha/{base_part.name}",
    }
    base = place_layer(placed_layer)
    source = Image.open(SOURCE).convert("RGBA")
    src_arr = np.array(source).astype(np.float32)
    rgb = src_arr[..., :3]
    mean = rgb.mean(axis=2)

    region = np.zeros((CANVAS[1], CANVAS[0]), dtype=bool)
    region[38:185, 430:610] = True
    red_ribbon = (rgb[..., 0] > 100) & (rgb[..., 0] > rgb[..., 1] * 1.35) & (rgb[..., 0] > rgb[..., 2] * 1.12)
    skin = (rgb[..., 0] > 145) & (rgb[..., 1] > 95) & (rgb[..., 2] > 85) & (rgb[..., 0] > rgb[..., 2] * 1.06)
    crown_mask = region & (mean < 150) & ~red_ribbon & ~skin

    alpha = Image.fromarray((crown_mask.astype(np.uint8) * 255), "L")
    alpha = alpha.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.9))
    patch_arr = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    source_arr = np.array(source)
    patch_arr[..., :3] = source_arr[..., :3]
    patch_arr[..., 3] = np.array(alpha)

    hybrid = base.copy()
    hybrid.alpha_composite(Image.fromarray(patch_arr, "RGBA"))
    hybrid.save(out)
    return {
        "changed": True,
        "base_file": f"alpha/{base_part.name}",
        "source_crown_pixels": int(crown_mask.sum()),
        "source_bbox": bbox_from_alpha(hybrid),
    }


def build_front_hair_transition_part(front_part: Path, back_part: Path, placement: dict, out: Path) -> dict:
    front_layer = next(layer for layer in placement["layers"] if layer["name"] == "hair_front")
    placed_layer = {
        **front_layer,
        **BASE_HAIR_FRONT_TRANSFORM,
        "file": f"alpha/{front_part.name}",
    }
    front_canvas = place_layer(placed_layer)
    back_canvas = Image.open(back_part).convert("RGBA")

    front_arr = np.array(front_canvas).astype(np.float32)
    back_arr = np.array(back_canvas).astype(np.float32)
    front_alpha = front_arr[..., 3]
    back_alpha = back_arr[..., 3]

    alpha_img = Image.fromarray((front_alpha > 8).astype(np.uint8) * 255, "L")
    inner = np.array(alpha_img.filter(ImageFilter.MinFilter(5))) > 0
    edge = (front_alpha > 8) & ~inner

    roi = np.zeros((CANVAS[1], CANVAS[0]), dtype=bool)
    roi[45:205, 400:640] = True
    transition = edge & (back_alpha > 8) & roi

    if transition.sum() > 0:
        front_rgb = front_arr[..., :3]
        back_rgb = back_arr[..., :3]
        front_lum = 0.2126 * front_rgb[..., 0] + 0.7152 * front_rgb[..., 1] + 0.0722 * front_rgb[..., 2]
        back_lum = 0.2126 * back_rgb[..., 0] + 0.7152 * back_rgb[..., 1] + 0.0722 * back_rgb[..., 2]
        visible_rim = transition & ((front_lum > back_lum + 2) | (front_lum > 70))
        blend = 0.32
        front_rgb[visible_rim] = np.clip(front_rgb[visible_rim] * (1 - blend) + back_rgb[visible_rim] * blend, 0, 255)

        softened_alpha = np.array(Image.fromarray(front_alpha.astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.65))).astype(np.float32)
        front_alpha[transition] = np.minimum(front_alpha[transition] * 0.94, np.maximum(softened_alpha[transition], 185))
        front_arr[..., :3] = front_rgb
        front_arr[..., 3] = front_alpha

    Image.fromarray(np.clip(front_arr, 0, 255).astype(np.uint8), "RGBA").save(out)
    return {
        "changed": True,
        "source_file": f"alpha/{front_part.name}",
        "transition_pixels": int(transition.sum()),
        "source_bbox": bbox_from_alpha(Image.fromarray(np.clip(front_arr, 0, 255).astype(np.uint8), "RGBA")),
    }


def match_rgb_stats(candidate: Path, reference: Path, out: Path, strength: float = 0.82) -> dict:
    cand = Image.open(candidate).convert("RGBA")
    ref = Image.open(reference).convert("RGBA")
    cand_arr = np.array(cand).astype(np.float32)
    ref_arr = np.array(ref).astype(np.float32)

    cand_mask = dark_hair_mask(cand_arr)
    ref_mask = dark_hair_mask(ref_arr)
    if cand_mask.sum() < 100 or ref_mask.sum() < 100:
        cand.save(out)
        return {"candidate_pixels": int(cand_mask.sum()), "reference_pixels": int(ref_mask.sum()), "changed": False}

    cand_rgb = cand_arr[..., :3]
    ref_rgb = ref_arr[..., :3]
    cand_mean = cand_rgb[cand_mask].mean(axis=0)
    cand_std = cand_rgb[cand_mask].std(axis=0) + 1e-6
    ref_mean = ref_rgb[ref_mask].mean(axis=0)
    ref_std = ref_rgb[ref_mask].std(axis=0) + 1e-6

    corrected = (cand_rgb - cand_mean) * (ref_std / cand_std) + ref_mean
    corrected = np.clip(corrected, 0, 255)
    blended = cand_rgb.copy()
    blended[cand_mask] = cand_rgb[cand_mask] * (1 - strength) + corrected[cand_mask] * strength
    cand_arr[..., :3] = np.clip(blended, 0, 255)
    Image.fromarray(cand_arr.astype(np.uint8), "RGBA").save(out)

    return {
        "candidate_pixels": int(cand_mask.sum()),
        "reference_pixels": int(ref_mask.sum()),
        "changed": True,
        "candidate_mean_before": [round(float(v), 2) for v in cand_mean],
        "reference_mean": [round(float(v), 2) for v in ref_mean],
        "candidate_mean_after": [round(float(v), 2) for v in cand_arr[..., :3][cand_mask].mean(axis=0)],
    }


def isolate_source_feature(name: str, crop_box: tuple[int, int, int, int]) -> tuple[str, list[int]]:
    source = Image.open(SOURCE).convert("RGBA")
    features = Image.open(ROOT / "outputs" / "generated" / "chisa" / "parts" / "full_canvas" / "080_face_features.png").convert("RGBA")
    src_arr = np.array(source)
    feat_arr = np.array(features)
    out_arr = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)

    x1, y1, x2, y2 = crop_box
    feature_alpha = feat_arr[y1:y2, x1:x2, 3]
    visible = feature_alpha > 8
    out_arr[y1:y2, x1:x2, :3] = src_arr[y1:y2, x1:x2, :3]
    out_arr[y1:y2, x1:x2, 3] = np.where(visible, feature_alpha, 0).astype(np.uint8)

    # Keep a tiny antialias halo where the existing separated source mask already has one.
    image = Image.fromarray(out_arr, "RGBA")
    bbox = bbox_from_alpha(image)
    out_name = f"gpt_{name}_candidate_04_source_guided_alpha.png"
    image.save(ALPHA_DIR / out_name)
    return f"alpha/{out_name}", bbox


def isolate_source_detail_by_contrast(name: str, crop_box: tuple[int, int, int, int]) -> tuple[str, list[int]]:
    source = Image.open(SOURCE).convert("RGBA")
    src_arr = np.array(source)
    out_arr = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)

    x1, y1, x2, y2 = crop_box
    crop_rgb = src_arr[y1:y2, x1:x2, :3].astype(np.float32)
    skin = np.median(crop_rgb.reshape(-1, 3), axis=0)
    distance = np.sqrt(((crop_rgb - skin) ** 2).sum(axis=2))
    alpha = np.clip((distance - 5) * 26, 0, 255).astype(np.uint8)
    dark_detail = crop_rgb.mean(axis=2) < 230
    alpha = np.where(dark_detail, alpha, 0).astype(np.uint8)

    out_arr[y1:y2, x1:x2, :3] = src_arr[y1:y2, x1:x2, :3]
    out_arr[y1:y2, x1:x2, 3] = alpha
    image = Image.fromarray(out_arr, "RGBA")
    bbox = bbox_from_alpha(image)
    out_name = f"gpt_{name}_candidate_04_source_guided_alpha.png"
    image.save(ALPHA_DIR / out_name)
    return f"alpha/{out_name}", bbox


def isolate_source_mouth_by_contrast(name: str, crop_box: tuple[int, int, int, int]) -> tuple[str, list[int]]:
    source = Image.open(SOURCE).convert("RGBA")
    src_arr = np.array(source)
    out_arr = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)

    x1, y1, x2, y2 = crop_box
    crop_rgb = src_arr[y1:y2, x1:x2, :3].astype(np.float32)
    skin = np.median(crop_rgb.reshape(-1, 3), axis=0)
    distance = np.sqrt(((crop_rgb - skin) ** 2).sum(axis=2))
    mean = crop_rgb.mean(axis=2)
    red_line = (crop_rgb[..., 0] > 95) & (crop_rgb[..., 0] > crop_rgb[..., 1] * 1.08) & (crop_rgb[..., 0] > crop_rgb[..., 2] * 0.98)
    dark_line = (mean < 172) & (distance > 12)
    mask = red_line | dark_line
    alpha = np.where(mask, np.clip((distance - 7) * 22, 90, 255), 0).astype(np.uint8)
    alpha = np.array(Image.fromarray(alpha, "L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.35)))

    out_arr[y1:y2, x1:x2, :3] = src_arr[y1:y2, x1:x2, :3]
    out_arr[y1:y2, x1:x2, 3] = alpha
    image = Image.fromarray(out_arr, "RGBA")
    bbox = bbox_from_alpha(image)

    # The separated source mask can collapse the closed mouth to a few pixels.
    # Keep the original mouth box width as the neutral mouth guide in that case.
    if bbox[2] - bbox[0] < 24:
        mouth_pixels = crop_rgb[mask]
        if len(mouth_pixels) > 0:
            color = tuple(int(v) for v in np.median(mouth_pixels, axis=0))
        else:
            color = (132, 58, 68)
        image = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        cy = y1 + round((y2 - y1) * 0.35)
        left = x1 + round((x2 - x1) * 0.12)
        right = x2 - round((x2 - x1) * 0.12)
        draw.line([(left, cy), ((left + right) // 2, cy + 1), (right, cy)], fill=(*color, 210), width=2, joint="curve")
        image = image.filter(ImageFilter.GaussianBlur(0.25))
        bbox = bbox_from_alpha(image)

    out_name = f"gpt_{name}_candidate_04_source_guided_alpha.png"
    image.save(ALPHA_DIR / out_name)
    return f"alpha/{out_name}", bbox


def isolate_source_eye_by_contrast(name: str, crop_box: tuple[int, int, int, int]) -> tuple[str, list[int]]:
    source = Image.open(SOURCE).convert("RGBA")
    features = Image.open(ROOT / "outputs" / "generated" / "chisa" / "parts" / "full_canvas" / "080_face_features.png").convert("RGBA")
    src_arr = np.array(source)
    feat_arr = np.array(features)
    out_arr = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)

    x1, y1, x2, y2 = crop_box
    crop_rgb = src_arr[y1:y2, x1:x2, :3].astype(np.float32)
    h, w = crop_rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    ellipse = (((xx - w * 0.5) / (w * 0.48)) ** 2 + ((yy - h * 0.56) / (h * 0.48)) ** 2) <= 1.0

    border = np.zeros((h, w), dtype=bool)
    border[:4, :] = True
    border[-4:, :] = True
    border[:, :4] = True
    border[:, -4:] = True
    skin = np.median(crop_rgb[border].reshape(-1, 3), axis=0)
    distance = np.sqrt(((crop_rgb - skin) ** 2).sum(axis=2))
    mean = crop_rgb.mean(axis=2)
    red_iris = (crop_rgb[..., 0] > 95) & (crop_rgb[..., 0] > crop_rgb[..., 1] * 1.12) & (crop_rgb[..., 0] > crop_rgb[..., 2] * 0.9)
    sclera = (mean > 135) & (distance > 18)
    base_eye = ellipse & (red_iris | sclera)
    base_alpha = Image.fromarray((base_eye.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(9))
    near_eye = np.array(base_alpha) > 0
    dark_lash = (mean < 105) & (yy > h * 0.32) & (yy < h * 0.88) & near_eye
    computed = ellipse & (base_eye | dark_lash)
    if name.endswith("_left"):
        computed &= xx > w * 0.16
    elif name.endswith("_right"):
        computed &= xx < w * 0.94

    alpha = computed.astype(np.uint8) * 255
    alpha_img = Image.fromarray(alpha, "L").filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.45))
    alpha = np.array(alpha_img)

    out_arr[y1:y2, x1:x2, :3] = src_arr[y1:y2, x1:x2, :3]
    out_arr[y1:y2, x1:x2, 3] = alpha
    image = Image.fromarray(out_arr, "RGBA")
    bbox = bbox_from_alpha(image)
    out_name = f"gpt_{name}_candidate_05_clean_source_guided_alpha.png"
    image.save(ALPHA_DIR / out_name)
    return f"alpha/{out_name}", bbox


def fit_candidate_to_target(
    name: str,
    source_name: str,
    target_box: tuple[int, int, int, int],
    candidate_label: str,
) -> tuple[str, list[int], dict]:
    source = Image.open(ALPHA_DIR / source_name).convert("RGBA")
    bbox = bbox_from_alpha(source)
    if bbox == [0, 0, 0, 0]:
        raise ValueError(f"Cannot fit fully transparent candidate: {source_name}")
    crop = source.crop(tuple(bbox))

    x1, y1, x2, y2 = target_box
    target_w = x2 - x1
    target_h = y2 - y1
    if target_w <= 0 or target_h <= 0:
        raise ValueError(f"Invalid target box for {name}: {target_box}")
    scale = min(target_w / crop.width, target_h / crop.height)
    size = (max(1, round(crop.width * scale)), max(1, round(crop.height * scale)))
    fitted = crop.resize(size, Image.Resampling.LANCZOS)

    out = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    left = round(x1 + (target_w - fitted.width) / 2)
    top = round(y1 + (target_h - fitted.height) / 2)
    out.alpha_composite(fitted, (left, top))

    out_name = f"gpt_{name}_{candidate_label}_auto_fit_alpha.png"
    out.save(ALPHA_DIR / out_name)
    fitted_bbox = bbox_from_alpha(out)
    fit_report = {
        "source_candidate": f"alpha/{source_name}",
        "candidate_alpha_bbox": bbox,
        "target_box": list(target_box),
        "fitted_bbox": fitted_bbox,
        "fit_scale": round(float(scale), 6),
        "fit_left": int(left),
        "fit_top": int(top),
    }
    return f"alpha/{out_name}", fitted_bbox, fit_report


def fit_existing_brow_candidate(name: str, target_box: tuple[int, int, int, int]) -> tuple[str, list[int], dict]:
    side = "left" if name.endswith("_left") else "right"
    return fit_candidate_to_target(
        name,
        f"gpt_face_brow_viewer_{side}_candidate_03_split_alpha.png",
        target_box,
        "candidate_04_clean_source_fit",
    )


def fit_existing_eye_candidate(name: str, target_box: tuple[int, int, int, int]) -> tuple[str, list[int], dict]:
    side = "left" if name.endswith("_left") else "right"
    return fit_candidate_to_target(
        name,
        f"gpt_face_eye_viewer_{side}_candidate_03_split_alpha.png",
        target_box,
        "candidate_07_clean_source_fit",
    )


def update_layer(
    placement: dict,
    name: str,
    file_name: str,
    bbox: list[int] | None = None,
    anchor_source: str | None = None,
) -> None:
    for layer in placement["layers"]:
        if layer["name"] == name:
            layer["file"] = file_name
            if bbox is not None:
                layer["source_bbox"] = bbox
            if anchor_source is not None:
                layer["anchor_source"] = anchor_source
            return
    raise KeyError(name)


def set_layer_transform(placement: dict, name: str, left: float, top: float, scale: float) -> None:
    for layer in placement["layers"]:
        if layer["name"] == name:
            layer["left"] = left
            layer["top"] = top
            layer["scale"] = scale
            return
    raise KeyError(name)


def checker(size: tuple[int, int]) -> Image.Image:
    w, h = size
    tile = 16
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            arr[y, x] = (236, 236, 236) if ((x // tile) + (y // tile)) % 2 == 0 else (198, 198, 198)
    return Image.fromarray(arr, "RGB").convert("RGBA")


def place_layer(layer: dict) -> Image.Image:
    src = Image.open(GPT_DIR / layer["file"]).convert("RGBA")
    scale = float(layer["scale"])
    resized = src.resize((max(1, round(src.width * scale)), max(1, round(src.height * scale))), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    out.alpha_composite(resized, (round(layer["left"]), round(layer["top"])))
    return out


def compose_for_preview(placement: dict, lock: dict) -> Image.Image:
    locked = lock["locked_layers"]
    layers = []
    rejected = set(lock.get("rules", {}).get("rejected_active_layers", []))
    for layer in placement["layers"]:
        if layer["name"] in rejected:
            continue
        layer = {**layer, **locked.get(layer["name"], {})}
        layers.append(layer)
    comp = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    for layer in sorted(layers, key=lambda item: (item["z"], item["name"])):
        comp.alpha_composite(place_layer(layer))
    return comp


def crop_panel(image: Image.Image, box: tuple[int, int, int, int], size: tuple[int, int]) -> Image.Image:
    return image.crop(box).resize(size, Image.Resampling.LANCZOS)


def draw_preview(before: Image.Image, after: Image.Image, output: Path) -> None:
    source = Image.open(SOURCE).convert("RGBA")
    crop = (335, 20, 705, 275)
    panel_size = (370, 255)
    panels = [
        ("source", crop_panel(source, crop, panel_size)),
        ("before", crop_panel(before, crop, panel_size)),
        ("source-guided refresh", crop_panel(after, crop, panel_size)),
        ("after/source overlay", crop_panel(Image.blend(source, after, 0.58), crop, panel_size)),
    ]
    canvas = Image.new("RGBA", (panel_size[0] * 2, panel_size[1] * 2 + 40), (255, 255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, panel) in enumerate(panels):
        x = (idx % 2) * panel_size[0]
        y = (idx // 2) * (panel_size[1] + 20)
        bg = checker(panel_size)
        bg.alpha_composite(panel)
        canvas.alpha_composite(bg, (x, y + 20))
        draw.text((x + 8, y + 4), label, fill=(20, 20, 20))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output)


def _legacy_main() -> None:
    rule_errors = validate_rules()
    if rule_errors:
        raise ValueError(f"Invalid active model rules: {rule_errors}")
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    hair_back_out = ALPHA_DIR / "gpt_hair_back_candidate_04_source_tone_alpha.png"
    hair_back_final_out = ALPHA_DIR / "gpt_hair_back_candidate_09_source_crown_patch_alpha.png"
    hair_front_out = ALPHA_DIR / "gpt_hair_front_candidate_05_source_tone_alpha.png"
    hair_front_final_out = ALPHA_DIR / "gpt_hair_front_candidate_06_transition_blend_alpha.png"
    head_base_out = ALPHA_DIR / "gpt_head_face_base_candidate_04_source_tone_alpha.png"

    shutil.copy2(ALPHA_DIR / "gpt_head_face_base_candidate_03_alpha.png", head_base_out)

    stats = {
        "hair_back": match_rgb_stats(
            ALPHA_DIR / "gpt_hair_back_candidate_03_alpha.png",
            ROOT / "outputs" / "generated" / "chisa" / "parts_rigging_color_preserved" / "full_canvas" / "010_hair_back.png",
            hair_back_out,
            strength=0.78,
        ),
        "hair_front": match_rgb_stats(
            ALPHA_DIR / "gpt_hair_front_candidate_04_alpha.png",
            ROOT / "outputs" / "generated" / "chisa" / "parts_rigging_color_preserved" / "full_canvas" / "070_hair_front.png",
            hair_front_out,
            strength=0.88,
        ),
        "head_face_base": {"changed": False, "reason": "kept original face base to avoid skin/neck color damage"},
    }
    target_highlight = source_head_highlight_mean()
    stats["hair_back_highlights"] = align_hair_highlights(hair_back_out, hair_back_out, target_highlight, strength=0.82)
    stats["hair_front_highlights"] = align_hair_highlights(hair_front_out, hair_front_out, target_highlight, strength=0.55)

    feature_files: dict[str, dict] = {}
    for layer_name, box in FACE_TARGET_BOXES.items():
        if layer_name.startswith("face_brow_"):
            file_name, bbox, fit_report = fit_existing_brow_candidate(layer_name, box)
        elif layer_name.startswith("face_eye_"):
            file_name, bbox, fit_report = fit_existing_eye_candidate(layer_name, box)
        elif layer_name == "face_nose":
            file_name, bbox = isolate_source_detail_by_contrast(layer_name, box)
            fit_report = {"target_box": list(box), "fitted_bbox": bbox, "fit_mode": "source_detail_direct"}
        elif layer_name == "face_mouth":
            file_name, bbox = isolate_source_mouth_by_contrast(layer_name, box)
            fit_report = {"target_box": list(box), "fitted_bbox": bbox, "fit_mode": "source_mouth_contrast_direct"}
        else:
            file_name, bbox = isolate_source_feature(layer_name, box)
            fit_report = {"target_box": list(box), "fitted_bbox": bbox, "fit_mode": "source_feature_direct"}
        feature_files[layer_name] = {"file": file_name, "source_bbox": bbox, "box": list(box), "fit": fit_report}

    placement = read_json(PLACEMENT_PATH)
    lock = read_json(LOCK_PATH)
    before = compose_for_preview(placement, lock)

    stats["hair_back_source_crown"] = build_source_crown_hair_back(hair_back_out, placement, hair_back_final_out)
    stats["hair_front_transition_blend"] = build_front_hair_transition_part(
        hair_front_out,
        hair_back_final_out,
        placement,
        hair_front_final_out,
    )

    update_layer(
        placement,
        "hair_back",
        "alpha/gpt_hair_back_candidate_09_source_crown_patch_alpha.png",
        stats["hair_back_source_crown"]["source_bbox"],
        "source_crown_plus_generated_back_mass",
    )
    set_layer_transform(placement, "hair_back", 0, 0, 1)
    update_layer(
        placement,
        "head_face_base",
        "alpha/gpt_head_face_base_candidate_04_source_tone_alpha.png",
        anchor_source="orthodox_jaw_first_alignment",
    )
    update_layer(
        placement,
        "hair_front",
        "alpha/gpt_hair_front_candidate_06_transition_blend_alpha.png",
        stats["hair_front_transition_blend"]["source_bbox"],
        "front_back_transition_blend",
    )
    set_layer_transform(placement, "hair_front", 0, 0, 1)
    for name, info in feature_files.items():
        update_layer(
            placement,
            name,
            info["file"],
            info["source_bbox"],
            "manual_source_guide_target_box",
        )
        set_layer_transform(placement, name, 0, 0, 1)

    for layer in placement["layers"]:
        layer["z"] = PLACEMENT_LAYER_Z[layer["name"]]
        if layer["name"] in FULL_CANVAS_ACTIVE_LAYERS:
            expected = (0.0, 0.0, 1.0)
            actual = (float(layer["left"]), float(layer["top"]), float(layer["scale"]))
            if actual != expected:
                raise ValueError(f"{layer['name']} full-canvas transform must be {expected}, got {actual}")

    placement["version"] = "chisa_gpt_parts_layout_v8_canonical_source_guided_parts"
    placement["rig_rules_version"] = RIG_RULES_VERSION
    placement["source_rules_version"] = SOURCE_RULES_VERSION
    placement["rule"] = (
        "Reviewed manual source guides define face targets. Detector output is diagnostic only. "
        "Full-canvas face and hair parts use canonical identity transforms, and front hair renders over face features."
    )

    rejected_layers = lock.get("rules", {}).get("rejected_active_layers", [])
    lock["version"] = "chisa_placement_lock_v3_manual_jaw_only"
    lock["previous_version"] = "chisa_user_manual_face_alignment_v2_jaw_first_source_guided_parts"
    lock["updated_at"] = "2026-07-10"
    lock["placement_mode"] = "manual_jaw_lock_with_canonical_source_guided_parts"
    lock["rig_rules_version"] = RIG_RULES_VERSION
    lock["source_rules_version"] = SOURCE_RULES_VERSION
    lock["source_guides"] = {
        "source_head": SOURCE_HEAD_GUIDE,
        "source_face": SOURCE_FACE_GUIDE,
        "feature_target_boxes": {name: list(box) for name, box in FACE_TARGET_BOXES.items()},
    }
    lock["rules"] = {
        "placement_authority": "reviewed_manual_source_guide",
        "detector_role": "diagnostic_only",
        "face_part_policy": "independent_source_guided_parts_never_detector_crop",
        "side_hair_promotion": "manual_review_required",
        "full_canvas_transform": {"left": 0, "top": 0, "scale": 1},
        "layer_order_policy": "face_base_then_features_then_front_hair_then_accessories",
        "rejected_active_layers": rejected_layers,
        "reason": "The jaw/base transform is the only manual transform lock. Generated full-canvas hair and face parts carry canonical placement in chisa_layer_placement.json.",
    }
    lock["locked_layers"] = {
        "head_face_base": {
            "left": 412.455438,
            "top": 39.948944,
            "scale": 0.201852,
            "anchor_source": "orthodox_jaw_first_alignment",
        }
    }

    after = compose_for_preview(placement, lock)
    draw_preview(before, after, PREVIEW_DIR / "chisa_source_guided_part_refresh_preview.png")

    write_json(PLACEMENT_PATH, placement)
    write_json(LOCK_PATH, lock)
    report = {
        "version": "chisa_source_guided_part_refresh_v2",
        "rig_rules_version": RIG_RULES_VERSION,
        "source_rules_version": SOURCE_RULES_VERSION,
        "hair_stats": stats,
        "feature_files": feature_files,
        "preview": "outputs/generated/chisa/anime_face_detector/chisa_source_guided_part_refresh_preview.png",
        "placement_rule": "Face parts are fitted to reviewed manual source target boxes and written as full-canvas identity-transform layers. Only the jaw-aligned head base keeps a manual transform lock.",
        "updated": [
            "outputs/generated/chisa/gpt_image_parts/chisa_layer_placement.json",
            "outputs/generated/chisa/gpt_image_parts/USER_LOCKED_PLACEMENT.json",
        ],
    }
    write_json(PREVIEW_DIR / "chisa_source_guided_part_refresh_report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main() -> None:
    """Refresh only the currently approved face anchors and accessory-clean hair."""
    from apply_chisa_original_face_alignment import main as apply_original_face_alignment
    from refine_chisa_head_face_base import main as refine_head_face_base
    from refresh_chisa_hair_back_accessory_clean import main as refresh_accessory_clean_hair

    apply_original_face_alignment()
    refresh_accessory_clean_hair()
    refine_head_face_base()
    print(
        json.dumps(
            {
                "version": "chisa_safe_source_guided_refresh_v2",
                "ok": True,
                "stages": [
                    "apply_chisa_original_face_alignment",
                    "refresh_chisa_hair_back_accessory_clean",
                    "refine_chisa_head_face_base",
                ],
                "preserved": [
                    "generated front hair",
                    "fixed crown connector",
                    "manual head transform",
                    "source-calibrated jaw and skin tone",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
