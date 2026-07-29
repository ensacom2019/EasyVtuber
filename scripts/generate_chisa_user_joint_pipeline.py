from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
CONSTRUCTION = ROOT / "outputs" / "generated" / "chisa" / "chisa_body_construction_from_user_joints.json"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
PREVIEW_DIR = OUT_DIR / "previews"


def load_font(size: int) -> ImageFont.ImageFont:
    for path in ["C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT = load_font(24)
FONT_SMALL = load_font(16)
FONT_TINY = load_font(13)


GROUPS = {
    "head_face_base": {
        "shapes": ["head", "neck"],
        "color": [255, 215, 0, 120],
        "layer_order": 50,
        "note": "body construction only; hair and facial features are separate",
    },
    "body_upper": {
        "shapes": ["ribcage", "abdomen"],
        "color": [0, 135, 255, 115],
        "layer_order": 30,
        "note": "upper torso based on user neck/shoulder/hip anchors",
    },
    "body_lower": {
        "shapes": ["pelvis", "thigh_left", "shin_left", "foot_left", "thigh_right", "shin_right", "foot_right"],
        "color": [30, 190, 100, 110],
        "layer_order": 25,
        "note": "pelvis and both legs derived from user hip/knee/ankle anchors",
    },
    "arm_left": {
        "shapes": ["upper_arm_left", "forearm_left"],
        "color": [255, 155, 0, 125],
        "layer_order": 40,
        "note": "character-left arm; appears on viewer right",
    },
    "arm_right": {
        "shapes": ["upper_arm_right", "forearm_right"],
        "color": [255, 155, 0, 125],
        "layer_order": 40,
        "note": "character-right arm; appears on viewer left",
    },
}


EXTERNAL_LAYERS = {
    "hair_back": {"source": "requires separate hair mask from source", "layer_order": 10},
    "hair_side": {"source": "requires separate hair mask from source", "layer_order": 60},
    "hair_front": {"source": "requires separate hair mask from source", "layer_order": 70},
    "face_features": {"source": "requires face feature placement after head base review", "layer_order": 80},
    "accessory_ribbon": {"source": "requires red ribbon mask from source", "layer_order": 90},
    "weapon": {"source": "not included in A-pose body source", "layer_order": 5},
}


def polygon_mask(size: tuple[int, int], points: list[list[int]]) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon([tuple(pt) for pt in points], fill=255)
    return mask


def ellipse_mask(size: tuple[int, int], center: list[int], rx: int, ry: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    x, y = center
    draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=255)
    return mask


def shape_mask(size: tuple[int, int], shape: dict) -> Image.Image:
    if shape["type"] == "ellipse":
        return ellipse_mask(size, shape["center"], shape["rx"], shape["ry"])
    return polygon_mask(size, shape["points"])


def combine_masks(size: tuple[int, int], shapes: dict, names: list[str]) -> Image.Image:
    result = Image.new("L", size, 0)
    for name in names:
        result = Image.fromarray(np.maximum(np.array(result), np.array(shape_mask(size, shapes[name]))).astype("uint8"))
    return result


def mask_bbox(mask: Image.Image) -> list[int] | None:
    bbox = mask.getbbox()
    if not bbox:
        return None
    return [int(v) for v in bbox]


def draw_title(draw: ImageDraw.ImageDraw, text: str) -> None:
    draw.rectangle((14, 14, 780, 66), fill=(255, 255, 255, 235), outline=(0, 80, 255, 255), width=2)
    draw.text((24, 24), text, font=FONT, fill=(0, 70, 210, 255))


def draw_group_overlay(source: Image.Image, shapes: dict, masks: dict[str, Image.Image], out: Path) -> None:
    canvas = source.convert("RGBA")
    veil = Image.new("RGBA", source.size, (255, 255, 255, 82))
    canvas = Image.alpha_composite(canvas, veil)
    draw = ImageDraw.Draw(canvas, "RGBA")

    for group_name, group in GROUPS.items():
        color = tuple(group["color"])
        for shape_name in group["shapes"]:
            shape = shapes[shape_name]
            if shape["type"] == "ellipse":
                x, y = shape["center"]
                rx, ry = shape["rx"], shape["ry"]
                draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=color, outline=(20, 30, 40, 230), width=4)
            else:
                pts = [tuple(pt) for pt in shape["points"]]
                draw.polygon(pts, fill=color, outline=(20, 30, 40, 230))
                draw.line(pts + [pts[0]], fill=(20, 30, 40, 230), width=4)
        bbox = mask_bbox(masks[group_name])
        if bbox:
            draw.text((bbox[0] + 6, bbox[1] + 6), group_name, font=FONT_SMALL, fill=(0, 0, 0, 255), stroke_width=2, stroke_fill=(255, 255, 255, 230))

    draw_title(draw, "06 Part Groups From User Joint Body Construction")
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out)


