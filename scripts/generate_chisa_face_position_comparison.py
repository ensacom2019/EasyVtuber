from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from chisa_model_rules import ORIGINAL_SOURCE_FEATURE_CENTERS, RIG_RULES_VERSION, SOURCE_RULES_VERSION


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
COMPOSITE_PATH = PACKAGE_DIR / "previews" / "chisa_cubism_import_composite_transparent.png"
MANIFEST_PATH = PACKAGE_DIR / "cubism_layer_manifest.json"
PREVIEW_PATH = PACKAGE_DIR / "previews" / "chisa_original_face_position_comparison.png"
REPORT_PATH = PACKAGE_DIR / "face_position_validation.json"
VISUAL_FEATURE_WINDOWS = {
    "face_eye_viewer_left": {
        "box": (472, 166, 503, 189),
        "ellipse": (487.0, 177.0, 13.5, 9.5),
    },
    "face_eye_viewer_right": {
        "box": (533, 166, 565, 189),
        "ellipse": (549.0, 177.0, 13.5, 9.5),
    },
    "face_mouth": {"box": (499, 208, 535, 220)},
}


def load_font(size: int) -> ImageFont.ImageFont:
    for path in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/arial.ttf")):
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def on_white(image: Image.Image) -> Image.Image:
    canvas = Image.new("RGBA", image.size, (255, 255, 255, 255))
    canvas.alpha_composite(image.convert("RGBA"))
    return canvas


def union_box(boxes: list[list[int]]) -> list[int]:
    return [
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    ]


def center(box: list[int]) -> list[float]:
    return [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3)]


def box_size(box: list[int]) -> list[int]:
    return [int(box[2] - box[0]), int(box[3] - box[1])]


def visual_feature_stats(image: Image.Image, name: str) -> dict:
    config = VISUAL_FEATURE_WINDOWS[name]
    x1, y1, x2, y2 = config["box"]
    rgba = np.array(image.convert("RGBA"), dtype=np.float32)
    rgb = rgba[y1:y2, x1:x2, :3]
    visible = rgba[y1:y2, x1:x2, 3] > 8
    yy, xx = np.mgrid[y1:y2, x1:x2]
    mean = rgb.mean(axis=2)
    saturation = rgb.max(axis=2) - rgb.min(axis=2)

    if "eye" in name:
        ellipse_x, ellipse_y, ellipse_rx, ellipse_ry = config["ellipse"]
        ellipse = ((xx - ellipse_x) / ellipse_rx) ** 2 + ((yy - ellipse_y) / ellipse_ry) ** 2 <= 1
        mask = (
            visible
            & ellipse
            & (rgb[..., 0] > 80)
            & (rgb[..., 0] > rgb[..., 1] * 1.18)
            & (rgb[..., 0] > rgb[..., 2] * 0.92)
            & (saturation > 25)
            & (mean < 190)
        )
        score = np.clip(rgb[..., 0] - rgb[..., 1], 0, None) + np.clip(
            rgb[..., 0] - rgb[..., 2] * 0.9,
            0,
            None,
        )
    else:
        skin = np.median(rgb.reshape(-1, 3), axis=0)
        distance = np.sqrt(((rgb - skin) ** 2).sum(axis=2))
        red_line = (rgb[..., 0] > rgb[..., 1] * 1.08) & (saturation > 16) & (mean < 205)
        dark_line = (mean < 170) & (distance > 14)
        mask = visible & (red_line | dark_line) & (yy >= 211)
        score = distance

    weights = np.where(mask, np.maximum(score, 1), 0)
    if not np.any(mask) or float(weights.sum()) <= 0:
        raise ValueError(f"Could not measure visual center for {name}")
    ys, xs = np.where(mask)
    return {
        "center": [
            round(float((xx * weights).sum() / weights.sum()), 3),
            round(float((yy * weights).sum() / weights.sum()), 3),
        ],
        "bbox": [int(xs.min() + x1), int(ys.min() + y1), int(xs.max() + x1 + 1), int(ys.max() + y1 + 1)],
        "pixels": int(mask.sum()),
    }


