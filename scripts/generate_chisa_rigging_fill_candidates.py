from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
CONSTRUCTION = ROOT / "outputs" / "generated" / "chisa" / "chisa_body_construction_from_user_joints.json"
SEPARATION_SCRIPT = ROOT / "scripts" / "separate_chisa_parts_from_user_joints.py"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
BASE_PART_DIR = OUT_DIR / "parts" / "full_canvas"
RIG_DIR = OUT_DIR / "parts_rigging_candidates"
RIG_FULL_DIR = RIG_DIR / "full_canvas"
RIG_CROP_DIR = RIG_DIR / "cropped"
RIG_FILL_MASK_DIR = RIG_DIR / "fill_masks"
PREVIEW_DIR = OUT_DIR / "previews"


spec = importlib.util.spec_from_file_location("chisa_visible_separation", SEPARATION_SCRIPT)
visible = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules["chisa_visible_separation"] = visible
spec.loader.exec_module(visible)


@dataclass(frozen=True)
class FillSpec:
    name: str
    layer_order: int
    strategy: str
    note: str


FILL_SPECS = [
    FillSpec("hair_back", 10, "expanded silhouette + nearest visible hair fill", "fills the center/under-body back-hair mass as a candidate"),
    FillSpec("body_lower", 20, "visible source only", "kept mostly visible because hidden lower body is not needed for this pose yet"),
    FillSpec("leg_right", 22, "visible source + minor edge closure", "keeps the user-anchored leg intact"),
    FillSpec("leg_left", 23, "visible source + minor edge closure", "keeps the user-anchored leg intact"),
    FillSpec("skirt_pelvis", 24, "expanded skirt shell + nearest uniform fill", "fills small occluded skirt gaps under torso/arms"),
    FillSpec("body_upper", 30, "expanded torso shell + nearest uniform/skin fill", "fills torso behind tie, hair, and sleeve overlaps"),
    FillSpec("arm_right", 40, "expanded arm capsule + nearest sleeve/skin fill", "candidate sleeve/hand area for rotation overlap"),
    FillSpec("arm_left", 41, "expanded arm capsule + nearest sleeve/skin fill", "candidate sleeve/hand area for rotation overlap"),
    FillSpec("head_face_base", 50, "head ellipse + median skin fill", "fills bald head/face base hidden by bangs"),
    FillSpec("hair_side_right", 60, "visible source only", "side hair already has usable visible extent"),
    FillSpec("hair_side_left", 61, "visible source only", "side hair already has usable visible extent"),
    FillSpec("hair_front", 70, "visible source only", "front bangs stay source-visible"),
    FillSpec("face_features", 80, "visible source only", "feature positions are not synthesized"),
    FillSpec("accessory_necktie", 85, "visible source only", "accessory is kept source-visible"),
    FillSpec("accessory_hair_ribbon", 90, "visible source only", "accessory is kept source-visible"),
]


def load_font(size: int) -> ImageFont.ImageFont:
    for path in ["C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT = load_font(26)
FONT_SMALL = load_font(17)
FONT_TINY = load_font(13)


def ensure_dirs() -> None:
    for path in [RIG_FULL_DIR, RIG_CROP_DIR, RIG_FILL_MASK_DIR, PREVIEW_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def mask_from_part(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGBA").getchannel("A"))


def ellipse(size: tuple[int, int], center: tuple[int, int], rx: int, ry: int) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), dtype=np.uint8)
    cv2.ellipse(mask, center, (rx, ry), 0, 0, 360, 255, -1)
    return mask


def polygon(size: tuple[int, int], points: list[tuple[int, int]]) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), dtype=np.uint8)
    cv2.fillPoly(mask, [np.array(points, dtype=np.int32)], 255)
    return mask


def dilate(mask: np.ndarray, amount: int) -> np.ndarray:
    if amount <= 0:
        return mask.copy()
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (amount * 2 + 1, amount * 2 + 1))
    return cv2.dilate(mask, kernel)


