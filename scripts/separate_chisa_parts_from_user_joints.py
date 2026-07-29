from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.metrics import structural_similarity


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
CONSTRUCTION = ROOT / "outputs" / "generated" / "chisa" / "chisa_body_construction_from_user_joints.json"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
PART_DIR = OUT_DIR / "parts"
FULL_DIR = PART_DIR / "full_canvas"
CROP_DIR = PART_DIR / "cropped"
MASK_DIR = PART_DIR / "masks"
PREVIEW_DIR = OUT_DIR / "previews"


@dataclass(frozen=True)
class PartSpec:
    name: str
    layer_order: int
    source: str
    note: str


PARTS = [
    PartSpec("hair_back", 10, "source foreground + hair color/position mask", "back and outer visible hair strands"),
    PartSpec("body_lower", 20, "user joint body construction", "skirt, legs, socks, and shoes as one lower-body base"),
    PartSpec("leg_right", 22, "user right hip/knee/ankle anchors", "character-right visible leg; appears viewer-left"),
    PartSpec("leg_left", 23, "user left hip/knee/ankle anchors", "character-left visible leg; appears viewer-right"),
    PartSpec("skirt_pelvis", 24, "user pelvis construction + dark uniform pixels", "skirt and pelvis garment shell"),
    PartSpec("body_upper", 30, "user shoulder/neck/hip anchors", "torso uniform base without separate necktie"),
    PartSpec("arm_right", 40, "user right shoulder/elbow/wrist anchors", "character-right arm; appears viewer-left"),
    PartSpec("arm_left", 41, "user left shoulder/elbow/wrist anchors", "character-left arm; appears viewer-right"),
    PartSpec("head_face_base", 50, "source skin mask near head/neck", "face and neck base without facial features"),
    PartSpec("hair_side_right", 60, "omitted for this source", "empty compatibility slot; source has no independent character-right side-hair part"),
    PartSpec("hair_side_left", 61, "omitted for this source", "empty compatibility slot; source has no independent character-left side-hair part"),
    PartSpec("hair_front", 70, "source foreground + head hair mask", "front bangs and top visible hair"),
    PartSpec("face_features", 80, "source face feature color/position mask", "eyes, brows, nose, and mouth marks"),
    PartSpec("accessory_necktie", 85, "source red mask near chest", "red sailor tie and front ribbon"),
    PartSpec("accessory_hair_ribbon", 90, "source red mask near hair", "red hair ribbon and trailing strands"),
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
    for path in [FULL_DIR, CROP_DIR, MASK_DIR, PREVIEW_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def polygon_mask(size: tuple[int, int], points: list[list[int]]) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), dtype=np.uint8)
    cv2.fillPoly(mask, [np.array(points, dtype=np.int32)], 255)
    return mask


def ellipse_mask(size: tuple[int, int], center: list[int], rx: int, ry: int) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), dtype=np.uint8)
    x, y = center
    cv2.ellipse(mask, (int(x), int(y)), (int(rx), int(ry)), 0, 0, 360, 255, -1)
    return mask


def shape_mask(size: tuple[int, int], shape: dict) -> np.ndarray:
    if shape["type"] == "ellipse":
        return ellipse_mask(size, shape["center"], shape["rx"], shape["ry"])
    return polygon_mask(size, shape["points"])


def combine_shape_masks(size: tuple[int, int], shapes: dict, names: list[str]) -> np.ndarray:
    result = np.zeros((size[1], size[0]), dtype=np.uint8)
    for name in names:
        result = np.maximum(result, shape_mask(size, shapes[name]))
    return result


def dilate(mask: np.ndarray, amount: int) -> np.ndarray:
    if amount <= 0:
        return mask.copy()
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (amount * 2 + 1, amount * 2 + 1))
    return cv2.dilate(mask, kernel)


def clean(mask: np.ndarray, min_area: int = 80, close: int = 2, open_: int = 0) -> np.ndarray:
    out = mask.astype(np.uint8)
    if close:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (close * 2 + 1, close * 2 + 1))
        out = cv2.morphologyEx(out, cv2.MORPH_CLOSE, kernel)
    if open_:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (open_ * 2 + 1, open_ * 2 + 1))
        out = cv2.morphologyEx(out, cv2.MORPH_OPEN, kernel)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((out > 0).astype(np.uint8), 8)
    keep = np.zeros_like(out)
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] >= min_area:
            keep[labels == label] = 255
    return keep