def active_feature_boxes(manifest: dict) -> dict[str, list[int]]:
    layers = manifest["layers"]
    by_name = {layer["name"]: layer for layer in layers}
    boxes = {
        "face_brow_viewer_left": by_name["face_brow_viewer_left"]["placed_bbox"],
        "face_brow_viewer_right": by_name["face_brow_viewer_right"]["placed_bbox"],
        "face_nose": by_name["face_nose"]["placed_bbox"],
    }
    for source_name in ("face_eye_viewer_left", "face_eye_viewer_right", "face_mouth"):
        visible = [
            layer["placed_bbox"]
            for layer in layers
            if layer["name"].startswith(f"{source_name}_")
            and float(layer.get("default_opacity", 1)) > 0
            and layer["placed_bbox"] != [0, 0, 0, 0]
        ]
        if not visible:
            raise ValueError(f"No neutral visible layers found for {source_name}")
        boxes[source_name] = union_box(visible)
    return boxes


def active_eye_alpha_stats(manifest: dict, side: str) -> dict:
    group = Image.new("RGBA", (1024, 1536), (0, 0, 0, 0))
    for layer in manifest["layers"]:
        if layer["name"].startswith(f"face_eye_viewer_{side}_") and float(layer.get("default_opacity", 1)) > 0:
            group.alpha_composite(Image.open(PACKAGE_DIR / layer["full_canvas_png"]).convert("RGBA"))
    alpha = np.array(group.getchannel("A"), dtype=np.float32)
    if float(alpha.sum()) <= 0:
        raise ValueError(f"Could not measure neutral alpha center for viewer-{side} eye")
    yy, xx = np.mgrid[: alpha.shape[0], : alpha.shape[1]]
    return {
        "center": [
            round(float((xx * alpha).sum() / alpha.sum()), 3),
            round(float((yy * alpha).sum() / alpha.sum()), 3),
        ],
        "bbox": list(group.getchannel("A").getbbox()),
    }


def feature_color(name: str) -> tuple[int, int, int, int]:
    if "brow" in name:
        return (235, 145, 35, 255)
    if "eye" in name:
        return (35, 105, 245, 255)
    if "nose" in name:
        return (240, 184, 30, 255)
    return (245, 55, 105, 255)


def draw_source_anchors(source: Image.Image, centers: dict[str, list[float]]) -> Image.Image:
    guided = on_white(source)
    draw = ImageDraw.Draw(guided)
    for name, point in centers.items():
        color = feature_color(name)
        x, y = (round(point[0]), round(point[1]))
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), outline=color, width=1)
        draw.line((x - 4, y, x + 4, y), fill=color, width=1)
        draw.line((x, y - 4, x, y + 4), fill=color, width=1)
    return guided


def draw_rig_boxes(
    composite: Image.Image,
    boxes: dict[str, list[int]],
    centers: dict[str, list[float]],
) -> Image.Image:
    guided = on_white(composite)
    draw = ImageDraw.Draw(guided)
    for name, box in boxes.items():
        color = feature_color(name)
        draw.rectangle(box, outline=color, width=1)
        x, y = centers[name]
        draw.line((round(x) - 3, round(y), round(x) + 3, round(y)), fill=color, width=1)
        draw.line((round(x), round(y) - 3, round(x), round(y) + 3), fill=color, width=1)
    return guided