def close(mask: np.ndarray, amount: int) -> np.ndarray:
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (amount * 2 + 1, amount * 2 + 1))
    return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, kernel)


def smooth_alpha(mask: np.ndarray) -> np.ndarray:
    alpha = cv2.GaussianBlur(mask.astype(np.uint8), (5, 5), 0)
    alpha[mask >= 250] = 255
    return alpha


def nearest_fill(rgb: np.ndarray, known_alpha: np.ndarray, target_mask: np.ndarray, fallback: tuple[int, int, int]) -> np.ndarray:
    known = (known_alpha > 8) & (target_mask > 0)
    if int(known.sum()) < 8:
        out = np.zeros_like(rgb)
        out[target_mask > 0] = fallback
        return out
    _, indices = ndimage.distance_transform_edt(~known, return_indices=True)
    filled = rgb[indices[0], indices[1]]
    filled[target_mask == 0] = 0
    return filled.astype(np.uint8)


def median_color(rgb: np.ndarray, alpha: np.ndarray, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    pixels = rgb[alpha > 8]
    if len(pixels) == 0:
        return fallback
    med = np.median(pixels, axis=0)
    return tuple(int(v) for v in med)


def apply_candidate_fill(
    source_rgb: np.ndarray,
    part_rgba: np.ndarray,
    target_mask: np.ndarray,
    fallback: tuple[int, int, int],
    flat_color: bool = False,
) -> tuple[Image.Image, np.ndarray]:
    visible_alpha = part_rgba[:, :, 3]
    fill_mask = ((target_mask > 0) & (visible_alpha <= 8)).astype(np.uint8) * 255
    if flat_color:
        filled_rgb = np.zeros_like(source_rgb)
        filled_rgb[target_mask > 0] = fallback
    else:
        filled_rgb = nearest_fill(source_rgb, visible_alpha, target_mask, fallback)

    out_rgb = part_rgba[:, :, :3].copy()
    out_alpha = np.maximum(visible_alpha, smooth_alpha(target_mask))
    unknown = fill_mask > 0
    out_rgb[unknown] = filled_rgb[unknown]
    out = np.dstack([out_rgb, out_alpha]).astype(np.uint8)
    out[target_mask == 0, 3] = 0
    return Image.fromarray(out, "RGBA"), fill_mask


def part_path(layer_order: int, name: str) -> Path:
    return BASE_PART_DIR / f"{layer_order:03d}_{name}.png"


def build_target_masks(size: tuple[int, int], construction: dict, base_masks: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    shapes = construction["construction_shapes"]
    head = shapes["head"]
    h, w = size[1], size[0]
    yy, xx = np.indices((h, w))

    head_target = ellipse(size, tuple(head["center"]), head["rx"] + 6, head["ry"] + 8)
    neck_target = visible.combine_shape_masks(size, shapes, ["neck"])
    head_face_base = np.maximum(head_target, dilate(neck_target, 4))

    ribcage = visible.combine_shape_masks(size, shapes, ["ribcage", "abdomen"])
    upper_extra = polygon(size, [(392, 258), (632, 258), (642, 596), (382, 596)])
    body_upper = close(np.maximum(dilate(ribcage, 24), upper_extra), 5)

    pelvis = visible.combine_shape_masks(size, shapes, ["pelvis"])
    skirt_shell = polygon(size, [(345, 505), (680, 505), (700, 735), (608, 780), (418, 778), (320, 735)])
    skirt_pelvis = close(np.maximum(dilate(pelvis, 58), skirt_shell), 8)

    hair_visible = np.maximum.reduce(
        [
            base_masks["hair_back"],
            base_masks["hair_side_right"],
            base_masks["hair_side_left"],
            base_masks["hair_front"],
        ]
    )
    hair_silhouette = close(dilate(hair_visible, 5), 6)
    center_back = polygon(size, [(386, 130), (638, 130), (638, 690), (590, 745), (434, 745), (386, 690)])
    center_back[((xx > 410) & (xx < 615) & (yy > 190) & (yy < 535))] = 255
    hair_back = close(np.maximum(hair_silhouette, center_back), 8)

    arm_right_geom = visible.combine_shape_masks(size, shapes, ["upper_arm_right", "forearm_right"])
    arm_left_geom = visible.combine_shape_masks(size, shapes, ["upper_arm_left", "forearm_left"])
    arm_right = close(np.maximum(base_masks["arm_right"], dilate(arm_right_geom, 20)), 4)
    arm_left = close(np.maximum(base_masks["arm_left"], dilate(arm_left_geom, 20)), 4)

    leg_right = close(dilate(base_masks["leg_right"], 3), 2)
    leg_left = close(dilate(base_masks["leg_left"], 3), 2)
    body_lower = close(dilate(base_masks["body_lower"], 4), 2)

    targets = {name: mask.copy() for name, mask in base_masks.items()}
    targets.update(
        {
            "hair_back": hair_back,
            "body_lower": body_lower,
            "leg_right": leg_right,
            "leg_left": leg_left,
            "skirt_pelvis": skirt_pelvis,
            "body_upper": body_upper,
            "arm_right": arm_right,
            "arm_left": arm_left,
            "head_face_base": head_face_base,
        }
    )
    source_silhouette = np.maximum.reduce(list(base_masks.values())) > 0
    for name in targets:
        targets[name] = np.where(source_silhouette, targets[name], 0).astype(np.uint8)
    return targets


def save_rgba(image: Image.Image, full_path: Path, crop_path: Path) -> list[int] | None:
    image.save(full_path)
    bbox = image.getbbox()
    if bbox:
        image.crop(bbox).save(crop_path)
        return list(bbox)
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(crop_path)
    return None


def contact_sheet(paths: list[Path], out: Path, title: str, mask_mode: bool = False) -> None:
    cell_w, cell_h = 292, 360
    margin = 24
    cols = 5
    rows = int(np.ceil(len(paths) / cols))
    canvas = Image.new("RGB", (margin * 2 + cols * cell_w, 78 + rows * cell_h), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 22), title, font=FONT, fill=(20, 30, 45))
    for idx, path in enumerate(paths):
        col = idx % cols
        row = idx // cols
        x = margin + col * cell_w
        y = 78 + row * cell_h
        tile = Image.new("RGBA", (cell_w - 18, cell_h - 54), (20, 23, 30, 255) if mask_mode else (255, 255, 255, 255))
        img = Image.open(path).convert("RGBA")
        if mask_mode:
            gray = Image.open(path).convert("L")
            img = Image.merge("RGBA", (gray, gray, gray, Image.new("L", gray.size, 255)))
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        img.thumbnail((cell_w - 38, cell_h - 78), Image.Resampling.LANCZOS)
        tile.alpha_composite(img, ((tile.width - img.width) // 2, (tile.height - img.height) // 2))
        canvas.paste(tile.convert("RGB"), (x, y))
        draw.rectangle((x, y, x + cell_w - 18, y + cell_h - 54), outline=(205, 212, 222), width=2)
        label = path.stem
        if label[:3].isdigit():
            label = label[4:]
        draw.text((x + 8, y + cell_h - 44), label[:30], font=FONT_TINY, fill=(35, 45, 60))
    canvas.save(out)


def compose_candidate(clip_to_visible_source: bool = False) -> Image.Image:
    canvas = Image.new("RGBA", Image.open(SOURCE).size, (255, 255, 255, 255))
    for fill_spec in sorted(FILL_SPECS, key=lambda item: item.layer_order):
        part = Image.open(RIG_FULL_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}.png").convert("RGBA")
        if clip_to_visible_source:
            visible_alpha = Image.open(part_path(fill_spec.layer_order, fill_spec.name)).convert("RGBA").getchannel("A")
            rgba = np.array(part)
            rgba[:, :, 3] = np.minimum(rgba[:, :, 3], np.array(visible_alpha))
            part = Image.fromarray(rgba, "RGBA")
        canvas.alpha_composite(part)
    return canvas


def draw_fill_overlay(source: Image.Image, fill_masks: dict[str, np.ndarray], out: Path) -> None:
    canvas = source.convert("RGBA")
    overlay = Image.new("RGBA", source.size, (0, 0, 0, 0))
    colors = [
        (255, 64, 64, 120),
        (64, 160, 255, 120),
        (255, 180, 32, 125),
        (80, 210, 120, 120),
        (180, 100, 255, 120),
    ]
    for idx, fill_spec in enumerate(FILL_SPECS):
        mask = fill_masks[fill_spec.name]
        if int((mask > 0).sum()) == 0:
            continue
        color = colors[idx % len(colors)]
        layer = Image.new("RGBA", source.size, color)
        layer.putalpha(Image.fromarray((mask > 0).astype(np.uint8) * color[3]))
        overlay.alpha_composite(layer)
    canvas.alpha_composite(overlay)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((18, 18, 620, 64), fill=(255, 255, 255, 235), outline=(25, 90, 220), width=2)
    draw.text((30, 27), "14 Hidden Fill Areas Over Source", font=FONT_SMALL, fill=(20, 30, 45))
    canvas.convert("RGB").save(out)


def draw_candidate_validation(source: Image.Image, composed: Image.Image, out: Path) -> dict:
    src = np.array(source.convert("RGB"))
    comp = np.array(composed.convert("RGB"))
    diff = np.abs(src.astype(np.int16) - comp.astype(np.int16)).astype(np.uint8)
    diff_img = Image.fromarray(np.clip(diff * 5, 0, 255).astype(np.uint8))
    fg_alpha = visible.foreground_alpha(src)
    fg = fg_alpha > 8
    mae = float(np.mean(np.abs(src[fg].astype(np.float32) - comp[fg].astype(np.float32)))) if np.any(fg) else 0.0

    canvas = Image.new("RGB", (1500, 900), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "17 Source-Pose Clipped Candidate Check", font=FONT, fill=(20, 30, 45))
    for idx, (label, panel) in enumerate([("source", source.convert("RGB")), ("source-pose clipped", composed.convert("RGB")), ("difference x5", diff_img)]):
        thumb = panel.copy()
        thumb.thumbnail((440, 760), Image.Resampling.LANCZOS)
        x = 28 + idx * 488
        y = 86
        canvas.paste(thumb, (x + (440 - thumb.width) // 2, y))
        draw.rectangle((x, y, x + 440, y + 760), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 770), label, font=FONT_SMALL, fill=(35, 45, 60))
    draw.text((1030, 828), f"foreground MAE: {mae:.3f}", font=FONT_SMALL, fill=(35, 45, 60))
    canvas.save(out)
    return {"foreground_mae": round(mae, 6)}


def main() -> None:
    ensure_dirs()
    source = Image.open(SOURCE).convert("RGB")
    source_rgb = np.array(source)
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))
    base_rgba = {
        fill_spec.name: np.array(Image.open(part_path(fill_spec.layer_order, fill_spec.name)).convert("RGBA"))
        for fill_spec in FILL_SPECS
    }
    base_masks = {name: rgba[:, :, 3] for name, rgba in base_rgba.items()}
    target_masks = build_target_masks(source.size, construction, base_masks)

    fill_masks: dict[str, np.ndarray] = {}
    metadata: dict[str, dict] = {}
    for fill_spec in FILL_SPECS:
        part = base_rgba[fill_spec.name]
        visible_alpha = part[:, :, 3]
        fallback = median_color(source_rgb, visible_alpha, (40, 42, 50))
        flat = int(((target_masks[fill_spec.name] > 0) & (visible_alpha <= 8)).sum()) > 0
        if fill_spec.name == "head_face_base":
            fallback = median_color(source_rgb, visible_alpha, (245, 205, 190))
        elif "hair" in fill_spec.name:
            fallback = median_color(source_rgb, visible_alpha, (30, 32, 38))
        elif "necktie" in fill_spec.name or "ribbon" in fill_spec.name:
            fallback = median_color(source_rgb, visible_alpha, (150, 24, 30))

        image, fill_mask = apply_candidate_fill(source_rgb, part, target_masks[fill_spec.name], fallback, flat_color=flat)
        full_path = RIG_FULL_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}.png"
        crop_path = RIG_CROP_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}.png"
        fill_path = RIG_FILL_MASK_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}_fill_mask.png"
        bbox = save_rgba(image, full_path, crop_path)
        Image.fromarray(fill_mask).save(fill_path)
        fill_masks[fill_spec.name] = fill_mask
        metadata[fill_spec.name] = {
            "layer_order": fill_spec.layer_order,
            "bbox": bbox,
            "visible_pixels": int((visible_alpha > 8).sum()),
            "target_pixels": int((target_masks[fill_spec.name] > 0).sum()),
            "filled_pixels": int((fill_mask > 0).sum()),
            "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
            "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
            "fill_mask": str(fill_path.relative_to(ROOT)).replace("\\", "/"),
            "strategy": fill_spec.strategy,
            "note": fill_spec.note,
        }

    full_paths = [RIG_FULL_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}.png" for fill_spec in FILL_SPECS]
    fill_paths = [RIG_FILL_MASK_DIR / f"{fill_spec.layer_order:03d}_{fill_spec.name}_fill_mask.png" for fill_spec in FILL_SPECS]
    draw_fill_overlay(source, fill_masks, PREVIEW_DIR / "14_hidden_fill_areas_overlay.png")
    contact_sheet(fill_paths, PREVIEW_DIR / "15_hidden_fill_masks_contact_sheet.png", "15 Hidden Fill Masks", mask_mode=True)
    contact_sheet(full_paths, PREVIEW_DIR / "16_rigging_candidate_parts_contact_sheet.png", "16 Rigging Candidate Parts", mask_mode=False)
    raw_composed = compose_candidate(clip_to_visible_source=False)
    raw_composite_path = OUT_DIR / "chisa_rigging_candidate_raw_composite.png"
    raw_composed.save(raw_composite_path)
    composed = compose_candidate(clip_to_visible_source=True)
    composite_path = OUT_DIR / "chisa_rigging_candidate_source_pose_composite.png"
    composed.save(composite_path)
    validation_metrics = draw_candidate_validation(source, composed, PREVIEW_DIR / "17_rigging_candidate_composite_check.png")

    manifest = {
        "version": "chisa_rigging_fill_candidate_manifest_v1",
        "status": "candidate_hidden_fill_generated",
        "accepted_as_final_live2d_parts": False,
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "basis": "Original A-pose source, user-provided joint construction, and visible separated parts. Hidden areas are candidate fills and are marked separately.",
        "parts": metadata,
        "source_pose_composite": str(composite_path.relative_to(ROOT)).replace("\\", "/"),
        "raw_unclipped_composite": str(raw_composite_path.relative_to(ROOT)).replace("\\", "/"),
        "previews": {
            "hidden_fill_overlay": "outputs/generated/chisa/previews/14_hidden_fill_areas_overlay.png",
            "hidden_fill_masks": "outputs/generated/chisa/previews/15_hidden_fill_masks_contact_sheet.png",
            "rigging_candidate_parts": "outputs/generated/chisa/previews/16_rigging_candidate_parts_contact_sheet.png",
            "composite_check": "outputs/generated/chisa/previews/17_rigging_candidate_composite_check.png",
        },
        "validation": validation_metrics,
        "notes": [
            "Candidate fill pixels are separated in fill_masks for manual review.",
            "Face features and accessories are not synthesized beyond visible source pixels.",
            "This output is a rigging candidate, not an accepted final Cubism-ready PSD.",
        ],
    }
    (OUT_DIR / "chisa_rigging_fill_candidate_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
