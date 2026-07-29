from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
CONSTRUCTION = ROOT / "outputs" / "generated" / "chisa" / "chisa_body_construction_from_user_joints.json"
VISIBLE_SCRIPT = ROOT / "scripts" / "separate_chisa_parts_from_user_joints.py"
FILL_SCRIPT = ROOT / "scripts" / "generate_chisa_rigging_fill_candidates.py"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
VISIBLE_FULL_DIR = OUT_DIR / "parts" / "full_canvas"
VISIBLE_CROP_DIR = OUT_DIR / "parts" / "cropped"
COLOR_DIR = OUT_DIR / "parts_rigging_color_preserved"
COLOR_FULL_DIR = COLOR_DIR / "full_canvas"
COLOR_CROP_DIR = COLOR_DIR / "cropped"
REDRAW_MASK_DIR = COLOR_DIR / "redraw_needed_masks"
PREVIEW_DIR = OUT_DIR / "previews"


visible_spec = importlib.util.spec_from_file_location("chisa_visible_separation", VISIBLE_SCRIPT)
visible = importlib.util.module_from_spec(visible_spec)
assert visible_spec and visible_spec.loader
sys.modules["chisa_visible_separation"] = visible
visible_spec.loader.exec_module(visible)

fill_spec_module = importlib.util.spec_from_file_location("chisa_rejected_fill", FILL_SCRIPT)
fill_module = importlib.util.module_from_spec(fill_spec_module)
assert fill_spec_module and fill_spec_module.loader
sys.modules["chisa_rejected_fill"] = fill_module
fill_spec_module.loader.exec_module(fill_module)


@dataclass(frozen=True)
class Part:
    name: str
    layer_order: int
    note: str


PARTS = [
    Part("hair_back", 10, "preserve original visible hair; redraw guide covers hidden back-hair mass"),
    Part("body_lower", 20, "preserve original visible lower-body pixels"),
    Part("leg_right", 22, "preserve original visible character-right leg"),
    Part("leg_left", 23, "preserve original visible character-left leg"),
    Part("skirt_pelvis", 24, "preserve original visible skirt/pelvis pixels"),
    Part("body_upper", 30, "preserve original visible torso pixels"),
    Part("arm_right", 40, "preserve original visible character-right arm"),
    Part("arm_left", 41, "preserve original visible character-left arm"),
    Part("head_face_base", 50, "preserve visible face/neck; redraw guide marks bangs-covered head area"),
    Part("hair_side_right", 60, "preserve original visible character-right side hair"),
    Part("hair_side_left", 61, "preserve original visible character-left side hair"),
    Part("hair_front", 70, "preserve original visible bangs"),
    Part("face_features", 80, "preserve original visible face features"),
    Part("accessory_necktie", 85, "preserve original visible necktie"),
    Part("accessory_hair_ribbon", 90, "preserve original visible hair ribbon"),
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
    for path in [COLOR_FULL_DIR, COLOR_CROP_DIR, REDRAW_MASK_DIR, PREVIEW_DIR]:
        path.mkdir(parents=True, exist_ok=True)


def visible_path(part: Part) -> Path:
    return VISIBLE_FULL_DIR / f"{part.layer_order:03d}_{part.name}.png"


def visible_crop_path(part: Part) -> Path:
    return VISIBLE_CROP_DIR / f"{part.layer_order:03d}_{part.name}.png"


def output_path(part: Part) -> Path:
    return COLOR_FULL_DIR / f"{part.layer_order:03d}_{part.name}.png"


def output_crop_path(part: Part) -> Path:
    return COLOR_CROP_DIR / f"{part.layer_order:03d}_{part.name}.png"


def redraw_mask_path(part: Part) -> Path:
    return REDRAW_MASK_DIR / f"{part.layer_order:03d}_{part.name}_redraw_needed_mask.png"


def alpha_for(part: Part) -> np.ndarray:
    return np.array(Image.open(visible_path(part)).convert("RGBA").getchannel("A"))


def bbox_from_alpha(alpha: np.ndarray) -> list[int] | None:
    ys, xs = np.where(alpha > 0)
    if len(xs) == 0:
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def clean_redraw_mask(mask: np.ndarray, min_area: int = 60) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    out = np.zeros_like(mask, dtype=np.uint8)
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] >= min_area:
            out[labels == label] = 255
    return out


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