def filter_components(mask: np.ndarray, keep_rule) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    keep = np.zeros_like(mask, dtype=np.uint8)
    for label in range(1, count):
        x = int(stats[label, cv2.CC_STAT_LEFT])
        y = int(stats[label, cv2.CC_STAT_TOP])
        width = int(stats[label, cv2.CC_STAT_WIDTH])
        height = int(stats[label, cv2.CC_STAT_HEIGHT])
        area = int(stats[label, cv2.CC_STAT_AREA])
        if keep_rule(x, y, width, height, area):
            keep[labels == label] = 255
    return keep


def rect_mask(size: tuple[int, int], x0: int, y0: int, x1: int, y1: int) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), dtype=np.uint8)
    mask[max(y0, 0) : min(y1, size[1]), max(x0, 0) : min(x1, size[0])] = 255
    return mask


def foreground_alpha(rgb: np.ndarray) -> np.ndarray:
    dist = np.linalg.norm(255 - rgb.astype(np.float32), axis=2)
    alpha = np.clip((dist - 7.0) * 16.0, 0, 255).astype(np.uint8)
    near_white = np.all(rgb > 247, axis=2)
    alpha[near_white] = 0
    hard = clean((alpha > 24).astype(np.uint8) * 255, min_area=120, close=2, open_=1)
    alpha[hard == 0] = 0
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    return alpha


def bbox_from_mask(mask: np.ndarray) -> list[int] | None:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def rgba_part(rgb: np.ndarray, alpha: np.ndarray, mask: np.ndarray) -> Image.Image:
    # Bright hair highlights can be close to the white background and receive
    # a low foreground alpha. If a semantic mask explicitly keeps the pixel,
    # preserve it as visible source art instead of making it transparent.
    pure_white = np.all(rgb > 247, axis=2)
    preserved_alpha = np.where(pure_white, 0, np.maximum(alpha, 255))
    out_alpha = np.where(mask > 0, preserved_alpha, 0).astype(np.uint8)
    rgba = np.dstack([rgb, out_alpha])
    return Image.fromarray(rgba, "RGBA")


def save_part_images(rgb: np.ndarray, alpha: np.ndarray, part_masks: dict[str, np.ndarray]) -> dict[str, dict]:
    metadata: dict[str, dict] = {}
    for spec in PARTS:
        mask = part_masks[spec.name]
        image = rgba_part(rgb, alpha, mask)
        full_path = FULL_DIR / f"{spec.layer_order:03d}_{spec.name}.png"
        mask_path = MASK_DIR / f"{spec.layer_order:03d}_{spec.name}_mask.png"
        crop_path = CROP_DIR / f"{spec.layer_order:03d}_{spec.name}.png"
        image.save(full_path)
        Image.fromarray(mask).save(mask_path)
        bbox = image.getbbox()
        if bbox:
            image.crop(bbox).save(crop_path)
            pixel_count = int((mask > 0).sum())
        else:
            Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(crop_path)
            pixel_count = 0
        metadata[spec.name] = {
            "layer_order": spec.layer_order,
            "bbox": list(bbox) if bbox else None,
            "pixel_count": pixel_count,
            "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
            "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
            "mask": str(mask_path.relative_to(ROOT)).replace("\\", "/"),
            "source": spec.source,
            "note": spec.note,
        }
    return metadata


def compose_parts() -> Image.Image:
    canvas = Image.new("RGBA", Image.open(SOURCE).size, (255, 255, 255, 255))
    for spec in sorted(PARTS, key=lambda item: item.layer_order):
        part = Image.open(FULL_DIR / f"{spec.layer_order:03d}_{spec.name}.png").convert("RGBA")
        canvas.alpha_composite(part)
    return canvas


