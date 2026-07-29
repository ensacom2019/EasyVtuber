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
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
SOURCE_PART_DIR = OUT_DIR / "parts" / "full_canvas"
SINGLE_DIR = OUT_DIR / "parts_single_body"
FULL_DIR = SINGLE_DIR / "full_canvas"
CROP_DIR = SINGLE_DIR / "cropped"
MASK_DIR = SINGLE_DIR / "masks"
PREVIEW_DIR = OUT_DIR / "previews"


@dataclass(frozen=True)
class Part:
    name: str
    layer_order: int
    source_parts: list[str]
    note: str


PARTS = [
    Part("hair_back", 10, ["010_hair_back"], "back/outer visible hair kept separate from body"),
    Part(
        "body_merged",
        30,
        [
            "020_body_lower",
            "022_leg_right",
            "023_leg_left",
            "024_skirt_pelvis",
            "030_body_upper",
            "040_arm_right",
            "041_arm_left",
        ],
        "single body part: neck, torso, arms, legs, skirt, socks, shoes, visible sleeve clothing",
    ),
    Part("head_face_base", 50, ["050_head_face_base"], "face base without face features; neck is merged into body"),
    Part("hair_side_right", 60, ["060_hair_side_right"], "empty compatibility slot; source has no independent right side-hair part"),
    Part("hair_side_left", 61, ["061_hair_side_left"], "empty compatibility slot; source has no independent left side-hair part"),
    Part("hair_front", 70, ["070_hair_front"], "front bangs and top visible hair"),
    Part("face_features", 80, ["080_face_features"], "eyes, brows, nose, mouth marks"),
    Part("accessory_necktie", 85, ["085_accessory_necktie"], "red necktie/ribbon on chest"),
    Part("accessory_hair_ribbon", 90, ["090_accessory_hair_ribbon"], "red hair ribbon"),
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


def part_path(stem: str) -> Path:
    return SOURCE_PART_DIR / f"{stem}.png"


def bbox_from_alpha(alpha: np.ndarray) -> list[int] | None:
    ys, xs = np.where(alpha > 0)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def merge_part_images(part: Part, size: tuple[int, int]) -> Image.Image:
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    for source_stem in part.source_parts:
        canvas.alpha_composite(Image.open(part_path(source_stem)).convert("RGBA"))
    return canvas


def save_parts(source: Image.Image) -> dict[str, dict]:
    metadata: dict[str, dict] = {}
    for part in PARTS:
        image = merge_part_images(part, source.size)
        full_path = FULL_DIR / f"{part.layer_order:03d}_{part.name}.png"
        crop_path = CROP_DIR / f"{part.layer_order:03d}_{part.name}.png"
        mask_path = MASK_DIR / f"{part.layer_order:03d}_{part.name}_mask.png"
        image.save(full_path)
        alpha = np.array(image.getchannel("A"))
        Image.fromarray(alpha).save(mask_path)
        bbox = image.getbbox()
        if bbox:
            image.crop(bbox).save(crop_path)
        else:
            Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(crop_path)
        metadata[part.name] = {
            "layer_order": part.layer_order,
            "source_parts": part.source_parts,
            "bbox": list(bbox) if bbox else None,
            "pixel_count": int((alpha > 0).sum()),
            "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
            "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
            "mask": str(mask_path.relative_to(ROOT)).replace("\\", "/"),
            "note": part.note,
        }
    return metadata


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
        if mask_mode:
            gray = Image.open(path).convert("L")
            img = Image.merge("RGBA", (gray, gray, gray, Image.new("L", gray.size, 255)))
        else:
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


def compose_parts(source_size: tuple[int, int]) -> Image.Image:
    canvas = Image.new("RGBA", source_size, (255, 255, 255, 255))
    for part in sorted(PARTS, key=lambda item: item.layer_order):
        canvas.alpha_composite(Image.open(FULL_DIR / f"{part.layer_order:03d}_{part.name}.png").convert("RGBA"))
    return canvas


def foreground_alpha(rgb: np.ndarray) -> np.ndarray:
    dist = np.linalg.norm(255 - rgb.astype(np.float32), axis=2)
    alpha = np.clip((dist - 7.0) * 16.0, 0, 255).astype(np.uint8)
    alpha[np.all(rgb > 247, axis=2)] = 0
    return cv2.GaussianBlur(alpha, (3, 3), 0)


def draw_composite_check(source: Image.Image, composed: Image.Image, out: Path) -> dict:
    src = np.array(source.convert("RGB"))
    comp = np.array(composed.convert("RGB"))
    diff = np.abs(src.astype(np.int16) - comp.astype(np.int16)).astype(np.uint8)
    diff_img = Image.fromarray(np.clip(diff * 5, 0, 255).astype(np.uint8))
    fg = foreground_alpha(src) > 8
    mae = float(np.mean(np.abs(src[fg].astype(np.float32) - comp[fg].astype(np.float32)))) if np.any(fg) else 0.0
    ys, xs = np.where(fg)
    ssim_value = None
    if len(xs):
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        src_crop = cv2.cvtColor(src[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
        comp_crop = cv2.cvtColor(comp[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
        ssim_value = float(structural_similarity(src_crop, comp_crop, data_range=255))

    canvas = Image.new("RGB", (1500, 900), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "25 Single Body Composite Check", font=FONT, fill=(20, 30, 45))
    for idx, (label, panel) in enumerate([("source", source.convert("RGB")), ("single body composite", composed.convert("RGB")), ("difference x5", diff_img)]):
        thumb = panel.copy()
        thumb.thumbnail((440, 760), Image.Resampling.LANCZOS)
        x = 28 + idx * 488
        y = 86
        canvas.paste(thumb, (x + (440 - thumb.width) // 2, y))
        draw.rectangle((x, y, x + 440, y + 760), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 770), label, font=FONT_SMALL, fill=(35, 45, 60))
    draw.text((1030, 828), f"foreground MAE: {mae:.3f}", font=FONT_SMALL, fill=(35, 45, 60))
    canvas.save(out)
    return {"foreground_mae": round(mae, 6), "foreground_ssim": round(ssim_value, 6) if ssim_value is not None else None}


def draw_layer_plan(out: Path) -> None:
    canvas = Image.new("RGB", (980, 540), (248, 249, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 22), "26 Single Body Layer Plan", font=FONT, fill=(20, 30, 45))
    y = 78
    for part in sorted(PARTS, key=lambda item: item.layer_order):
        draw.rectangle((30, y, 950, y + 42), fill=(255, 255, 255), outline=(210, 216, 225))
        draw.text((48, y + 10), f"{part.layer_order:02d}", font=FONT_SMALL, fill=(0, 70, 210))
        draw.text((105, y + 10), part.name, font=FONT_SMALL, fill=(20, 30, 45))
        draw.text((330, y + 10), part.note[:62], font=FONT_TINY, fill=(90, 102, 118))
        y += 48
    canvas.save(out)


def main() -> None:
    ensure_dirs()
    source = Image.open(SOURCE).convert("RGB")
    metadata = save_parts(source)
    full_paths = [FULL_DIR / f"{part.layer_order:03d}_{part.name}.png" for part in PARTS]
    mask_paths = [MASK_DIR / f"{part.layer_order:03d}_{part.name}_mask.png" for part in PARTS]
    contact_sheet(full_paths, PREVIEW_DIR / "23_single_body_parts_contact_sheet.png", "23 Single Body Parts", mask_mode=False)
    contact_sheet(mask_paths, PREVIEW_DIR / "24_single_body_masks_contact_sheet.png", "24 Single Body Masks", mask_mode=True)
    composed = compose_parts(source.size)
    composite_path = OUT_DIR / "chisa_single_body_composite.png"
    composed.save(composite_path)
    validation = draw_composite_check(source, composed, PREVIEW_DIR / "25_single_body_composite_check.png")
    draw_layer_plan(PREVIEW_DIR / "26_single_body_layer_plan.png")

    manifest = {
        "version": "chisa_single_body_parts_manifest_v1",
        "status": "candidate_single_body_parts",
        "accepted_as_final_live2d_parts": False,
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "basis": "Neck, body, arms, legs, skirt, socks, and shoes are merged into one body_merged part. Hair is split into back hair and front hair only; side-hair slots are empty because the source has no independent side-hair locks.",
        "parts": metadata,
        "composite": str(composite_path.relative_to(ROOT)).replace("\\", "/"),
        "previews": {
            "parts": "outputs/generated/chisa/previews/23_single_body_parts_contact_sheet.png",
            "masks": "outputs/generated/chisa/previews/24_single_body_masks_contact_sheet.png",
            "composite_check": "outputs/generated/chisa/previews/25_single_body_composite_check.png",
            "layer_plan": "outputs/generated/chisa/previews/26_single_body_layer_plan.png",
        },
        "validation": validation,
        "notes": [
            "This is a coarse stable candidate to avoid arm/body/leg boundary errors.",
            "Use this as the next review base before re-splitting limbs.",
            "Thin hair strands crossing sleeves may still require later overlay cleanup.",
        ],
    }
    (OUT_DIR / "chisa_single_body_parts_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
