from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace/source_character/varsity_bob/varsity_bob_source_v1.png"
GUIDE = ROOT / "outputs/generated/varsity_bob/measured_semantic_guide_v3.json"
VISIBLE_ROOT = ROOT / "outputs/generated/varsity_bob/parts_source_visible_v1"
OUT = ROOT / "outputs/generated/varsity_bob/rig_completion_v1"
CANDIDATES = OUT / "candidates"
FULL = OUT / "full_canvas"
CROPPED = OUT / "cropped"
PHONEMES = OUT / "phonemes"

FACE_CANDIDATE = CANDIDATES / "face_base_imagegen_candidate_v1.png"
HAIR_CANDIDATE = CANDIDATES / "back_hair_imagegen_candidate_v1.png"
BACK_MASK = ROOT / "outputs/generated/varsity_bob/back_hair_drawthrough_mask_v4.png"
FRONT_GUIDE_ALPHA = (
    ROOT / "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_alpha.png"
)
FRONT_COVERAGE_MASK = (
    ROOT / "outputs/generated/varsity_bob/front_hair_visible_coverage_mask_v1.png"
)


def pts(value) -> np.ndarray:
    return np.rint(np.asarray(value, np.float32)).astype(np.int32)


def poly_mask(shape: tuple[int, int], value) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [pts(value)], 255)
    return mask


def stroke_mask(shape: tuple[int, int], value, thickness: int) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.polylines(mask, [pts(value)], False, 255, thickness, cv2.LINE_AA)
    return mask


def ellipse_mask(
    shape: tuple[int, int],
    center: tuple[float, float],
    axes: tuple[float, float],
    angle: float,
) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.ellipse(
        mask,
        tuple(np.rint(center).astype(int)),
        tuple(np.rint(axes).astype(int)),
        angle,
        0,
        360,
        255,
        -1,
        cv2.LINE_AA,
    )
    return mask