def contact_sheet(part_paths: list[Path], out: Path, title: str, show_alpha: bool) -> None:
    cell_w, cell_h = 292, 360
    margin = 24
    cols = 5
    rows = int(np.ceil(len(part_paths) / cols))
    canvas = Image.new("RGB", (margin * 2 + cols * cell_w, 78 + rows * cell_h), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 22), title, font=FONT, fill=(20, 30, 45))
    for idx, path in enumerate(part_paths):
        col = idx % cols
        row = idx // cols
        x = margin + col * cell_w
        y = 78 + row * cell_h
        if not show_alpha:
            tile = Image.new("RGBA", (cell_w - 18, cell_h - 54), (15, 18, 24, 255))
            source = Image.open(path)
            if source.mode == "RGBA":
                gray = source.getchannel("A")
            else:
                gray = source.convert("L")
            img = Image.merge("RGBA", (gray, gray, gray, Image.new("L", gray.size, 255)))
        else:
            tile = Image.new("RGBA", (cell_w - 18, cell_h - 54), (255, 255, 255, 255))
            img = Image.open(path).convert("RGBA")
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


def draw_recompose_preview(source: Image.Image, composed: Image.Image, fg_alpha: np.ndarray, out: Path) -> None:
    source_rgb = np.array(source.convert("RGB"))
    comp_rgb = np.array(composed.convert("RGB"))
    diff = np.abs(source_rgb.astype(np.int16) - comp_rgb.astype(np.int16)).astype(np.uint8)
    diff_boost = np.clip(diff * 5, 0, 255).astype(np.uint8)
    diff_img = Image.fromarray(diff_boost)

    canvas = Image.new("RGB", (1500, 900), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "12 Source vs Recomposed Separated Parts", font=FONT, fill=(20, 30, 45))
    panels = [source.convert("RGB"), composed.convert("RGB"), diff_img]
    labels = ["source", "recomposed", "difference x5"]
    for idx, panel in enumerate(panels):
        thumb = panel.copy()
        thumb.thumbnail((440, 760), Image.Resampling.LANCZOS)
        x = 28 + idx * 488
        y = 86
        canvas.paste(thumb, (x + (440 - thumb.width) // 2, y))
        draw.rectangle((x, y, x + 440, y + 760), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 770), labels[idx], font=FONT_SMALL, fill=(35, 45, 60))

    fg = fg_alpha > 8
    mae = float(np.mean(np.abs(source_rgb[fg].astype(np.float32) - comp_rgb[fg].astype(np.float32)))) if np.any(fg) else 0.0
    draw.text((1030, 828), f"foreground MAE: {mae:.3f}", font=FONT_SMALL, fill=(35, 45, 60))
    canvas.save(out)


def draw_layer_stack_preview(source: Image.Image, part_masks: dict[str, np.ndarray], out: Path) -> None:
    rgba_source = source.convert("RGBA")
    canvas = Image.new("RGB", (1400, 960), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "13 Layer Stack Preview", font=FONT, fill=(20, 30, 45))
    stack = Image.new("RGBA", source.size, (255, 255, 255, 255))
    x_positions = [28, 358, 688, 1018]
    y = 86
    snapshots = []
    for idx, spec in enumerate(sorted(PARTS, key=lambda item: item.layer_order)):
        part = rgba_part(np.array(rgba_source.convert("RGB")), np.array(rgba_source.getchannel("A")), part_masks[spec.name])
        stack.alpha_composite(part)
        if idx in [0, 4, 9, len(PARTS) - 1]:
            snapshots.append((spec.name, stack.copy()))
    for idx, (label, image) in enumerate(snapshots):
        thumb = image.convert("RGB")
        thumb.thumbnail((292, 790), Image.Resampling.LANCZOS)
        x = x_positions[idx]
        canvas.paste(thumb, (x + (292 - thumb.width) // 2, y))
        draw.rectangle((x, y, x + 292, y + 790), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 802), f"up to {label}", font=FONT_TINY, fill=(35, 45, 60))
    canvas.save(out)


def draw_hair_detail_preview(source: Image.Image, part_masks: dict[str, np.ndarray], out: Path) -> None:
    source_rgb = source.convert("RGB")
    overlay = source_rgb.convert("RGBA")
    colors = {
        "hair_back": (55, 105, 255, 118),
        "hair_side_right": (30, 210, 160, 145),
        "hair_side_left": (30, 210, 160, 145),
        "hair_front": (255, 120, 35, 150),
    }
    for name, color in colors.items():
        mask = Image.fromarray(part_masks[name]).convert("L")
        tint = Image.new("RGBA", source.size, color)
        overlay.alpha_composite(Image.composite(tint, Image.new("RGBA", source.size, (0, 0, 0, 0)), mask))

    crop = (235, 40, 805, 780)
    panels = [
        ("source crop", source_rgb.crop(crop)),
        ("hair mask overlay", overlay.convert("RGB").crop(crop)),
        ("front / side / back masks", None),
    ]
    canvas = Image.new("RGB", (1460, 820), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "14 Refined Hair Mask Detail", font=FONT, fill=(20, 30, 45))
    for idx, (label, panel) in enumerate(panels[:2]):
        thumb = panel.copy()
        thumb.thumbnail((430, 690), Image.Resampling.LANCZOS)
        x = 28 + idx * 470
        y = 86
        canvas.paste(thumb, (x + (430 - thumb.width) // 2, y))
        draw.rectangle((x, y, x + 430, y + 690), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 700), label, font=FONT_SMALL, fill=(35, 45, 60))

    mask_panel = Image.new("RGB", (430, 690), (18, 22, 30))
    mask_draw = ImageDraw.Draw(mask_panel)
    mask_names = ["hair_front", "hair_side_right", "hair_side_left", "hair_back"]
    for idx, name in enumerate(mask_names):
        mask_img = Image.fromarray(part_masks[name]).convert("L").crop(crop)
        mask_rgba = Image.new("RGBA", mask_img.size, colors.get(name, (255, 255, 255, 180)))
        tile = Image.new("RGBA", mask_img.size, (18, 22, 30, 255))
        tile.alpha_composite(Image.composite(mask_rgba, Image.new("RGBA", mask_img.size, (0, 0, 0, 0)), mask_img))
        tile.thumbnail((188, 280), Image.Resampling.LANCZOS)
        tx = 20 + (idx % 2) * 205
        ty = 22 + (idx // 2) * 330
        mask_panel.paste(tile.convert("RGB"), (tx, ty))
        mask_draw.rectangle((tx, ty, tx + 188, ty + 280), outline=(74, 86, 106), width=1)
        mask_draw.text((tx, ty + 290), name, font=FONT_TINY, fill=(218, 224, 235))

    x = 968
    y = 86
    canvas.paste(mask_panel, (x, y))
    draw.rectangle((x, y, x + 430, y + 690), outline=(205, 212, 222), width=2)
    draw.text((x + 8, y + 700), panels[2][0], font=FONT_SMALL, fill=(35, 45, 60))
    canvas.save(out)


def compute_validation(source: Image.Image, composed: Image.Image, fg_alpha: np.ndarray, part_masks: dict[str, np.ndarray]) -> dict:
    source_rgb = np.array(source.convert("RGB"))
    comp_rgb = np.array(composed.convert("RGB"))
    foreground = fg_alpha > 8
    union = np.zeros_like(fg_alpha)
    for mask in part_masks.values():
        union = np.maximum(union, mask)
    union_bool = union > 0
    fg_count = int(foreground.sum())
    union_count = int(union_bool.sum())
    recall = float((foreground & union_bool).sum() / fg_count) if fg_count else 0.0
    precision = float((foreground & union_bool).sum() / union_count) if union_count else 0.0
    fg_mae = float(np.mean(np.abs(source_rgb[foreground].astype(np.float32) - comp_rgb[foreground].astype(np.float32)))) if fg_count else 0.0

    bbox = bbox_from_mask(fg_alpha)
    ssim_value = None
    if bbox:
        x0, y0, x1, y1 = bbox
        src_crop = cv2.cvtColor(source_rgb[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
        comp_crop = cv2.cvtColor(comp_rgb[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
        ssim_value = float(structural_similarity(src_crop, comp_crop, data_range=255))

    src_vec = source_rgb[foreground].astype(np.float32).reshape(-1)
    comp_vec = comp_rgb[foreground].astype(np.float32).reshape(-1)
    ncc = None
    if src_vec.size and float(src_vec.std()) > 0.0 and float(comp_vec.std()) > 0.0:
        ncc = float(np.corrcoef(src_vec, comp_vec)[0, 1])

    return {
        "version": "chisa_visible_part_separation_validation_v1",
        "status": "visible_source_parts_generated",
        "accepted_as_final_live2d_parts": False,
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "metrics": {
            "foreground_recall": round(recall, 6),
            "foreground_precision": round(precision, 6),
            "foreground_mae": round(fg_mae, 6),
            "foreground_ssim": round(ssim_value, 6) if ssim_value is not None else None,
            "opencv_ncc": round(ncc, 6) if ncc is not None else None,
            "foreground_pixel_count": fg_count,
            "union_pixel_count": union_count,
        },
        "notes": [
            "Masks are generated from the original A-pose source and user joint coordinates.",
            "Outputs are visible-pixel source separations; occluded/hidden art is not invented.",
            "These are candidate separated parts, not accepted final Live2D redraw parts.",
        ],
    }


def build_part_masks(rgb: np.ndarray, alpha: np.ndarray, construction: dict) -> dict[str, np.ndarray]:
    h, w = alpha.shape
    size = (w, h)
    shapes = construction["construction_shapes"]
    fg = alpha > 8
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue = hsv[:, :, 0]
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    luma = (0.299 * r + 0.587 * g + 0.114 * b)
    yy, xx = np.indices((h, w))

    red = fg & (((hue < 9) | (hue > 170)) & (sat > 70) & (val > 55))
    dark = fg & (luma < 102) & (val < 150)
    skin = fg & (r > 135) & (g > 90) & (b > 75) & (r >= g) & (g >= b - 12) & (sat < 105) & (val > 135)
    navy_cloth_bias = (b > r + 8) & (b > g + 5) & (sat > 44) & (yy > 250)
    hair_tone = (
        fg
        & ~red
        & ~skin
        & (luma < 152)
        & (val < 178)
        & ((sat < 96) | (luma < 82))
        & ~navy_cloth_bias
    )
    hair_line = fg & ~red & ~skin & (luma < 86) & (val < 130)
    hair_source = (
        fg
        & ~red
        & ~skin
        & (luma < 190)
        & (val < 220)
        & ((sat < 145) | (luma < 115))
    )
    hair_base = hair_source | hair_tone | hair_line
    hair_base_near = dilate(hair_base.astype(np.uint8) * 255, 5) > 0
    pure_white = np.all(rgb > 247, axis=2)
    hair_highlight = (
        ~red
        & ~skin
        & ~pure_white
        & hair_base_near
        & (luma > 145)
        & (val > 150)
        & (sat < 95)
    )

    head_geom = dilate(combine_shape_masks(size, shapes, ["head", "neck"]), 14) > 0
    upper_geom = dilate(combine_shape_masks(size, shapes, ["ribcage", "abdomen"]), 52) > 0
    pelvis_geom = dilate(combine_shape_masks(size, shapes, ["pelvis"]), 55) > 0
    leg_left_geom = dilate(combine_shape_masks(size, shapes, ["thigh_left", "shin_left", "foot_left"]), 48) > 0
    leg_right_geom = dilate(combine_shape_masks(size, shapes, ["thigh_right", "shin_right", "foot_right"]), 48) > 0
    arm_left_geom = dilate(combine_shape_masks(size, shapes, ["upper_arm_left", "forearm_left"]), 58) > 0
    arm_right_geom = dilate(combine_shape_masks(size, shapes, ["upper_arm_right", "forearm_right"]), 58) > 0

    accessory_hair_ribbon = clean((red & (xx < 470) & (yy > 100) & (yy < 390)).astype(np.uint8) * 255, min_area=25, close=2)
    accessory_necktie = clean((red & (xx > 410) & (xx < 610) & (yy > 270) & (yy < 535)).astype(np.uint8) * 255, min_area=40, close=2)
    face_features = clean((((red | dark) & (xx > 430) & (xx < 595) & (yy > 145) & (yy < 238) & ~red).astype(np.uint8) * 255), min_area=10, close=1)

    hair_front_region = (
        ((xx > 365) & (xx < 665) & (yy > 45) & (yy < 178))
        | ((xx > 392) & (xx < 638) & (yy >= 135) & (yy < 275))
    )
    hair_front_seed = (hair_base | hair_highlight) & hair_front_region
    hair_front = clean(hair_front_seed.astype(np.uint8) * 255, min_area=12, close=1)

    hair_side_right_near_face = (xx > 350) & (xx < 438) & (yy > 135) & (yy < 318)
    hair_side_left_near_face = (xx > 586) & (xx < 674) & (yy > 135) & (yy < 318)
    hair_side_right_front_drop = (xx > 332) & (xx < 424) & (yy >= 260) & (yy < 430)
    hair_side_left_front_drop = (xx > 600) & (xx < 692) & (yy >= 260) & (yy < 430)
    hair_side_right_seed = ((hair_source | hair_highlight) & hair_side_right_near_face) | (hair_line & hair_side_right_front_drop)
    hair_side_left_seed = ((hair_source | hair_highlight) & hair_side_left_near_face) | (hair_line & hair_side_left_front_drop)
    hair_side_right = clean(hair_side_right_seed.astype(np.uint8) * 255, min_area=12, close=1)
    hair_side_left = clean(hair_side_left_seed.astype(np.uint8) * 255, min_area=12, close=1)
    side_lock_rule = (
        lambda x, y, width, height, area: area >= 12
        and width <= 160
        and height <= 470
        and (y < 330 or height >= 42)
    )
    hair_side_right = filter_components(hair_side_right, side_lock_rule)
    hair_side_left = filter_components(hair_side_left, side_lock_rule)

    hair_back_region = (
        ((yy < 345) & (xx > 320) & (xx < 710))
        | ((yy > 160) & (yy < 845) & ((xx < 430) | (xx > 594)))
        | ((yy > 235) & (yy < 815) & (((xx > 330) & (xx < 490)) | ((xx > 534) & (xx < 700))))
    )
    hair_back_seed = (hair_base | hair_highlight) & hair_back_region
    hair_back = clean(hair_back_seed.astype(np.uint8) * 255, min_area=18, close=1)
    hair_back = filter_components(
        hair_back,
        lambda x, y, width, height, area: area >= 18
        and width <= 900
        and height <= 860
        and (y < 360 or height >= 28 or width <= 36),
    )
    # Chisa's source design does not have separate side-hair locks. Keep the
    # face-adjacent hair in front/back groups and leave side slots empty for
    # downstream file compatibility.
    hair_front = np.maximum(hair_front, clean((hair_side_right | hair_side_left).astype(np.uint8), min_area=12, close=1))
    hair_back = np.maximum(hair_back, clean(((hair_side_right | hair_side_left) & (yy > 205)).astype(np.uint8), min_area=12, close=1))
    hair_side_right = np.zeros((h, w), dtype=np.uint8)
    hair_side_left = np.zeros((h, w), dtype=np.uint8)

    neck_to_body = clean(
        (
            fg
            & (xx > 448)
            & (xx < 582)
            & (yy > 214)
            & (yy < 340)
            & (skin | dark | ((luma < 185) & (val < 220)))
        ).astype(np.uint8)
        * 255,
        min_area=20,
        close=1,
    )
    head_face_base = clean((skin & head_geom & (yy < 315) & ~(neck_to_body > 0)).astype(np.uint8) * 255, min_area=50, close=2)
    arm_left = clean((fg & arm_left_geom & (xx > 565) & (yy > 270) & (yy < 710)).astype(np.uint8) * 255, min_area=120, close=3)
    arm_right = clean((fg & arm_right_geom & (xx < 465) & (yy > 270) & (yy < 710)).astype(np.uint8) * 255, min_area=120, close=3)
    body_upper = clean((fg & upper_geom & (xx > 330) & (xx < 695) & (yy > 235) & (yy < 595)).astype(np.uint8) * 255, min_area=140, close=3)
    body_upper = np.maximum(body_upper, neck_to_body)
    skirt_pelvis = clean((fg & (pelvis_geom | ((xx > 330) & (xx < 690) & (yy > 500) & (yy < 760))) & (yy > 490) & (yy < 780)).astype(np.uint8) * 255, min_area=160, close=3)
    leg_left = clean((fg & leg_left_geom & (xx > 505) & (yy > 560)).astype(np.uint8) * 255, min_area=160, close=3)
    leg_right = clean((fg & leg_right_geom & (xx < 505) & (yy > 560)).astype(np.uint8) * 255, min_area=160, close=3)
    body_lower = clean((fg & ((yy > 540) & (yy < 1370) & (xx > 330) & (xx < 690))).astype(np.uint8) * 255, min_area=180, close=3)

    clothing_guard = (
        (dilate(arm_right, 3) > 0)
        | (dilate(arm_left, 3) > 0)
        | (dilate(body_upper, 3) > 0)
        | (dilate(skirt_pelvis, 3) > 0)
        | (dilate(body_lower, 2) > 0)
    )
    body_occlusion_geom = (
        upper_geom
        | pelvis_geom
        | arm_right_geom
        | arm_left_geom
        | leg_right_geom
        | leg_left_geom
        | ((xx > 310) & (xx < 715) & (yy > 500) & (yy < 790))
    ) & (yy > 214)
    hair_back = clean((hair_back & ~body_occlusion_geom).astype(np.uint8) * 255, min_area=18, close=1)
    hair_front = clean(
        (
            hair_front
            & ~(neck_to_body > 0)
            & ~((body_upper > 0) & (yy > 228))
        ).astype(np.uint8)
        * 255,
        min_area=12,
        close=1,
    )
    front_side_clothing_guard = (
        ((dilate(body_upper, 2) > 0) | (dilate(arm_right, 2) > 0) | (dilate(arm_left, 2) > 0))
        & (yy > 238)
    )
    hair_side_right = clean((hair_side_right & ~front_side_clothing_guard).astype(np.uint8) * 255, min_area=12, close=1)
    hair_side_left = clean((hair_side_left & ~front_side_clothing_guard).astype(np.uint8) * 255, min_area=12, close=1)

    confirmed_hair = (
        (hair_back > 0)
        | (hair_front > 0)
        | (hair_side_right > 0)
        | (hair_side_left > 0)
    )
    hair_near_confirmed = dilate(confirmed_hair.astype(np.uint8) * 255, 12) > 0
    confirmed_hair_for_body = (
        confirmed_hair
        | (((hair_base | hair_highlight | hair_line) & hair_near_confirmed))
    ) & ~(neck_to_body > 0)
    arm_right = clean((arm_right & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=120, close=2)
    arm_left = clean((arm_left & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=120, close=2)
    body_upper = clean((body_upper & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=120, close=2)
    body_upper = np.maximum(body_upper, neck_to_body)
    skirt_pelvis = clean((skirt_pelvis & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=140, close=2)
    body_lower = clean((body_lower & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=160, close=2)
    leg_right = clean((leg_right & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=140, close=2)
    leg_left = clean((leg_left & ~confirmed_hair_for_body).astype(np.uint8) * 255, min_area=140, close=2)

    raw = {
        "accessory_hair_ribbon": accessory_hair_ribbon,
        "accessory_necktie": accessory_necktie,
        "face_features": face_features,
        "hair_front": hair_front,
        "hair_side_right": hair_side_right,
        "hair_side_left": hair_side_left,
        "head_face_base": head_face_base,
        "arm_right": arm_right,
        "arm_left": arm_left,
        "body_upper": body_upper,
        "skirt_pelvis": skirt_pelvis,
        "leg_right": leg_right,
        "leg_left": leg_left,
        "body_lower": body_lower,
        "hair_back": hair_back,
    }

    priority = [
        "accessory_hair_ribbon",
        "accessory_necktie",
        "face_features",
        "hair_front",
        "hair_side_right",
        "hair_side_left",
        "head_face_base",
        "arm_right",
        "arm_left",
        "body_upper",
        "skirt_pelvis",
        "leg_right",
        "leg_left",
        "body_lower",
        "hair_back",
    ]
    assigned = np.zeros((h, w), dtype=bool)
    unique: dict[str, np.ndarray] = {}
    for name in priority:
        mask = (raw[name] > 0) & ~assigned
        unique[name] = (mask.astype(np.uint8) * 255)
        assigned |= mask

    # Hair groups are semantic Live2D layers and may overlap. Do not let the
    # unique-assignment pass erase hair mass from another hair group.
    unique["hair_back"] = raw["hair_back"]
    unique["hair_front"] = raw["hair_front"]
    unique["hair_side_right"] = raw["hair_side_right"]
    unique["hair_side_left"] = raw["hair_side_left"]
    for name in [
        "arm_right",
        "arm_left",
        "body_upper",
        "skirt_pelvis",
        "leg_right",
        "leg_left",
        "body_lower",
        "head_face_base",
    ]:
        unique[name] = raw[name]

    unassigned = fg & ~assigned
    for name, selector in [
        ("hair_back", dark & (yy < 820)),
        ("body_lower", yy >= 540),
        ("arm_right", (xx < 470) & (yy > 300) & (yy < 720)),
        ("arm_left", (xx > 555) & (yy > 300) & (yy < 720)),
        ("body_upper", (yy > 230) & (yy < 600)),
        ("head_face_base", yy < 315),
    ]:
        add = unassigned & selector
        unique[name] = np.maximum(unique[name], add.astype(np.uint8) * 255)
        assigned |= add
        unassigned = fg & ~assigned

    if np.any(unassigned):
        unique["body_lower"] = np.maximum(unique["body_lower"], unassigned.astype(np.uint8) * 255)

    return {spec.name: unique[spec.name] for spec in PARTS}


def main() -> None:
    ensure_dirs()
    source = Image.open(SOURCE).convert("RGB")
    rgb = np.array(source)
    alpha = foreground_alpha(rgb)
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))
    part_masks = build_part_masks(rgb, alpha, construction)

    part_meta = save_part_images(rgb, alpha, part_masks)
    full_paths = [FULL_DIR / f"{spec.layer_order:03d}_{spec.name}.png" for spec in PARTS]
    mask_paths = [MASK_DIR / f"{spec.layer_order:03d}_{spec.name}_mask.png" for spec in PARTS]
    contact_sheet(mask_paths, PREVIEW_DIR / "10_part_masks_separated.png", "10 Separated Part Masks", show_alpha=False)
    contact_sheet(full_paths, PREVIEW_DIR / "11_separated_parts_contact_sheet.png", "11 Separated Source Parts", show_alpha=True)

    composed = compose_parts()
    composed_path = OUT_DIR / "chisa_recomposed_from_separated_parts.png"
    composed.save(composed_path)
    draw_recompose_preview(source, composed, alpha, PREVIEW_DIR / "12_source_vs_recomposed_parts.png")
    draw_layer_stack_preview(source, part_masks, PREVIEW_DIR / "13_layer_stack_preview.png")
    draw_hair_detail_preview(source, part_masks, PREVIEW_DIR / "14_refined_hair_mask_detail.png")

    manifest = {
        "version": "chisa_visible_part_separation_manifest_v1",
        "status": "candidate_visible_source_separation",
        "accepted_as_final_live2d_parts": False,
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "coordinate_basis": construction.get("coordinate_basis"),
        "basis": "Original source image foreground plus user-provided joint construction. No self-estimated joint coordinates are used.",
        "parts": part_meta,
        "composite": str(composed_path.relative_to(ROOT)).replace("\\", "/"),
        "previews": {
            "masks": "outputs/generated/chisa/previews/10_part_masks_separated.png",
            "parts": "outputs/generated/chisa/previews/11_separated_parts_contact_sheet.png",
            "source_vs_recomposed": "outputs/generated/chisa/previews/12_source_vs_recomposed_parts.png",
            "layer_stack": "outputs/generated/chisa/previews/13_layer_stack_preview.png",
            "refined_hair_detail": "outputs/generated/chisa/previews/14_refined_hair_mask_detail.png",
        },
    }
    (OUT_DIR / "chisa_separated_parts_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    validation = compute_validation(source, composed, alpha, part_masks)
    validation["parts"] = {
        name: {
            "bbox": data["bbox"],
            "pixel_count": data["pixel_count"],
            "layer_order": data["layer_order"],
        }
        for name, data in part_meta.items()
    }
    (OUT_DIR / "chisa_parts_validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