def draw_candidate_masks(source: Image.Image, masks: dict[str, Image.Image], out: Path) -> None:
    cell_w, cell_h = 330, 460
    margin = 24
    title_h = 66
    names = list(GROUPS)
    canvas = Image.new("RGB", (margin * 2 + cell_w * 3 + 20 * 2, title_h + cell_h * 2 + 70), (245, 247, 250))
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 20), "07 Candidate Masks From User Joint Construction", font=FONT, fill=(20, 30, 45))

    for idx, name in enumerate(names):
        col = idx % 3
        row = idx // 3
        x = margin + col * (cell_w + 20)
        y = title_h + row * cell_h
        mask = masks[name]
        bbox = mask.getbbox()
        tile = Image.new("RGBA", (cell_w, cell_h - 44), (255, 255, 255, 255))
        if bbox:
            crop = source.crop(bbox).convert("RGBA")
            crop_mask = mask.crop(bbox)
            crop.putalpha(crop_mask)
            crop.thumbnail((cell_w - 20, cell_h - 70), Image.Resampling.LANCZOS)
            tile.alpha_composite(crop, ((tile.width - crop.width) // 2, 10))
        canvas.paste(tile.convert("RGB"), (x, y))
        draw.rectangle((x, y, x + cell_w, y + cell_h - 44), outline=(40, 50, 65), width=2)
        draw.text((x + 10, y + cell_h - 34), name, font=FONT_SMALL, fill=(20, 30, 45))

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)


def draw_layer_order(out: Path) -> None:
    rows = []
    for name, group in GROUPS.items():
        rows.append((group["layer_order"], name, "body construction mask"))
    for name, group in EXTERNAL_LAYERS.items():
        rows.append((group["layer_order"], name, group["source"]))
    rows.sort()

    canvas = Image.new("RGB", (980, 640), (248, 249, 251))
    draw = ImageDraw.Draw(canvas)
    draw.text((30, 22), "08 Layer Order Plan", font=FONT, fill=(20, 30, 45))
    y = 78
    for order, name, note in rows:
        fill = (255, 255, 255)
        draw.rectangle((30, y, 950, y + 42), fill=fill, outline=(210, 216, 225))
        draw.text((48, y + 10), f"{order:02d}", font=FONT_SMALL, fill=(0, 70, 210))
        draw.text((105, y + 10), name, font=FONT_SMALL, fill=(20, 30, 45))
        draw.text((330, y + 10), note, font=FONT_SMALL, fill=(90, 102, 118))
        y += 48
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)


def draw_validation(source: Image.Image, masks: dict[str, Image.Image], out: Path) -> dict:
    total_area = source.width * source.height
    metrics = {}
    union = Image.new("L", source.size, 0)
    for name, mask in masks.items():
        arr = np.array(mask)
        metrics[name] = {
            "bbox": mask_bbox(mask),
            "coverage": round(float((arr > 0).sum() / total_area), 5),
        }
        union = Image.fromarray(np.maximum(np.array(union), arr).astype("uint8"))

    canvas = Image.new("RGB", (1400, 900), (245, 247, 250))
    draw = ImageDraw.Draw(canvas)
    draw.text((32, 22), "09 Pipeline Check", font=FONT, fill=(20, 30, 45))
    src_thumb = source.copy()
    src_thumb.thumbnail((410, 780), Image.Resampling.LANCZOS)
    canvas.paste(src_thumb.convert("RGB"), (32, 78))

    union_rgba = source.convert("RGBA")
    union_rgba.putalpha(union)
    union_thumb = Image.new("RGBA", source.size, (255, 255, 255, 255))
    union_thumb.alpha_composite(union_rgba)
    union_thumb.thumbnail((410, 780), Image.Resampling.LANCZOS)
    canvas.paste(union_thumb.convert("RGB"), (492, 78))

    x = 940
    y = 88
    draw.text((x, y), "Status", font=FONT_SMALL, fill=(20, 30, 45))
    y += 34
    notes = [
        "User joint coordinates: used as fixed anchors",
        "Body construction: generated",
        "Part masks: candidate only",
        "Hair/ribbon/face: not generated from body construction",
        "Accepted final Live2D parts: false",
    ]
    for note in notes:
        draw.text((x, y), "- " + note, font=FONT_SMALL, fill=(75, 86, 102))
        y += 28
    y += 18
    draw.text((x, y), "Mask Coverage", font=FONT_SMALL, fill=(20, 30, 45))
    y += 34
    for name, metric in metrics.items():
        draw.text((x, y), f"{name}: {metric['coverage']}", font=FONT_TINY, fill=(75, 86, 102))
        y += 24

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)

    return {
        "version": "chisa_user_joint_pipeline_validation_v1",
        "status": "candidate_previews_generated",
        "accepted_as_final_live2d_parts": False,
        "metrics": metrics,
        "notes": notes,
    }


def main() -> None:
    source = Image.open(SOURCE).convert("RGB")
    construction = json.loads(CONSTRUCTION.read_text(encoding="utf-8"))
    shapes = construction["construction_shapes"]
    masks = {
        name: combine_masks(source.size, shapes, group["shapes"])
        for name, group in GROUPS.items()
    }

    part_plan = {
        "version": "chisa_part_plan_from_user_joints_v1",
        "source": "outputs/generated/chisa/chisa_body_construction_from_user_joints.json",
        "groups": {
            name: {
                "shapes": group["shapes"],
                "bbox": mask_bbox(masks[name]),
                "layer_order": group["layer_order"],
                "note": group["note"],
            }
            for name, group in GROUPS.items()
        },
        "external_layers": EXTERNAL_LAYERS,
        "accepted_as_final_live2d_parts": False,
    }
    (OUT_DIR / "chisa_part_plan_from_user_joints.json").write_text(json.dumps(part_plan, ensure_ascii=False, indent=2), encoding="utf-8")

    draw_group_overlay(source, shapes, masks, PREVIEW_DIR / "06_part_groups_from_user_joints.png")
    draw_candidate_masks(source, masks, PREVIEW_DIR / "07_candidate_masks_from_user_joints.png")
    draw_layer_order(PREVIEW_DIR / "08_layer_order_from_user_joints.png")
    validation = draw_validation(source, masks, PREVIEW_DIR / "09_pipeline_check_from_user_joints.png")
    (OUT_DIR / "chisa_user_joint_pipeline_validation.json").write_text(json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