def rgba(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    return np.dstack([rgb.astype(np.uint8), alpha.astype(np.uint8)])


def alpha_bbox(alpha: np.ndarray, padding: int = 2) -> list[int]:
    ys, xs = np.where(alpha > 0)
    if not len(xs):
        return [0, 0, 1, 1]
    h, w = alpha.shape
    return [
        max(0, int(xs.min()) - padding),
        max(0, int(ys.min()) - padding),
        min(w, int(xs.max()) + padding + 1),
        min(h, int(ys.max()) + padding + 1),
    ]


def save_part(name: str, image: np.ndarray) -> dict:
    FULL.mkdir(parents=True, exist_ok=True)
    CROPPED.mkdir(parents=True, exist_ok=True)
    full_path = FULL / f"{name}.png"
    Image.fromarray(image, "RGBA").save(full_path)
    x0, y0, x1, y1 = alpha_bbox(image[:, :, 3])
    crop_path = CROPPED / f"{name}.png"
    Image.fromarray(image[y0:y1, x0:x1], "RGBA").save(crop_path)
    return {
        "id": name,
        "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
        "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
        "bbox": [x0, y0, x1, y1],
        "offset": [x0, y0],
        "pixel_count": int((image[:, :, 3] > 0).sum()),
    }


def largest_component_bbox(mask: np.ndarray) -> list[int]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    if count < 2:
        raise RuntimeError("No component found")
    label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h, _ = stats[label]
    return [int(x), int(y), int(x + w), int(y + h)]


def color_match(
    image: np.ndarray,
    image_mask: np.ndarray,
    reference: np.ndarray,
    reference_mask: np.ndarray,
) -> np.ndarray:
    out = image.astype(np.float32)
    src_pixels = out[image_mask > 0]
    ref_pixels = reference[reference_mask > 0].astype(np.float32)
    if not len(src_pixels) or not len(ref_pixels):
        return image
    src_med = np.median(src_pixels, axis=0)
    ref_med = np.median(ref_pixels, axis=0)
    src_mad = np.median(np.abs(src_pixels - src_med), axis=0) + 1.0
    ref_mad = np.median(np.abs(ref_pixels - ref_med), axis=0) + 1.0
    scale = np.clip(ref_mad / src_mad, 0.72, 1.35)
    out = (out - src_med) * scale + ref_med
    return np.clip(out, 0, 255).astype(np.uint8)


def build_clean_face(
    source: np.ndarray, candidate: np.ndarray, guide: dict
) -> tuple[np.ndarray, dict]:
    h, w = source.shape[:2]
    shape = (h, w)
    full_head = guide["groups"]["head_face_base"]["full_head_boundary"]
    target_mask = poly_mask(shape, full_head)
    target_bbox = alpha_bbox(target_mask, 0)

    r, g, b = [candidate[:, :, i].astype(np.int16) for i in range(3)]
    skin = ((r > 145) & ((r - g) > 7) & ((g - b) > 4)).astype(np.uint8)
    skin[:40] = 0
    skin[350:] = 0
    skin[:, :250] = 0
    skin[:, 620:] = 0
    candidate_bbox = largest_component_bbox(skin)
    candidate_bbox[3] = min(candidate_bbox[3], 315)

    cx0, cy0, cx1, cy1 = candidate_bbox
    tx0, ty0, tx1, ty1 = target_bbox
    crop = candidate[cy0:cy1, cx0:cx1]
    warped = cv2.resize(crop, (tx1 - tx0, ty1 - ty0), interpolation=cv2.INTER_CUBIC)
    canvas = np.zeros_like(source)
    canvas[ty0:ty1, tx0:tx1] = warped

    sr, sg, sb = [source[:, :, i].astype(np.int16) for i in range(3)]
    source_skin = ((sr > 145) & ((sr - sg) > 8) & ((sg - sb) > 5)).astype(np.uint8) * 255
    warped_skin = cv2.bitwise_and(target_mask, (canvas[:, :, 0] > 120).astype(np.uint8) * 255)
    canvas = color_match(canvas, warped_skin, source, cv2.bitwise_and(source_skin, target_mask))

    inner_skin = cv2.erode(target_mask, np.ones((15, 15), np.uint8))
    edge_band = (target_mask > 0) & (inner_skin == 0)
    _, nearest_skin = distance_transform_edt(inner_skin == 0, return_indices=True)
    canvas[edge_band] = canvas[nearest_skin[0][edge_band], nearest_skin[1][edge_band]]

    contour = guide["groups"]["head_face_base"]["visible_face_contour"]
    jaw_alpha = stroke_mask(shape, contour, 2)
    jaw_alpha = cv2.bitwise_and(jaw_alpha, target_mask)
    canvas[jaw_alpha > 0] = source[jaw_alpha > 0]

    edge = target_mask - cv2.erode(target_mask, np.ones((3, 3), np.uint8))
    final_alpha = target_mask.copy()
    final_alpha[edge > 0] = 225
    return rgba(canvas, final_alpha), {
        "candidate_bbox": candidate_bbox,
        "target_bbox": target_bbox,
        "warp_scale": [
            round((tx1 - tx0) / max(1, cx1 - cx0), 5),
            round((ty1 - ty0) / max(1, cy1 - cy0), 5),
        ],
        "direct_candidate_accepted": False,
        "promotion": "generated skin texture warped to measured full_head_boundary",
    }


def build_back_hair(
    source: np.ndarray, candidate: np.ndarray
) -> tuple[np.ndarray, dict]:
    h, w = source.shape[:2]
    target_mask = np.array(Image.open(BACK_MASK).convert("L"))
    target_mask = np.where(target_mask > 8, 255, 0).astype(np.uint8)
    target_bbox = alpha_bbox(target_mask, 0)

    mean = candidate.astype(np.float32).mean(axis=2)
    spread = candidate.max(axis=2).astype(np.int16) - candidate.min(axis=2).astype(np.int16)
    hair = ((mean < 145) & (spread < 48)).astype(np.uint8)
    hair[350:] = 0
    hair[:, :230] = 0
    hair[:, 640:] = 0
    cr, cg, cb = [candidate[:, :, i].astype(np.int16) for i in range(3)]
    skin = ((cr > 145) & ((cr - cg) > 7) & ((cg - cb) > 4)).astype(np.uint8)
    skin[:80] = 0
    skin[340:] = 0
    skin[:, :280] = 0
    skin[:, 580:] = 0
    face_bbox = largest_component_bbox(skin)
    fx0, fy0, fx1, fy1 = face_bbox
    face_exclusion = np.zeros(hair.shape, np.uint8)
    cv2.ellipse(
        face_exclusion,
        ((fx0 + fx1) // 2, (fy0 + fy1) // 2),
        ((fx1 - fx0) // 2 + 18, (fy1 - fy0) // 2 + 18),
        0,
        0,
        360,
        1,
        -1,
    )
    face_exclusion[max(0, fy1 - 8):350, max(0, fx0 - 8):min(w, fx1 + 8)] = 1
    hair[face_exclusion > 0] = 0
    candidate_bbox = largest_component_bbox(hair)
    candidate_bbox[3] = min(candidate_bbox[3], 316)

    cx0, cy0, cx1, cy1 = candidate_bbox
    tx0, ty0, tx1, ty1 = target_bbox
    crop = candidate[cy0:cy1, cx0:cx1]
    crop_mask = hair[cy0:cy1, cx0:cx1] * 255
    warped = cv2.resize(crop, (tx1 - tx0, ty1 - ty0), interpolation=cv2.INTER_CUBIC)
    warped_valid = cv2.resize(
        crop_mask, (tx1 - tx0, ty1 - ty0), interpolation=cv2.INTER_NEAREST
    )

    target_crop_mask = target_mask[ty0:ty1, tx0:tx1]
    valid = warped_valid > 0
    if not valid.any():
        raise RuntimeError("No usable generated hair pixels after face exclusion")
    _, nearest = distance_transform_edt(~valid, return_indices=True)
    nearest_fill = warped[nearest[0], nearest[1]]
    filled = cv2.GaussianBlur(nearest_fill, (0, 0), 10.0)
    filled[valid] = warped[valid]

    canvas = np.zeros_like(source)
    canvas[ty0:ty1, tx0:tx1] = filled
    source_ref = np.array(
        Image.open(VISIBLE_ROOT / "full_canvas/010_hair_back_reference.png").convert("RGBA")
    )
    source_ref_mask = source_ref[:, :, 3]
    canvas = color_match(canvas, target_mask, source, source_ref_mask)
    canvas[source_ref_mask > 0] = source_ref[source_ref_mask > 0, :3]

    edge = target_mask - cv2.erode(target_mask, np.ones((3, 3), np.uint8))
    final_alpha = target_mask.copy()
    final_alpha[edge > 0] = 220
    return rgba(canvas, final_alpha), {
        "candidate_bbox": candidate_bbox,
        "candidate_face_exclusion_bbox": face_bbox,
        "target_bbox": target_bbox,
        "warp_scale": [
            round((tx1 - tx0) / max(1, cx1 - cx0), 5),
            round((ty1 - ty0) / max(1, cy1 - cy0), 5),
        ],
        "direct_candidate_accepted": False,
        "promotion": "generated hair texture completed inside reviewed draw-through mask; source outer hair restored",
        "source_outer_pixels_restored": int((source_ref_mask > 0).sum()),
    }


def gradient_iris(
    shape: tuple[int, int],
    center: tuple[float, float],
    axes: tuple[int, int],
    angle: float,
) -> np.ndarray:
    h, w = shape
    mask = ellipse_mask(shape, center, axes, angle)
    yy, xx = np.indices(shape)
    cy = center[1]
    vertical = np.clip((yy - (cy - axes[1])) / max(1, axes[1] * 2), 0, 1)
    top = np.array([76, 48, 28], np.float32)
    bottom = np.array([224, 157, 48], np.float32)
    rgb = top[None, None, :] * (1 - vertical[:, :, None]) + bottom[None, None, :] * vertical[:, :, None]
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    return rgba(rgb, mask)


def build_eye_parts(
    source: np.ndarray, guide: dict, side: str
) -> tuple[list[tuple[str, np.ndarray]], dict]:
    h, w = source.shape[:2]
    shape = (h, w)
    f = guide["groups"]["face_features"]
    upper = f[f"eye_{side}_upper_lid"]
    lower = f[f"eye_{side}_lower_lid"]
    iris_center = tuple(f[f"iris_{side}"])
    eye_poly = upper + lower[1:]
    opening = poly_mask(shape, eye_poly)
    opening = cv2.dilate(opening, np.ones((3, 3), np.uint8))

    sclera_rgb = np.zeros_like(source)
    source_gray = cv2.cvtColor(source, cv2.COLOR_RGB2GRAY)
    white_samples = source[(opening > 0) & (source_gray > 175)]
    sclera_color = np.median(white_samples, axis=0) if len(white_samples) else np.array([244, 239, 233])
    yy, _ = np.indices(shape)
    lower_shade = np.clip(np.maximum(0, yy - iris_center[1]) * 0.65, 0, 12)
    for channel in range(3):
        sclera_rgb[:, :, channel] = np.clip(sclera_color[channel] - lower_shade, 0, 255)

    iris = gradient_iris(shape, iris_center, (9, 12), -5.3)
    sr, sg, sb = [source[:, :, i].astype(np.int16) for i in range(3)]
    iris_source = (
        (ellipse_mask(shape, iris_center, (10, 13), -5.3) > 0)
        & (sr > 55)
        & (sg > 35)
        & ((sr - sb) > 18)
        & (source_gray < 205)
    )
    iris[iris_source, :3] = source[iris_source]
    iris[iris_source, 3] = 255
    pupil_alpha = ellipse_mask(shape, iris_center, (3.5, 7.5), -5.3)
    pupil_rgb = np.zeros_like(source)
    pupil_rgb[:] = [45, 31, 24]

    highlight_alpha = np.zeros(shape, np.uint8)
    c = tuple(np.rint(iris_center).astype(int))
    cv2.circle(highlight_alpha, (c[0] - 3, c[1] - 5), 2, 255, -1, cv2.LINE_AA)
    cv2.circle(highlight_alpha, (c[0] + 3, c[1] + 2), 1, 210, -1, cv2.LINE_AA)
    highlight_rgb = np.full_like(source, 252)

    upper_zone = stroke_mask(shape, upper, 4)
    lower_zone = stroke_mask(shape, lower, 3)
    upper_alpha = cv2.bitwise_and(upper_zone, (source_gray < 125).astype(np.uint8) * 255)
    lower_alpha = cv2.bitwise_and(lower_zone, (source_gray < 185).astype(np.uint8) * 255)
    upper_rgb = source
    lower_rgb = source

    prefix = "left" if side == "left" else "right"
    parts = [
        (f"eye_{prefix}_sclera", rgba(sclera_rgb, opening)),
        (f"eye_{prefix}_iris", iris),
        (f"eye_{prefix}_pupil", rgba(pupil_rgb, pupil_alpha)),
        (f"eye_{prefix}_highlight", rgba(highlight_rgb, highlight_alpha)),
        (f"eye_{prefix}_upper_lash", rgba(upper_rgb, upper_alpha)),
        (f"eye_{prefix}_lower_lash", rgba(lower_rgb, lower_alpha)),
    ]
    return parts, {
        "center": [round(iris_center[0], 3), round(iris_center[1], 3)],
        "opening_bbox": alpha_bbox(opening, 0),
        "parameter_open": "ParamEyeLOpen" if side == "left" else "ParamEyeROpen",
        "parameter_ball_x": "ParamEyeBallX",
        "parameter_ball_y": "ParamEyeBallY",
    }


def build_brow_parts(source: np.ndarray, guide: dict) -> list[tuple[str, np.ndarray]]:
    shape = source.shape[:2]
    features = guide["groups"]["face_features"]
    gray = cv2.cvtColor(source, cv2.COLOR_RGB2GRAY)
    parts = []
    for side in ("left", "right"):
        zone = stroke_mask(shape, features[f"brow_{side}"], 9)
        alpha = cv2.bitwise_and(zone, (gray < 118).astype(np.uint8) * 255)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(
            (alpha > 0).astype(np.uint8), 8
        )
        clean = np.zeros_like(alpha)
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] >= 3:
                clean[labels == label] = 255
        parts.append((f"brow_{side}_clean", rgba(source, clean)))
    return parts


def build_clean_front_hair(source: np.ndarray, guide: dict) -> np.ndarray:
    original = np.array(
        Image.open(VISIBLE_ROOT / "full_canvas/080_hair_front.png").convert("RGBA")
    )
    coverage = np.array(Image.open(FRONT_COVERAGE_MASK).convert("L"))
    alpha = np.where(coverage > 8, 255, 0).astype(np.uint8)
    _, xx = np.indices(alpha.shape)
    lock_region = (xx < 355) | (xx > 495)
    locks = (original[:, :, 3] > 0) & lock_region
    alpha[locks] = original[:, :, 3][locks]
    edge = alpha - cv2.erode(alpha, np.ones((3, 3), np.uint8))
    alpha[edge > 0] = 220
    return rgba(source, alpha)


def draw_mouth_state(
    shape: tuple[int, int],
    center: tuple[float, float],
    width: int,
    height: int,
    state: str,
    angle: float,
) -> np.ndarray:
    h, w = shape
    scale = 4
    canvas = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    cx, cy = center[0] * scale, center[1] * scale
    ww, hh = width * scale, height * scale

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    box = [cx - ww / 2, cy - hh / 2, cx + ww / 2, cy + hh / 2]
    ld.ellipse(box, fill=(92, 43, 49, 255), outline=(98, 53, 50, 255), width=scale)
    if state in {"A", "E"}:
        teeth_h = max(2 * scale, int(hh * 0.31))
        ld.rounded_rectangle(
            [cx - ww * 0.37, cy - hh * 0.35, cx + ww * 0.37, cy - hh * 0.35 + teeth_h],
            radius=2 * scale,
            fill=(248, 238, 229, 255),
        )
    if state in {"A", "O", "U"}:
        ld.ellipse(
            [cx - ww * 0.31, cy + hh * 0.08, cx + ww * 0.31, cy + hh * 0.42],
            fill=(213, 102, 111, 255),
        )
    if state == "I":
        ld.line(
            [(cx - ww * 0.42, cy), (cx, cy + hh * 0.18), (cx + ww * 0.42, cy)],
            fill=(115, 62, 58, 255),
            width=2 * scale,
            joint="curve",
        )

    layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, center=(cx, cy))
    canvas.alpha_composite(layer)
    return np.array(
        canvas.resize((w, h), Image.Resampling.LANCZOS), dtype=np.uint8
    )


def build_mouth_assets(
    source: np.ndarray, guide: dict
) -> tuple[dict[str, np.ndarray], dict]:
    shape = source.shape[:2]
    center = tuple(guide["groups"]["face_features"]["mouth_center"])
    specs = {
        "A": (34, 28),
        "I": (38, 10),
        "U": (21, 20),
        "E": (38, 17),
        "O": (18, 25),
    }
    assets = {
        state: draw_mouth_state(shape, center, width, height, state, -5.351)
        for state, (width, height) in specs.items()
    }
    return assets, {
        "center": [round(center[0], 3), round(center[1], 3)],
        "roll_degrees": -5.351,
        "states": specs,
        "parameter_open": "ParamMouthOpenY",
        "parameter_form": "ParamMouthForm",
    }


def contact_sheet(parts: list[dict]) -> None:
    cols = 4
    tile = (260, 240)
    rows = (len(parts) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile[0], rows * tile[1]), (24, 27, 32))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, part in enumerate(parts):
        x = (index % cols) * tile[0]
        y = (index // cols) * tile[1]
        crop = Image.open(ROOT / part["cropped"]).convert("RGBA")
        checker = Image.new("RGB", (tile[0] - 16, tile[1] - 44), (42, 47, 54))
        checker_arr = np.array(checker)
        yy, xx = np.indices(checker_arr.shape[:2])
        cells = (xx // 12 + yy // 12) % 2
        checker_arr[cells == 1] = [55, 61, 70]
        checker = Image.fromarray(checker_arr, "RGB").convert("RGBA")
        ratio = min((checker.width - 12) / crop.width, (checker.height - 12) / crop.height, 1)
        preview = crop.resize(
            (max(1, round(crop.width * ratio)), max(1, round(crop.height * ratio))),
            Image.Resampling.LANCZOS,
        )
        checker.alpha_composite(
            preview,
            ((checker.width - preview.width) // 2, (checker.height - preview.height) // 2),
        )
        sheet.paste(checker.convert("RGB"), (x + 8, y + 30))
        draw.text((x + 10, y + 9), part["id"], fill=(240, 243, 247), font=font)
    sheet.save(OUT / "rig_parts_contact_sheet.png")


def phoneme_sheet(entries: dict[str, dict]) -> None:
    order = ["A", "I", "U", "E", "O"]
    tile_w, tile_h = 210, 180
    sheet = Image.new("RGB", (tile_w * len(order), tile_h), (24, 27, 32))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, state in enumerate(order):
        image = Image.open(ROOT / entries[state]["asset"]).convert("RGBA")
        x0, y0, x1, y1 = entries[state]["bbox"]
        crop = image.crop((x0, y0, x1, y1))
        crop = crop.resize((crop.width * 4, crop.height * 4), Image.Resampling.NEAREST)
        bg = Image.new("RGBA", (tile_w - 16, tile_h - 36), (48, 53, 61, 255))
        bg.alpha_composite(crop, ((bg.width - crop.width) // 2, (bg.height - crop.height) // 2))
        sheet.paste(bg.convert("RGB"), (index * tile_w + 8, 28))
        draw.text((index * tile_w + 10, 8), f"mouth_{state}", fill=(240, 243, 247), font=font)
    sheet.save(OUT / "mouth_phoneme_contact_sheet.png")


def face_layer_debug() -> None:
    visible = VISIBLE_ROOT / "full_canvas"
    rig = FULL
    stages = [
        [
            rig / "010_hair_back_drawthrough.png",
            rig / "060_head_face_clean.png",
            visible / "061_ear_left.png",
            visible / "062_ear_right.png",
            visible / "050_hair_side_left.png",
            visible / "051_hair_side_right.png",
        ],
        [
            rig / "eye_left_sclera.png",
            rig / "eye_left_iris.png",
            rig / "eye_left_pupil.png",
            rig / "eye_left_highlight.png",
            rig / "eye_left_lower_lash.png",
            rig / "eye_left_upper_lash.png",
            rig / "eye_right_sclera.png",
            rig / "eye_right_iris.png",
            rig / "eye_right_pupil.png",
            rig / "eye_right_highlight.png",
            rig / "eye_right_lower_lash.png",
            rig / "eye_right_upper_lash.png",
        ],
        [
            rig / "brow_left_clean.png",
            rig / "brow_right_clean.png",
            visible / "074_nose.png",
            visible / "075_mouth.png",
        ],
        [rig / "080_hair_front_clean.png"],
    ]
    canvas = Image.new("RGBA", (864, 1821), (0, 0, 0, 0))
    labels = ["base", "+ eyes", "+ brows / nose / mouth", "+ front hair"]
    panels = []
    for label, paths in zip(labels, stages):
        for path in paths:
            canvas.alpha_composite(Image.open(path).convert("RGBA"))
        crop = canvas.crop((270, 35, 575, 390))
        panel = Image.new("RGB", (325, 395), (35, 39, 46))
        panel.paste(crop, (10, 30), crop)
        ImageDraw.Draw(panel).text((10, 9), label, fill=(240, 243, 247), font=ImageFont.load_default())
        panels.append(panel)
    sheet = Image.new("RGB", (325 * len(panels), 395), (24, 27, 32))
    for index, panel in enumerate(panels):
        sheet.paste(panel, (index * 325, 0))
    sheet.save(OUT / "face_layer_debug.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PHONEMES.mkdir(parents=True, exist_ok=True)
    source = np.array(Image.open(SOURCE).convert("RGB"))
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    face_candidate = np.array(Image.open(FACE_CANDIDATE).convert("RGB"))
    if face_candidate.shape[:2] != source.shape[:2]:
        face_candidate = cv2.resize(
            face_candidate, (source.shape[1], source.shape[0]), interpolation=cv2.INTER_CUBIC
        )
    hair_candidate = np.array(Image.open(HAIR_CANDIDATE).convert("RGB"))

    parts: list[dict] = []
    clean_face, face_report = build_clean_face(source, face_candidate, guide)
    part = save_part("060_head_face_clean", clean_face)
    part.update({"z": 60, "rig_parent": "head", "role": "clean deformable skin base"})
    parts.append(part)

    back_hair, hair_report = build_back_hair(source, hair_candidate)
    part = save_part("010_hair_back_drawthrough", back_hair)
    part.update({"z": 10, "rig_parent": "head", "role": "rear hair hidden completion"})
    parts.append(part)

    eyes = {}
    z = 70
    for side in ("left", "right"):
        eye_parts, eye_report = build_eye_parts(source, guide, side)
        eyes[side] = eye_report
        for name, image in eye_parts:
            part = save_part(name, image)
            part.update({"z": z, "rig_parent": "head_face_base", "role": name.split("_", 2)[-1]})
            parts.append(part)
            z += 1

    for name, image in build_brow_parts(source, guide):
        part = save_part(name, image)
        part.update({"z": z, "rig_parent": "head_face_base", "role": "clean brow line"})
        parts.append(part)
        z += 1

    clean_front = build_clean_front_hair(source, guide)
    part = save_part("080_hair_front_clean", clean_front)
    part.update(
        {
            "z": 120,
            "rig_parent": "head",
            "role": "front hair with face-feature paths removed",
        }
    )
    parts.append(part)

    mouth_assets, mouth_report = build_mouth_assets(source, guide)
    phoneme_entries = {}
    for state, image in mouth_assets.items():
        path = PHONEMES / f"mouth_{state}.png"
        Image.fromarray(image, "RGBA").save(path)
        phoneme_entries[state] = {
            "asset": str(path.relative_to(ROOT)).replace("\\", "/"),
            "bbox": alpha_bbox(image[:, :, 3]),
        }

    manifest = {
        "version": "varsity_bob_rig_completion_v1",
        "source": str(SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "guide": str(GUIDE.relative_to(ROOT)).replace("\\", "/"),
        "canvas": [source.shape[1], source.shape[0]],
        "generation": {
            "method": "built-in image generation candidates plus measured-guide warp and deterministic feature redraw",
            "face_candidate": str(FACE_CANDIDATE.relative_to(ROOT)).replace("\\", "/"),
            "back_hair_candidate": str(HAIR_CANDIDATE.relative_to(ROOT)).replace("\\", "/"),
            "direct_candidate_policy": "never place a generated full image directly; promote texture only through measured masks",
        },
        "reports": {"face": face_report, "back_hair": hair_report},
        "parts": sorted(parts, key=lambda value: value["z"]),
        "eyes": eyes,
        "mouth": {**mouth_report, "phonemes": phoneme_entries},
        "rig_hierarchy": {
            "head": [
                "010_hair_back_drawthrough",
                "060_head_face_clean",
                "ears",
                "eye_parts",
                "brows",
                "nose",
                "mouth_parts",
                "hair_side_left",
                "hair_side_right",
                "hair_front",
            ],
            "eye_order": ["sclera", "iris", "pupil", "highlight", "lower_lash", "upper_lash"],
            "mouth_order": ["inner", "teeth", "tongue", "upper_lip", "lower_lip"],
        },
        "validation": {
            "face_uses_measured_full_head_mask": True,
            "back_hair_uses_reviewed_drawthrough_mask": True,
            "source_outer_hair_restored": True,
            "front_hair_uses_continuous_coverage_mask": True,
            "front_hair_face_feature_holes_removed": True,
            "eye_parts_per_eye": 6,
            "mouth_phoneme_count": len(phoneme_entries),
            "generated_candidates_used_directly": False,
        },
    }
    (OUT / "rig_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    contact_sheet(parts)
    phoneme_sheet(phoneme_entries)
    face_layer_debug()
    print(json.dumps(manifest["validation"], ensure_ascii=False))
    print(OUT / "rig_manifest.json")


if __name__ == "__main__":
    main()
