from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "workspace/source_character/varsity_bob/varsity_bob_source_v1.png"
GUIDE_PATH = ROOT / "outputs/generated/varsity_bob/measured_semantic_guide_v3.json"
BACK_MASK_PATH = ROOT / "outputs/generated/varsity_bob/back_hair_drawthrough_mask_v4.png"
OUT_ROOT = ROOT / "outputs/generated/varsity_bob/parts_source_visible_v1"
FULL_DIR = OUT_ROOT / "full_canvas"
CROP_DIR = OUT_ROOT / "cropped"
PREVIEW_DIR = ROOT / "outputs/live2d/varsity_bob_parts_preview"


PART_SPECS = [
    ("010_hair_back_reference", 10, "head", "overlap_reference"),
    ("020_body_lower", 20, "root", "source_visible"),
    ("030_body_upper", 30, "root", "source_visible"),
    ("040_neck_base", 40, "body_upper", "source_visible"),
    ("050_hair_side_left", 50, "head", "source_visible"),
    ("051_hair_side_right", 51, "head", "source_visible"),
    ("060_head_face_base", 60, "head", "source_visible"),
    ("061_ear_left", 61, "head_face_base", "source_visible"),
    ("062_ear_right", 62, "head_face_base", "source_visible"),
    ("070_eye_left", 70, "head_face_base", "source_visible"),
    ("071_eye_right", 71, "head_face_base", "source_visible"),
    ("072_brow_left", 72, "head_face_base", "source_visible"),
    ("073_brow_right", 73, "head_face_base", "source_visible"),
    ("074_nose", 74, "head_face_base", "source_visible"),
    ("075_mouth", 75, "head_face_base", "source_visible"),
    ("080_hair_front", 80, "head", "source_visible"),
]


def points(value) -> np.ndarray:
    return np.rint(np.asarray(value, dtype=np.float32)).astype(np.int32)


def polygon_mask(shape: tuple[int, int], polygon) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [points(polygon)], 255)
    return mask


def stroke_mask(shape: tuple[int, int], path, thickness: int) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.polylines(mask, [points(path)], False, 255, thickness, cv2.LINE_AA)
    return mask


def expand(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
    return cv2.dilate(mask, kernel)


def source_foreground(rgb: np.ndarray) -> np.ndarray:
    # The source background is a cool, nearly neutral gray. Restrict removal to
    # border-connected pixels so warm white clothing and shoes stay foreground.
    r, g, b = [rgb[:, :, i].astype(np.int16) for i in range(3)]
    cool_neutral = (
        (r >= 185)
        & (g >= 185)
        & (b >= 188)
        & ((b - r) >= 2)
        & ((g - r) >= 0)
        & ((np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b])) <= 18)
    ).astype(np.uint8)

    count, labels, stats, _ = cv2.connectedComponentsWithStats(cool_neutral, 8)
    bg = np.zeros(cool_neutral.shape, np.uint8)
    h, w = cool_neutral.shape
    for label in range(1, count):
        x, y, ww, hh, area = stats[label]
        touches_border = x == 0 or y == 0 or x + ww == w or y + hh == h
        if touches_border or (area >= 18 and y < 330):
            bg[labels == label] = 255

    fg = cv2.bitwise_not(bg)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((fg > 0).astype(np.uint8), 8)
    cleaned = np.zeros_like(fg)
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] >= 8:
            cleaned[labels == label] = 255

    r, g, b = [rgb[:, :, i].astype(np.int16) for i in range(3)]
    mean = (r + g + b) / 3
    spread = np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b])
    near_background = cv2.dilate(
        (cleaned == 0).astype(np.uint8),
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
    ) > 0
    neutral_light_fringe = near_background & (mean > 145) & (spread < 28) & ((b - r) >= -1)
    cleaned[neutral_light_fringe] = 0
    return cleaned


def hair_material(rgb: np.ndarray, foreground: np.ndarray) -> np.ndarray:
    mean = rgb.astype(np.float32).mean(axis=2)
    spread = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    dark_neutral = ((mean < 184) & (spread < 30)) | (mean < 30)
    mask = (dark_neutral & (foreground > 0)).astype(np.uint8) * 255
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))