def panel(image: Image.Image, crop: tuple[int, int, int, int], size: tuple[int, int]) -> Image.Image:
    return on_white(image).crop(crop).resize(size, Image.Resampling.LANCZOS)


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8-sig"))
    source = Image.open(SOURCE_PATH).convert("RGBA")
    composite = Image.open(COMPOSITE_PATH).convert("RGBA")
    boxes = active_feature_boxes(manifest)
    box_centers = {name: center(box) for name, box in boxes.items()}
    source_visual_stats = {
        name: visual_feature_stats(source, name)
        for name in VISUAL_FEATURE_WINDOWS
    }
    active_visual_stats = {
        name: visual_feature_stats(composite, name)
        for name in VISUAL_FEATURE_WINDOWS
    }
    active_eye_alpha = {
        "face_eye_viewer_left": active_eye_alpha_stats(manifest, "left"),
        "face_eye_viewer_right": active_eye_alpha_stats(manifest, "right"),
    }
    reference_centers = {
        **ORIGINAL_SOURCE_FEATURE_CENTERS,
        **{name: stats["center"] for name, stats in source_visual_stats.items()},
    }
    actual_centers = {
        **box_centers,
        **{name: stats["center"] for name, stats in active_visual_stats.items()},
    }

    crop = (430, 120, 595, 240)
    panel_size = (495, 360)
    label_height = 30
    panels = [
        ("original source", panel(source, crop, panel_size)),
        ("final rig neutral", panel(composite, crop, panel_size)),
        ("original visual centers", panel(draw_source_anchors(source, reference_centers), crop, panel_size)),
        ("final rig visual fit", panel(draw_rig_boxes(composite, boxes, actual_centers), crop, panel_size)),
    ]
    canvas = Image.new("RGB", (panel_size[0] * 2, (panel_size[1] + label_height) * 2), (248, 248, 248))
    draw = ImageDraw.Draw(canvas)
    font = load_font(18)
    for index, (label, image) in enumerate(panels):
        x = (index % 2) * panel_size[0]
        y = (index // 2) * (panel_size[1] + label_height)
        draw.text((x + 10, y + 5), label, fill=(25, 25, 25), font=font)
        canvas.paste(image.convert("RGB"), (x, y + label_height))
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(PREVIEW_PATH, quality=96)

    deltas = {
        name: [
            round(actual_centers[name][0] - point[0], 3),
            round(actual_centers[name][1] - point[1], 3),
        ]
        for name, point in reference_centers.items()
    }
    feature_size_deltas = {
        name: [
            box_size(active_visual_stats[name]["bbox"])[0] - box_size(source_visual_stats[name]["bbox"])[0],
            box_size(active_visual_stats[name]["bbox"])[1] - box_size(source_visual_stats[name]["bbox"])[1],
        ]
        for name in source_visual_stats
    }
    bilateral_eye_visual_y_delta = round(
        abs(
            actual_centers["face_eye_viewer_left"][1]
            - actual_centers["face_eye_viewer_right"][1]
        ),
        3,
    )
    bilateral_eye_alpha_y_delta = round(
        abs(
            active_eye_alpha["face_eye_viewer_left"]["center"][1]
            - active_eye_alpha["face_eye_viewer_right"]["center"][1]
        ),
        3,
    )
    report = {
        "version": "chisa_face_position_validation_v7_source_visual_shape",
        "rig_rules_version": RIG_RULES_VERSION,
        "source_rules_version": SOURCE_RULES_VERSION,
        "original_source_centers": ORIGINAL_SOURCE_FEATURE_CENTERS,
        "reference_feature_centers": reference_centers,
        "active_feature_boxes": boxes,
        "active_feature_box_centers": box_centers,
        "active_feature_centers": actual_centers,
        "source_visual_feature_stats": source_visual_stats,
        "active_visual_feature_stats": active_visual_stats,
        "active_eye_alpha_stats": active_eye_alpha,
        "center_deltas_from_source": deltas,
        "feature_size_deltas_from_source": feature_size_deltas,
        "max_abs_feature_size_delta": max(
            abs(value) for pair in feature_size_deltas.values() for value in pair
        ),
        "bilateral_eye_visual_y_delta": bilateral_eye_visual_y_delta,
        "bilateral_eye_alpha_y_delta": bilateral_eye_alpha_y_delta,
        "max_abs_center_delta": max(abs(value) for pair in deltas.values() for value in pair),
        "preview": str(PREVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