def draw_rejection_preview(out: Path) -> None:
    old_preview = PREVIEW_DIR / "16_rigging_candidate_parts_contact_sheet.png"
    new_preview = PREVIEW_DIR / "18_color_preserved_parts_contact_sheet.png"
    canvas = Image.new("RGB", (1500, 820), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "18 Rejected Fill Candidate vs Color-Preserved Parts", font=FONT, fill=(20, 30, 45))
    for idx, (label, path) in enumerate([("rejected auto-fill candidate", old_preview), ("color-preserved visible parts", new_preview)]):
        img = Image.open(path).convert("RGB")
        img.thumbnail((700, 680), Image.Resampling.LANCZOS)
        x = 28 + idx * 734
        y = 86
        canvas.paste(img, (x + (700 - img.width) // 2, y))
        draw.rectangle((x, y, x + 700, y + 680), outline=(205, 212, 222), width=2)
        draw.text((x + 8, y + 692), label, font=FONT_SMALL, fill=(35, 45, 60))
    canvas.save(out)


def draw_redraw_overlay(source: Image.Image, masks: dict[str, np.ndarray], out: Path) -> None:
    canvas = source.convert("RGBA")
    overlay = Image.new("RGBA", source.size, (0, 0, 0, 0))
    colors = [
        (255, 64, 64, 130),
        (64, 160, 255, 130),
        (255, 180, 32, 135),
        (80, 210, 120, 130),
        (180, 100, 255, 130),
    ]
    for idx, part in enumerate(PARTS):
        mask = masks[part.name]
        if int((mask > 0).sum()) == 0:
            continue
        color = colors[idx % len(colors)]
        layer = Image.new("RGBA", source.size, color)
        layer.putalpha(Image.fromarray((mask > 0).astype(np.uint8) * color[3]))
        overlay.alpha_composite(layer)
    canvas.alpha_composite(overlay)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((18, 18, 690, 64), fill=(255, 255, 255, 235), outline=(25, 90, 220), width=2)
    draw.text((30, 27), "20 Redraw Needed Areas Over Source", font=FONT_SMALL, fill=(20, 30, 45))
    canvas.convert("RGB").save(out)


def compose_visible_parts() -> Image.Image:
    canvas = Image.new("RGBA", Image.open(SOURCE).size, (255, 255, 255, 255))
    for part in sorted(PARTS, key=lambda item: item.layer_order):
        canvas.alpha_composite(Image.open(output_path(part)).convert("RGBA"))
    return canvas


def draw_composite_check(source: Image.Image, composed: Image.Image, out: Path) -> dict:
    src = np.array(source.convert("RGB"))
    comp = np.array(composed.convert("RGB"))
    diff = np.abs(src.astype(np.int16) - comp.astype(np.int16)).astype(np.uint8)
    diff_img = Image.fromarray(np.clip(diff * 5, 0, 255).astype(np.uint8))
    fg_alpha = visible.foreground_alpha(src)
    fg = fg_alpha > 8
    mae = float(np.mean(np.abs(src[fg].astype(np.float32) - comp[fg].astype(np.float32)))) if np.any(fg) else 0.0

    canvas = Image.new("RGB", (1500, 900), (246, 248, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 22), "21 Color-Preserved Composite Check", font=FONT, fill=(20, 30, 45))
    for idx, (label, panel) in enumerate([("source", source.convert("RGB")), ("color-preserved composite", composed.convert("RGB")), ("difference x5", diff_img)]):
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
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))

    base_masks = {part.name: alpha_for(part) for part in PARTS}
    target_masks = fill_module.build_target_masks(source.size, construction, base_masks)

    redraw_masks: dict[str, np.ndarray] = {}
    metadata: dict[str, dict] = {}
    for part in PARTS:
        shutil.copy2(visible_path(part), output_path(part))
        shutil.copy2(visible_crop_path(part), output_crop_path(part))
        visible_alpha = base_masks[part.name]
        redraw = ((target_masks[part.name] > 0) & (visible_alpha <= 8)).astype(np.uint8) * 255
        redraw = clean_redraw_mask(redraw, min_area=40)
        Image.fromarray(redraw).save(redraw_mask_path(part))
        redraw_masks[part.name] = redraw
        metadata[part.name] = {
            "layer_order": part.layer_order,
            "bbox": bbox_from_alpha(visible_alpha),
            "visible_pixels": int((visible_alpha > 8).sum()),
            "redraw_needed_pixels": int((redraw > 0).sum()),
            "full_canvas": str(output_path(part).relative_to(ROOT)).replace("\\", "/"),
            "cropped": str(output_crop_path(part).relative_to(ROOT)).replace("\\", "/"),
            "redraw_needed_mask": str(redraw_mask_path(part).relative_to(ROOT)).replace("\\", "/"),
            "note": part.note,
        }

    part_paths = [output_path(part) for part in PARTS]
    redraw_paths = [redraw_mask_path(part) for part in PARTS]
    contact_sheet(part_paths, PREVIEW_DIR / "18_color_preserved_parts_contact_sheet.png", "18 Color-Preserved Rigging Parts", mask_mode=False)
    contact_sheet(redraw_paths, PREVIEW_DIR / "19_redraw_needed_masks_contact_sheet.png", "19 Redraw Needed Masks", mask_mode=True)
    draw_redraw_overlay(source, redraw_masks, PREVIEW_DIR / "20_redraw_needed_areas_overlay.png")
    composed = compose_visible_parts()
    composite_path = OUT_DIR / "chisa_color_preserved_rigging_composite.png"
    composed.save(composite_path)
    validation = draw_composite_check(source, composed, PREVIEW_DIR / "21_color_preserved_composite_check.png")
    draw_rejection_preview(PREVIEW_DIR / "22_rejected_vs_color_preserved_comparison.png")

    rejected_manifest_path = OUT_DIR / "chisa_rigging_fill_candidate_manifest.json"
    if rejected_manifest_path.exists():
        rejected_manifest = json.loads(rejected_manifest_path.read_text(encoding="utf-8"))
        rejected_manifest["status"] = "rejected_color_detail_destroyed"
        rejected_manifest["accepted_as_final_live2d_parts"] = False
        rejected_manifest["rejection_reason"] = "Automatic hidden fill flattened colors and introduced unnatural part surfaces. Kept only as a rejected comparison artifact."
        rejected_manifest_path.write_text(json.dumps(rejected_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "version": "chisa_color_preserved_rigging_guides_v1",
        "status": "candidate_color_preserved_redraw_guides",
        "accepted_as_final_live2d_parts": False,
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "basis": "Visible separated source pixels are preserved unchanged. Hidden/occluded areas are exported as redraw-needed masks instead of being auto-colored into the parts.",
        "parts": metadata,
        "composite": str(composite_path.relative_to(ROOT)).replace("\\", "/"),
        "previews": {
            "color_preserved_parts": "outputs/generated/chisa/previews/18_color_preserved_parts_contact_sheet.png",
            "redraw_needed_masks": "outputs/generated/chisa/previews/19_redraw_needed_masks_contact_sheet.png",
            "redraw_needed_overlay": "outputs/generated/chisa/previews/20_redraw_needed_areas_overlay.png",
            "composite_check": "outputs/generated/chisa/previews/21_color_preserved_composite_check.png",
            "rejected_comparison": "outputs/generated/chisa/previews/22_rejected_vs_color_preserved_comparison.png",
        },
        "validation": validation,
        "notes": [
            "The earlier auto-fill rigging candidate is rejected.",
            "This version preserves original visible color and detail in the PNG parts.",
            "Hidden areas require redraw; the masks mark where redraw work is needed.",
        ],
    }
    (OUT_DIR / "chisa_color_preserved_rigging_guides_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