def feature_masks(guide: dict, shape: tuple[int, int], rgb: np.ndarray) -> dict[str, np.ndarray]:
    f = guide["groups"]["face_features"]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    eye_left_poly = f["eye_left_upper_lid"] + f["eye_left_lower_lid"][1:]
    eye_right_poly = f["eye_right_upper_lid"] + f["eye_right_lower_lid"][1:]
    eye_left = expand(polygon_mask(shape, eye_left_poly), 4)
    eye_right = expand(polygon_mask(shape, eye_right_poly), 4)

    brow_left_zone = stroke_mask(shape, f["brow_left"], 11)
    brow_right_zone = stroke_mask(shape, f["brow_right"], 11)
    dark = (gray < 142).astype(np.uint8) * 255
    brow_left = cv2.bitwise_and(brow_left_zone, dark)
    brow_right = cv2.bitwise_and(brow_right_zone, dark)
    brow_left = expand(brow_left, 1)
    brow_right = expand(brow_right, 1)

    nose_x, nose_y = points(f["nose"])[0]
    nose = np.zeros(shape, np.uint8)
    cv2.ellipse(nose, (int(nose_x), int(nose_y)), (7, 10), -5, 0, 360, 255, -1, cv2.LINE_AA)

    mouth = stroke_mask(shape, f["mouth"], 13)
    mouth = expand(mouth, 2)
    return {
        "070_eye_left": eye_left,
        "071_eye_right": eye_right,
        "072_brow_left": brow_left,
        "073_brow_right": brow_right,
        "074_nose": nose,
        "075_mouth": mouth,
    }


def build_candidates(guide: dict, rgb: np.ndarray, foreground: np.ndarray) -> dict[str, np.ndarray]:
    groups = guide["groups"]
    shape = foreground.shape
    hair = hair_material(rgb, foreground)
    r, g, b = [rgb[:, :, i].astype(np.int16) for i in range(3)]
    skin_like = (r > 135) & ((r - g) > 8) & ((g - b) > 5)
    candidates: dict[str, np.ndarray] = {}

    face = groups["head_face_base"]
    # Close the visible face at the observed hairline. The upper arc is not an
    # anatomical cranium boundary; it only prevents dark facial linework from
    # leaking into the side-hair ownership masks.
    face_hairline_return = [
        [493, 205],
        [486, 190],
        [476, 176],
        [462, 163],
        [447, 156],
        [431, 154],
        [414, 158],
        [397, 170],
        [382, 188],
        [370, 207],
    ]
    face_visible_zone = expand(
        polygon_mask(shape, face["visible_face_contour"] + face_hairline_return), 2
    )
    candidates["060_head_face_base"] = cv2.bitwise_and(face_visible_zone, foreground)

    ears = face["ears"]
    ear_left = ears["viewer_left_character_right"]
    ear_right = ears["viewer_right_character_left"]
    left_poly = (
        ear_left["hidden_upper_outer_estimate"]
        + ear_left["visible_outer"][1:]
        + list(reversed(ear_left["face_attachment"]))[1:]
    )
    right_poly = (
        ear_right["hidden_root_connection"]
        + ear_right["visible_outer"][1:]
        + list(reversed(ear_right["face_attachment"]))[1:]
    )
    candidates["061_ear_left"] = cv2.bitwise_and(expand(polygon_mask(shape, left_poly), 1), foreground)
    candidates["062_ear_right"] = cv2.bitwise_and(expand(polygon_mask(shape, right_poly), 1), foreground)

    neck = groups["neck_base"]
    neck_poly = (
        neck["hidden_under_head_overlap"]["left"]
        + neck["visible_neck_contour"][1:]
        + neck["hidden_under_head_overlap"]["right"][1:]
    )
    candidates["040_neck_base"] = cv2.bitwise_and(polygon_mask(shape, neck_poly), foreground)

    for key, part_name in (("hair_side_left", "050_hair_side_left"), ("hair_side_right", "051_hair_side_right")):
        side = groups[key]
        side_poly = (
            side["parting_to_outer"]
            + side["outer_edge"][1:]
            + side["lower_inner_boundary"][1:]
            + list(reversed(side["center_divide"]))[1:]
        )
        candidates[part_name] = cv2.bitwise_and(expand(polygon_mask(shape, side_poly), 2), hair)

    front = groups["hair_front"]
    lower_edge = []
    for section in front["bang_tip_sections"]:
        lower_edge.extend(section)
    front_poly = front["front_side_seam_left"] + lower_edge + list(reversed(front["front_side_seam_right"]))
    front_zone = expand(polygon_mask(shape, front_poly), 2)
    front_material = ((foreground > 0) & ~skin_like).astype(np.uint8) * 255
    candidates["080_hair_front"] = cv2.bitwise_and(front_zone, front_material)

    candidates.update(feature_masks(guide, shape, rgb))

    h, w = shape
    lower_zone = np.zeros(shape, np.uint8)
    lower_poly = [
        [375, 640],
        [489, 640],
        [620, 970],
        [570, h - 1],
        [294, h - 1],
        [244, 970],
    ]
    cv2.fillPoly(lower_zone, [points(lower_poly)], 255)
    skirt_color = ((b > g + 4) & (b > r + 10) & ((r + g + b) < 390)).astype(np.uint8) * 255
    y_grid = np.indices(shape)[0]
    lower_geometry = np.where(y_grid >= 965, lower_zone, cv2.bitwise_and(lower_zone, skirt_color)).astype(np.uint8)
    candidates["020_body_lower"] = cv2.bitwise_and(lower_geometry, foreground)
    candidates["030_body_upper"] = foreground.copy()

    back_mask = np.array(Image.open(BACK_MASK_PATH).convert("L"))
    candidates["_head_envelope"] = back_mask
    visible_hair_union = cv2.bitwise_or(
        cv2.bitwise_or(candidates["050_hair_side_left"], candidates["051_hair_side_right"]),
        candidates["080_hair_front"],
    )
    candidates["010_hair_back_reference"] = cv2.bitwise_and(back_mask, visible_hair_union)
    return candidates


def assign_source_visible(candidates: dict[str, np.ndarray], foreground: np.ndarray) -> dict[str, np.ndarray]:
    # Top-most ownership first. The back-hair reference is intentionally excluded
    # from the partition because the source has no visible rear-only hair region.
    priority = [
        "072_brow_left",
        "073_brow_right",
        "070_eye_left",
        "071_eye_right",
        "074_nose",
        "075_mouth",
        "080_hair_front",
        "061_ear_left",
        "062_ear_right",
        "060_head_face_base",
        "050_hair_side_left",
        "051_hair_side_right",
        "040_neck_base",
        "020_body_lower",
    ]
    remaining = foreground.copy()
    owned: dict[str, np.ndarray] = {}
    for name in priority:
        part = cv2.bitwise_and(candidates[name], remaining)
        owned[name] = np.where(part > 0, 255, 0).astype(np.uint8)
        remaining[owned[name] > 0] = 0
    # One-pixel antialias fringes can fall just outside the measured polygons.
    # Keep those pixels in their nearest semantic group instead of leaking them
    # into body_upper.
    yy, xx = np.indices(foreground.shape)
    head_remainder = (
        (remaining > 0)
        & (yy < 310)
    )
    left_remainder = head_remainder & (xx <= 432)
    right_remainder = head_remainder & (xx > 432)
    owned["050_hair_side_left"][left_remainder] = 255
    owned["051_hair_side_right"][right_remainder] = 255
    remaining[head_remainder] = 0

    # Body upper is the deliberate fallback for foreground pixels outside the
    # detailed head guides, including hands and garment accessories.
    owned["030_body_upper"] = remaining.copy()
    visible_hair = cv2.bitwise_or(
        cv2.bitwise_or(owned["050_hair_side_left"], owned["051_hair_side_right"]),
        owned["080_hair_front"],
    )
    owned["010_hair_back_reference"] = cv2.bitwise_and(
        candidates["010_hair_back_reference"], visible_hair
    )
    return owned


def bbox_for(mask: np.ndarray) -> list[int]:
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return [0, 0, 1, 1]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def checkerboard(size: tuple[int, int], tile: int = 18) -> Image.Image:
    w, h = size
    y, x = np.indices((h, w))
    cells = (x // tile + y // tile) % 2
    arr = np.where(cells[:, :, None] == 0, np.array([35, 39, 45]), np.array([48, 53, 61])).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def write_assets(rgb: np.ndarray, foreground: np.ndarray, owned: dict[str, np.ndarray]) -> dict:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    FULL_DIR.mkdir(parents=True, exist_ok=True)
    CROP_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    h, w = foreground.shape
    inner = cv2.erode(foreground, np.ones((3, 3), np.uint8))
    silhouette_alpha = foreground.copy()
    silhouette_alpha[(foreground > 0) & (inner == 0)] = 210
    spec_by_name = {name: (z, parent, kind) for name, z, parent, kind in PART_SPECS}
    parts = []
    for name, z, parent, kind in PART_SPECS:
        mask = owned[name]
        alpha = np.where(mask > 0, silhouette_alpha, 0).astype(np.uint8)
        rgba = np.dstack([rgb, alpha])
        full_path = FULL_DIR / f"{name}.png"
        Image.fromarray(rgba, "RGBA").save(full_path)

        x0, y0, x1, y1 = bbox_for(mask)
        crop_path = CROP_DIR / f"{name}.png"
        Image.fromarray(rgba[y0:y1, x0:x1], "RGBA").save(crop_path)
        parts.append(
            {
                "id": name,
                "label": name.split("_", 1)[1].replace("_", " "),
                "z": z,
                "rig_parent": parent,
                "asset_kind": kind,
                "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
                "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
                "bbox": [x0, y0, x1, y1],
                "offset": [x0, y0],
                "pixel_count": int((mask > 0).sum()),
                "draw_through_required": name.startswith(("010_", "050_", "051_", "080_")),
            }
        )

    partition_names = [p[0] for p in PART_SPECS if p[0] != "010_hair_back_reference"]
    overlap_count = np.zeros((h, w), np.uint16)
    composite = np.zeros((h, w, 4), np.uint8)
    for name in partition_names:
        mask = owned[name] > 0
        overlap_count += mask.astype(np.uint16)
        composite[mask, :3] = rgb[mask]
        composite[mask, 3] = 255

    expected = foreground > 0
    missing = expected & (overlap_count == 0)
    overlap = overlap_count > 1
    mismatch = missing | overlap
    Image.fromarray(composite, "RGBA").save(OUT_ROOT / "assembled_source_visible.png")

    source_rgba = np.dstack([rgb, silhouette_alpha])
    Image.fromarray(source_rgba, "RGBA").save(OUT_ROOT / "source_foreground.png")

    diff = np.zeros((h, w, 4), np.uint8)
    diff[missing] = [255, 46, 74, 255]
    diff[overlap] = [255, 201, 54, 255]
    Image.fromarray(diff, "RGBA").save(OUT_ROOT / "partition_diff.png")

    colors = {
        "010_hair_back_reference": (67, 97, 238),
        "020_body_lower": (147, 88, 245),
        "030_body_upper": (36, 166, 101),
        "040_neck_base": (255, 151, 77),
        "050_hair_side_left": (42, 188, 213),
        "051_hair_side_right": (37, 136, 232),
        "060_head_face_base": (255, 205, 120),
        "061_ear_left": (245, 117, 168),
        "062_ear_right": (233, 84, 135),
        "070_eye_left": (133, 220, 255),
        "071_eye_right": (92, 190, 255),
        "072_brow_left": (246, 226, 72),
        "073_brow_right": (228, 196, 48),
        "074_nose": (255, 112, 99),
        "075_mouth": (255, 74, 105),
        "080_hair_front": (47, 224, 170),
    }
    ownership_review = (rgb.astype(np.float32) * 0.34).astype(np.uint8)
    for name in partition_names:
        mask = owned[name] > 0
        color = np.asarray(colors[name], np.float32)
        ownership_review[mask] = (rgb[mask].astype(np.float32) * 0.42 + color * 0.58).astype(np.uint8)
    Image.fromarray(ownership_review, "RGB").save(OUT_ROOT / "ownership_review.png")

    r, g, b = [rgb[:, :, i].astype(np.int16) for i in range(3)]
    skin_like = (r > 135) & ((r - g) > 8) & ((g - b) > 5)
    front_skin_pixels = int(((owned["080_hair_front"] > 0) & skin_like).sum())
    feature_ids = [
        "070_eye_left",
        "071_eye_right",
        "072_brow_left",
        "073_brow_right",
        "074_nose",
        "075_mouth",
    ]
    body_upper_above_head_cut = int(
        (owned["030_body_upper"][:310] > 0).sum()
    )
    manifest = {
        "version": "varsity_bob_source_visible_parts_v1",
        "source_image": str(SOURCE_PATH.relative_to(ROOT)).replace("\\", "/"),
        "guide": str(GUIDE_PATH.relative_to(ROOT)).replace("\\", "/"),
        "canvas": [w, h],
        "coordinate_system": "source pixel coordinates, upper-left origin",
        "assembly_policy": "cropped PNGs are placed at their exact offset; no scale or rotation",
        "separation_policy": {
            "source_visible_partition": "mutually exclusive visible-pixel ownership",
            "hair_back_reference": "overlapping source-visible reference only; hidden draw-through must be newly generated",
            "face_features": "source-visible artwork separated without moving its source coordinate",
            "hidden_completion": "not invented in this pass",
        },
        "parts": parts,
        "validation": {
            "foreground_pixels": int(expected.sum()),
            "partition_missing_pixels": int(missing.sum()),
            "partition_overlap_pixels": int(overlap.sum()),
            "partition_exact": bool(not mismatch.any()),
            "front_hair_skin_like_pixels": front_skin_pixels,
            "body_upper_pixels_above_y310": body_upper_above_head_cut,
            "all_face_feature_parts_nonempty": all(
                bool((owned[name] > 0).any()) for name in feature_ids
            ),
            "source_visible_part_count": len(partition_names),
        },
        "next_rig_gate": [
            "generate clean head skin beneath eyes, brows, mouth, and front hair",
            "generate rear and side hair draw-through artwork without accessory or garment contamination",
            "split eye whites, irises, pupils, highlights, and lids for deformation",
            "split mouth line, upper/lower lip, inner mouth, teeth, and tongue for phonemes",
        ],
    }
    (OUT_ROOT / "parts_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT_ROOT / "parts_validation.json").write_text(
        json.dumps(manifest["validation"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def make_contact_sheet(manifest: dict) -> None:
    tile_w, tile_h = 300, 340
    cols = 4
    rows = (len(manifest["parts"]) + cols - 1) // cols
    sheet = Image.new("RGB", (tile_w * cols, tile_h * rows), (22, 25, 30))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, part in enumerate(manifest["parts"]):
        col, row = index % cols, index // cols
        x0, y0 = col * tile_w, row * tile_h
        crop = Image.open(ROOT / part["cropped"]).convert("RGBA")
        bg = checkerboard((tile_w - 20, tile_h - 58), 14).convert("RGBA")
        scale = min((tile_w - 38) / crop.width, (tile_h - 76) / crop.height, 1.0)
        resized = crop.resize(
            (max(1, round(crop.width * scale)), max(1, round(crop.height * scale))),
            Image.Resampling.LANCZOS,
        )
        px = (bg.width - resized.width) // 2
        py = (bg.height - resized.height) // 2
        bg.alpha_composite(resized, (px, py))
        sheet.paste(bg.convert("RGB"), (x0 + 10, y0 + 36))
        draw.text((x0 + 12, y0 + 10), part["id"], fill=(239, 242, 247), font=font)
        draw.text(
            (x0 + 12, y0 + tile_h - 18),
            f"offset {part['offset']}  px {part['pixel_count']}",
            fill=(154, 163, 177),
            font=font,
        )
    sheet.save(OUT_ROOT / "parts_contact_sheet.png")


def main() -> None:
    rgb = np.array(Image.open(SOURCE_PATH).convert("RGB"))
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    foreground = source_foreground(rgb)
    candidates = build_candidates(guide, rgb, foreground)
    owned = assign_source_visible(candidates, foreground)
    manifest = write_assets(rgb, foreground, owned)
    make_contact_sheet(manifest)
    print(json.dumps(manifest["validation"], ensure_ascii=False))
    print(OUT_ROOT / "parts_manifest.json")


if __name__ == "__main__":
    main()
