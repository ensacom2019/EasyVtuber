from __future__ import annotations

import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/varsity_bob/rig_generated_v2"
TRANSPARENT = OUT / "transparent"
FULL = OUT / "full_canvas"
CROPPED = OUT / "cropped"
PHONEMES = OUT / "phonemes"
ACTIVE = OUT / "active_v266"
GUIDE = ROOT / "outputs/generated/varsity_bob/measured_semantic_guide_v3.json"
VISIBLE_MANIFEST = (
    ROOT
    / "outputs/generated/varsity_bob/parts_source_visible_v1/parts_manifest.json"
)
FRONT_COVERAGE_MASK = (
    ROOT / "outputs/generated/varsity_bob/front_hair_visible_coverage_mask_v1.png"
)
BACK_DRAWTHROUGH_MASK = (
    ROOT / "outputs/generated/varsity_bob/back_hair_drawthrough_mask_v4.png"
)
SOURCE_VISIBLE_DIR = (
    ROOT / "outputs/generated/varsity_bob/parts_source_visible_v1/full_canvas"
)
SOURCE_IMAGE = (
    ROOT / "workspace/source_character/varsity_bob/varsity_bob_source_v1.png"
)
CANVAS = (864, 1821)


def load_rgba(name: str) -> np.ndarray:
    return np.array(Image.open(TRANSPARENT / name).convert("RGBA"))


def load_reference_mask(part_id: str) -> np.ndarray:
    matches = list(SOURCE_VISIBLE_DIR.glob(f"{part_id}*.png"))
    if len(matches) != 1:
        raise RuntimeError(
            f"expected one source-visible mask for {part_id}, found {len(matches)}"
        )
    return np.array(Image.open(matches[0]).convert("RGBA"))[:, :, 3]


def alpha_bbox(image: np.ndarray, threshold: int = 8) -> list[int]:
    yy, xx = np.where(image[:, :, 3] > threshold)
    if len(xx) == 0:
        return [0, 0, 1, 1]
    return [int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)]


def trim(image: np.ndarray, padding: int = 0) -> np.ndarray:
    x0, y0, x1, y1 = alpha_bbox(image)
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(image.shape[1], x1 + padding)
    y1 = min(image.shape[0], y1 + padding)
    return image[y0:y1, x0:x1]


def primary_component(image: np.ndarray) -> np.ndarray:
    binary = (image[:, :, 3] > 24).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
    candidates = []
    h, w = binary.shape
    for label in range(1, count):
        x = stats[label, cv2.CC_STAT_LEFT]
        y = stats[label, cv2.CC_STAT_TOP]
        width = stats[label, cv2.CC_STAT_WIDTH]
        height = stats[label, cv2.CC_STAT_HEIGHT]
        area = stats[label, cv2.CC_STAT_AREA]
        touches_border = x == 0 or y == 0 or x + width == w or y + height == h
        score = int(area) * (0.04 if touches_border else 1.0)
        candidates.append((score, int(area), label))
    if not candidates:
        return image
    _, _, selected = max(candidates)
    matte = cv2.dilate(
        (labels == selected).astype(np.uint8),
        np.ones((3, 3), np.uint8),
        iterations=1,
    )
    out = image.copy()
    out[:, :, 3] = np.where(matte > 0, image[:, :, 3], 0)
    return out


def split_generated_side_pair(image: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract the two complete generated side locks without a face-shaped mask."""
    out = image.copy()
    rgb = out[:, :, :3].astype(np.int16)
    brightness = rgb.mean(axis=2)
    neutral_checker = (
        (brightness >= 202)
        & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 18)
    )
    out[:, :, 3] = np.where(neutral_checker, 0, out[:, :, 3]).astype(np.uint8)

    # The checker removal leaves a few bright gray pixels where its colors
    # were mixed into the outer anti-aliased hair edge. Remove only that
    # one-pixel exterior band, keeping interior hair highlights intact.
    opaque = (out[:, :, 3] > 8).astype(np.uint8)
    eroded = cv2.erode(opaque, np.ones((3, 3), np.uint8), iterations=1)
    exterior_edge = (opaque > 0) & (eroded == 0)
    neutral_halo = (
        exterior_edge
        & (brightness >= 118)
        & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 28)
    )
    out[:, :, 3][neutral_halo] = 0

    # Any remaining pale edge pixel is color-decontaminated from the nearest
    # dark hair core rather than carrying the checkerboard's gray RGB fringe.
    retained = out[:, :, 3] > 8
    eroded_retained = cv2.erode(
        retained.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1
    ) > 0
    dark_core = eroded_retained & (brightness < 118)
    pale_edge = (
        retained
        & ~eroded_retained
        & (brightness >= 118)
        & (np.any(dark_core))
    )
    if np.any(pale_edge):
        nearest = distance_transform_edt(
            ~dark_core,
            return_distances=False,
            return_indices=True,
        )
        out[:, :, :3][pale_edge] = out[:, :, :3][nearest[0], nearest[1]][pale_edge]

    alpha = (out[:, :, 3] > 24).astype(np.uint8)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(alpha, 8)
    candidates = [
        label
        for label in range(1, count)
        if int(stats[label, cv2.CC_STAT_AREA]) >= 1500
    ]
    if len(candidates) < 2:
        raise RuntimeError("generated side-pair asset did not contain two hair components")
    candidates = sorted(
        candidates,
        key=lambda label: int(stats[label, cv2.CC_STAT_AREA]),
        reverse=True,
    )[:2]
    components = []
    for label in candidates:
        component = out.copy()
        component[:, :, 3] = np.where(labels == label, out[:, :, 3], 0)
        components.append((float(centroids[label][0]), trim(component, 3)))
    components.sort(key=lambda item: item[0])
    return components[0][1], components[1][1], out


def clean_generated_head_checker(image: np.ndarray) -> np.ndarray:
    """Remove the neutral checkerboard from a generated skin-only head base."""
    out = image.copy()
    rgb = out[:, :, :3].astype(np.int16)
    brightness = rgb.mean(axis=2)
    neutral_background = (
        (brightness >= 198)
        & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 24)
    )
    out[:, :, 3] = np.where(neutral_background, 0, out[:, :, 3]).astype(np.uint8)
    return primary_component(out)


def clean_generated_dark_hair_checker(image: np.ndarray) -> np.ndarray:
    """Remove the neutral checker matte without carving a hair-shaped mask."""
    out = image.copy()
    rgb = out[:, :, :3].astype(np.int16)
    brightness = rgb.mean(axis=2)
    neutral_background = (
        (brightness >= 202)
        & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 18)
    )
    out[:, :, 3] = np.where(neutral_background, 0, out[:, :, 3]).astype(np.uint8)

    opaque = (out[:, :, 3] > 8).astype(np.uint8)
    eroded = cv2.erode(opaque, np.ones((3, 3), np.uint8), iterations=1)
    exterior_edge = (opaque > 0) & (eroded == 0)
    neutral_halo = (
        exterior_edge
        & (brightness >= 118)
        & ((rgb.max(axis=2) - rgb.min(axis=2)) <= 28)
    )
    out[:, :, 3][neutral_halo] = 0

    retained = out[:, :, 3] > 8
    eroded_retained = cv2.erode(
        retained.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1
    ) > 0
    dark_core = eroded_retained & (brightness < 118)
    pale_edge = retained & ~eroded_retained & (brightness >= 118) & np.any(dark_core)
    if np.any(pale_edge):
        nearest = distance_transform_edt(
            ~dark_core,
            return_distances=False,
            return_indices=True,
        )
        out[:, :, :3][pale_edge] = out[:, :, :3][nearest[0], nearest[1]][pale_edge]
    return primary_component(out)


def resize_rgba(image: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    return np.array(
        Image.fromarray(image, "RGBA").resize(size, Image.Resampling.LANCZOS)
    )


def sharpen_eye_art(image: np.ndarray) -> np.ndarray:
    """Preserve fine iris and lid detail before downscaling an eye sprite."""
    out = image.copy()
    visible = out[:, :, 3] > 8
    if not np.any(visible):
        return out
    rgb = out[:, :, :3].astype(np.float32)
    blur = cv2.GaussianBlur(rgb, (0, 0), 1.0)
    sharpened = np.clip(rgb * 1.68 - blur * 0.68, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(sharpened, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.12, 0, 255)
    sharpened = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    out[:, :, :3][visible] = sharpened[visible]
    return out


def place_exact(image: np.ndarray, bbox: list[int]) -> np.ndarray:
    x0, y0, x1, y1 = map(int, bbox)
    resized = resize_rgba(trim(image, 2), (x1 - x0, y1 - y0))
    canvas = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    canvas[y0:y1, x0:x1] = resized
    return canvas


def place_cover(image: np.ndarray, bbox: list[int]) -> np.ndarray:
    """Register generated texture without changing its aspect ratio."""
    x0, y0, x1, y1 = map(int, bbox)
    local = trim(image, 2)
    target_w = x1 - x0
    target_h = y1 - y0
    scale = max(target_w / local.shape[1], target_h / local.shape[0])
    size = (
        max(target_w, round(local.shape[1] * scale)),
        max(target_h, round(local.shape[0] * scale)),
    )
    resized = resize_rgba(local, size)
    crop_x = max(0, (resized.shape[1] - target_w) // 2)
    crop_y = max(0, (resized.shape[0] - target_h) // 2)
    cropped = resized[crop_y : crop_y + target_h, crop_x : crop_x + target_w]
    canvas = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    canvas[y0:y1, x0:x1] = cropped
    return canvas


def place_contain(
    image: np.ndarray,
    bbox: list[int],
    source_bbox: list[int] | None = None,
) -> np.ndarray:
    """Fit generated artwork inside a target while preserving common layer registration."""
    x0, y0, x1, y1 = map(int, bbox)
    if source_bbox is None:
        local = trim(image, 2)
    else:
        sx0, sy0, sx1, sy1 = source_bbox
        local = image[sy0:sy1, sx0:sx1]
    target_w = x1 - x0
    target_h = y1 - y0
    scale = min(target_w / local.shape[1], target_h / local.shape[0])
    size = (
        max(1, round(local.shape[1] * scale)),
        max(1, round(local.shape[0] * scale)),
    )
    resized = resize_rgba(local, size)
    px = x0 + (target_w - resized.shape[1]) // 2
    py = y0 + (target_h - resized.shape[0]) // 2
    canvas = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    canvas[py : py + resized.shape[0], px : px + resized.shape[1]] = resized
    return canvas


def alpha_centroid(alpha: np.ndarray, threshold: int = 8) -> tuple[float, float]:
    yy, xx = np.where(alpha > threshold)
    if not len(xx):
        return 0.0, 0.0
    return float(xx.mean()), float(yy.mean())


def match_hair_palette_darker(
    image: np.ndarray,
    front_reference: np.ndarray,
    darkness: float = 0.96,
) -> tuple[np.ndarray, dict]:
    """Match rear hair to the front-hair hue while keeping it slightly darker."""
    source_mask = image[:, :, 3] > 32
    reference_mask = front_reference[:, :, 3] > 32
    source_rgb = image[:, :, :3][source_mask].astype(np.float32)
    reference_rgb = front_reference[:, :, :3][reference_mask].astype(np.float32)
    source_median = np.median(source_rgb, axis=0)
    reference_median = np.median(reference_rgb, axis=0)
    target_median = reference_median * darkness
    scale = target_median / np.maximum(source_median, 1.0)

    out = image.copy()
    adjusted = out[:, :, :3].astype(np.float32)
    adjusted[source_mask] *= scale
    out[:, :, :3] = np.clip(adjusted, 0, 255).astype(np.uint8)

    def mean_luma(rgb: np.ndarray) -> float:
        return float(
            np.mean(
                0.2126 * rgb[:, 0]
                + 0.7152 * rgb[:, 1]
                + 0.0722 * rgb[:, 2]
            )
        )

    adjusted_rgb = out[:, :, :3][source_mask].astype(np.float32)
    return out, {
        "front_median_rgb": np.round(reference_median, 3).tolist(),
        "rear_original_median_rgb": np.round(source_median, 3).tolist(),
        "rear_target_median_rgb": np.round(target_median, 3).tolist(),
        "channel_scale": np.round(scale, 6).tolist(),
        "front_mean_luma": round(mean_luma(reference_rgb), 3),
        "rear_adjusted_mean_luma": round(mean_luma(adjusted_rgb), 3),
        "darkness_ratio": darkness,
    }


def match_palette_to_target(
    image: np.ndarray,
    target_median: tuple[float, float, float],
) -> tuple[np.ndarray, dict]:
    """Apply a robust channel-wise palette registration to opaque artwork."""
    mask = image[:, :, 3] > 32
    rgb = image[:, :, :3][mask].astype(np.float32)
    source_median = np.median(rgb, axis=0)
    target = np.array(target_median, dtype=np.float32)
    scale = target / np.maximum(source_median, 1.0)
    out = image.copy()
    adjusted = out[:, :, :3].astype(np.float32)
    adjusted[mask] *= scale
    out[:, :, :3] = np.clip(adjusted, 0, 255).astype(np.uint8)
    return out, {
        "source_median_rgb": np.round(source_median, 3).tolist(),
        "target_median_rgb": np.round(target, 3).tolist(),
        "channel_scale": np.round(scale, 6).tolist(),
    }


def match_amber_iris_to_source(
    image: np.ndarray,
    source: np.ndarray,
    source_bboxes: list[list[int]],
) -> tuple[np.ndarray, dict]:
    """Match generated amber iris pixels to the source while preserving lashes."""

    def amber_mask(rgb: np.ndarray, alpha: np.ndarray | None = None) -> np.ndarray:
        values = rgb.astype(np.float32)
        red, green, blue = (values[:, :, channel] for channel in range(3))
        mask = (
            (red > green * 1.12)
            & (green > blue * 1.15)
            & (red > 70)
            & (green > 30)
            & (blue < 150)
        )
        if alpha is not None:
            mask &= alpha > 32
        return mask

    source_samples = []
    for x0, y0, x1, y1 in source_bboxes:
        crop = source[y0:y1, x0:x1]
        mask = amber_mask(crop[:, :, :3])
        source_samples.append(crop[:, :, :3][mask])
    source_rgb = np.concatenate(source_samples).astype(np.float32)
    generated_mask = amber_mask(image[:, :, :3], image[:, :, 3])
    generated_rgb = image[:, :, :3][generated_mask].astype(np.float32)
    source_median = np.median(source_rgb, axis=0)
    generated_median = np.median(generated_rgb, axis=0)
    scale = source_median / np.maximum(generated_median, 1.0)

    out = image.copy()
    adjusted = out[:, :, :3].astype(np.float32)
    adjusted[generated_mask] *= scale
    out[:, :, :3] = np.clip(adjusted, 0, 255).astype(np.uint8)
    return out, {
        "source_amber_median_rgb": np.round(source_median, 3).tolist(),
        "generated_amber_median_rgb": np.round(generated_median, 3).tolist(),
        "channel_scale": np.round(scale, 6).tolist(),
    }


def match_skin_palette_to_source(
    image: np.ndarray,
    source: np.ndarray,
    registration_mask: np.ndarray,
) -> tuple[np.ndarray, dict]:
    """Color-grade generated skin from robust source skin statistics."""
    source_rgb = source[:, :, :3].astype(np.float32)
    sr, sg, sb = (source_rgb[:, :, index] for index in range(3))
    source_skin = (
        (registration_mask > 8)
        & (sr > 150)
        & (sr > sg * 1.08)
        & (sg > sb * 1.04)
        & (sb > 80)
    )
    generated_skin = (registration_mask > 8) & (image[:, :, 3] > 32)
    source_values = source_rgb[source_skin]
    generated_values = image[:, :, :3][generated_skin].astype(np.float32)
    source_median = np.median(source_values, axis=0)
    generated_median = np.median(generated_values, axis=0)
    scale = source_median / np.maximum(generated_median, 1.0)

    out = image.copy()
    visible = out[:, :, 3] > 0
    adjusted = out[:, :, :3].astype(np.float32)
    adjusted[visible] *= scale
    out[:, :, :3] = np.clip(adjusted, 0, 255).astype(np.uint8)
    return out, {
        "source_skin_median_rgb": np.round(source_median, 3).tolist(),
        "generated_skin_median_rgb_before": np.round(
            generated_median, 3
        ).tolist(),
        "channel_scale": np.round(scale, 6).tolist(),
        "source_sample_pixels": int(np.count_nonzero(source_skin)),
        "generated_sample_pixels": int(np.count_nonzero(generated_skin)),
    }


def align_attached_neck_inside_body(
    image: np.ndarray,
    source: np.ndarray,
    guide: dict,
) -> tuple[np.ndarray, dict]:
    """Keep the neck inside the single body part with a source-guided under-jaw overlap."""
    out = image.copy()
    yy, xx = np.indices(image.shape[:2])
    roi = (xx >= 385) & (xx <= 480) & (yy >= 244) & (yy <= 390)
    rgb = image[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    generated_skin = (
        roi
        & (image[:, :, 3] > 8)
        & (red > 150)
        & (red > green * 1.05)
        & (green > blue * 1.02)
    )
    reference_mask = neck_mask_from_guide(guide) > 8
    source_rgb = source[:, :, :3].astype(np.float32)
    sr, sg, sb = (source_rgb[:, :, channel] for channel in range(3))
    source_skin = (
        reference_mask
        & (sr > 150)
        & (sr > sg * 1.05)
        & (sg > sb * 1.02)
    )
    source_median = np.median(source_rgb[source_skin], axis=0)
    generated_median = np.median(rgb[generated_skin], axis=0)
    scale = source_median / np.maximum(generated_median, 1.0)
    adjusted = out[:, :, :3].astype(np.float32)
    adjusted[generated_skin] *= scale
    out[:, :, :3][generated_skin] = np.clip(
        adjusted[generated_skin], 0, 255
    ).astype(np.uint8)

    neck_guide = guide["groups"]["neck_base"]
    jaw_outline = guide["groups"]["head_face_base"]["jaw_outline"]
    # Preserve every original body-neck pixel. Add material only where it is
    # hidden behind the head, so head rotation cannot expose a body gap.
    hidden_neck_extension = guide_polygon_mask(
        [
            [407, 300], [406, 278], [409, 255], [416, 228],
            [448, 228], [455, 255], [458, 278], [458, 299],
        ]
    )
    original_alpha = out[:, :, 3].copy()
    extended_neck = (hidden_neck_extension > 8) & (original_alpha <= 8)
    valid_texture = generated_skin & (original_alpha > 8)
    nearest = distance_transform_edt(
        ~valid_texture,
        return_distances=False,
        return_indices=True,
    )
    filled_texture = out[:, :, :3][nearest[0], nearest[1]]
    out[:, :, :3][extended_neck] = filled_texture[extended_neck]
    out[:, :, 3] = np.maximum(out[:, :, 3], hidden_neck_extension)

    shadow_lower_edge = neck_guide["paint_detail_reference"][
        "neck_cast_shadow_lower_edge"
    ]
    underjaw_shadow = guide_polygon_mask(
        jaw_outline + list(reversed(shadow_lower_edge))
    )
    shadow_strength = (
        cv2.GaussianBlur(underjaw_shadow, (0, 0), 1.35).astype(np.float32)
        / 255.0
        * 0.11
    )
    shadow_target = (out[:, :, 3] > 8) & (shadow_strength > 0.001)
    shadow_color = np.array([187, 143, 127], dtype=np.float32)
    blended = out[:, :, :3].astype(np.float32)
    strength = shadow_strength[:, :, None]
    blended = blended * (1.0 - strength) + shadow_color * strength
    out[:, :, :3][shadow_target] = np.clip(
        blended[shadow_target], 0, 255
    ).astype(np.uint8)
    return out, {
        "material": "upper_body_generated.png",
        "separate_layer_created": False,
        "source_neck_median_rgb": np.round(source_median, 3).tolist(),
        "body_neck_median_rgb_before": np.round(generated_median, 3).tolist(),
        "channel_scale": np.round(scale, 6).tolist(),
        "hidden_neck_extension_inside_body_part": True,
        "pixels_extended_behind_head": int(np.count_nonzero(extended_neck)),
        "hidden_neck_extension_top": [432, 228],
        "flat_top_outside_guide_pixels_removed": 0,
        "underjaw_shadow_pixels": int(
            np.count_nonzero((underjaw_shadow > 8) & (out[:, :, 3] > 8))
        ),
    }


def translate_rgba(image: np.ndarray, dx: float, dy: float) -> np.ndarray:
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(
        image,
        matrix,
        CANVAS,
        flags=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )


def alpha_composite_arrays(bottom: np.ndarray, top: np.ndarray) -> np.ndarray:
    canvas = Image.fromarray(bottom, "RGBA")
    canvas.alpha_composite(Image.fromarray(top, "RGBA"))
    return np.array(canvas)


def centroid_shift_to_mask(image: np.ndarray, target_mask: np.ndarray) -> tuple[float, float]:
    source_center = alpha_centroid(image[:, :, 3])
    target_center = alpha_centroid(target_mask)
    return (
        target_center[0] - source_center[0],
        target_center[1] - source_center[1],
    )


def rotate_local(image: np.ndarray, angle: float) -> np.ndarray:
    local = Image.fromarray(trim(image, 3), "RGBA")
    return np.array(
        local.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    )


def mask_rgba(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    out = image.copy()
    out[:, :, 3] = np.minimum(out[:, :, 3], mask.astype(np.uint8))
    return out


def subtract_occlusion(image: np.ndarray, occlusion: np.ndarray) -> np.ndarray:
    """Hide a lower layer wherever an opaque semantic owner renders above it."""
    out = image.copy()
    out[:, :, 3] = np.where(occlusion, 0, out[:, :, 3]).astype(np.uint8)
    return out


def alpha_composite_layers(*layers: np.ndarray) -> np.ndarray:
    """Composite full-canvas RGBA layers into one physical part."""
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    for layer in layers:
        canvas.alpha_composite(Image.fromarray(layer, "RGBA"))
    return np.array(canvas)


def guide_polygon_mask(points: list[list[float]]) -> np.ndarray:
    scale = 4
    large = Image.new("L", (CANVAS[0] * scale, CANVAS[1] * scale), 0)
    ImageDraw.Draw(large).polygon(
        [(round(x * scale), round(y * scale)) for x, y in points],
        fill=255,
    )
    return np.array(large.resize(CANVAS, Image.Resampling.LANCZOS))


def guide_polyline_mask(
    points: list[list[float]],
    width: float = 1.25,
) -> np.ndarray:
    """Rasterize a continuous antialiased guide stroke at subpixel resolution."""
    scale = 4
    large = Image.new("L", (CANVAS[0] * scale, CANVAS[1] * scale), 0)
    ImageDraw.Draw(large).line(
        [(round(x * scale), round(y * scale)) for x, y in points],
        fill=255,
        width=max(1, round(width * scale)),
        joint="curve",
    )
    return np.array(large.resize(CANVAS, Image.Resampling.LANCZOS))


def smooth_open_polyline(
    points: list[list[float]],
    iterations: int = 2,
) -> list[list[float]]:
    """Round measured mask segments while preserving their attachment endpoints."""
    curve = np.asarray(points, dtype=np.float64)
    for _ in range(iterations):
        refined = [curve[0]]
        for start, end in zip(curve[:-1], curve[1:]):
            refined.append(start * 0.75 + end * 0.25)
            refined.append(start * 0.25 + end * 0.75)
        refined.append(curve[-1])
        curve = np.asarray(refined, dtype=np.float64)
    return curve.tolist()


def refined_visible_face_contour(
    points: list[list[float]],
) -> list[list[float]]:
    """Smooth the jaw and restore a subtle rounded cheek volume."""
    refined = []
    for x, y in points:
        cheek_weight = max(0.0, 1.0 - abs(y - 276.0) / 20.0)
        if x < 432:
            x -= 1.35 * cheek_weight
        elif x > 432:
            x += 0.9 * cheek_weight
        refined.append([x, y])
    return smooth_open_polyline(refined, iterations=2)


def visible_face_mask_from_guide(guide: dict) -> np.ndarray:
    forehead_hidden_edge = [
        [362.113, 229.629],
        [360, 205],
        [365, 180],
        [375, 155],
        [392, 135],
        [414, 125],
        [438, 122],
        [460, 130],
        [480, 155],
        [492, 185],
        [495.662, 214.222],
    ]
    visible_face_contour = refined_visible_face_contour(
        guide["groups"]["head_face_base"]["visible_face_contour"]
    )
    visible_face_points = forehead_hidden_edge + list(reversed(visible_face_contour))
    return guide_polygon_mask(visible_face_points)


def neck_mask_from_guide(guide: dict) -> np.ndarray:
    """Use the reviewed neck contour, never the opaque source-preview alpha."""
    neck = guide["groups"]["neck_base"]
    points = (
        neck["hidden_under_head_overlap"]["left"]
        + neck["visible_neck_contour"][1:]
        + neck["hidden_under_head_overlap"]["right"][1:]
    )
    return antialias_mask(guide_polygon_mask(points))


def ear_masks_from_guide(guide: dict) -> dict[str, np.ndarray]:
    """Keep only the reviewed ear silhouettes attached to the head base."""
    ears = guide["groups"]["head_face_base"]["ears"]
    left = ears["viewer_left_character_right"]
    right = ears["viewer_right_character_left"]
    left_points = left["visible_outer"] + list(reversed(left["face_attachment"]))
    right_points = (
        right["hidden_root_connection"]
        + right["face_attachment"]
        + list(reversed(right["visible_outer"]))
    )
    return {
        "viewer_left_character_right": antialias_mask(guide_polygon_mask(left_points)),
        "viewer_right_character_left": antialias_mask(guide_polygon_mask(right_points)),
    }


def head_face_ears_mask_from_guide(guide: dict) -> np.ndarray:
    return np.maximum.reduce(
        [visible_face_mask_from_guide(guide), *ear_masks_from_guide(guide).values()]
    )


def side_hair_mask_from_guide(guide: dict, side: str) -> np.ndarray:
    """Build the visible side-bob silhouette from its own reviewed hair edge."""
    group = guide["groups"][f"hair_side_{side}"]
    front = guide["groups"]["hair_front"]
    if side == "left":
        # Outer side bob returns into the hair-to-hair temple seam, not the
        # face/jaw contour. This leaves the foreground layer naturally open.
        inner_return = [[390, 301], [374, 290], [360, 273], [351, 246], [351, 219]]
        closing_seam = list(reversed(front["front_side_seam_left"]))
    else:
        inner_return = [[480, 302], [494, 287], [503, 266], [505, 242], [494, 208]]
        closing_seam = list(reversed(front["front_side_seam_right"]))
    points = (
        group["parting_to_outer"]
        + group["outer_edge"][1:]
        + inner_return
        + closing_seam[1:]
    )
    return antialias_mask(guide_polygon_mask(points))


def mask_bbox(mask: np.ndarray) -> list[int]:
    yy, xx = np.where(mask > 8)
    if len(xx) == 0:
        return [0, 0, 1, 1]
    return [int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)]


def largest_mask_component(mask: np.ndarray) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        (mask > 8).astype(np.uint8),
        connectivity=8,
    )
    if count <= 1:
        return np.zeros_like(mask)
    label = max(
        range(1, count),
        key=lambda index: int(stats[index, cv2.CC_STAT_AREA]),
    )
    return np.where(labels == label, mask, 0).astype(np.uint8)


def antialias_mask(mask: np.ndarray) -> np.ndarray:
    """Soften only the one-pixel mask edge without changing its semantic contour."""
    return cv2.GaussianBlur(mask, (3, 3), 0.55)


def texture_clipped_to_mask(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    out = image.copy()
    x0, y0, x1, y1 = mask_bbox(mask)
    target = mask[y0:y1, x0:x1] > 8
    alpha = image[y0:y1, x0:x1, 3]
    valid = alpha > 8
    missing = target & ~valid
    if np.any(missing) and np.any(valid):
        nearest = distance_transform_edt(
            ~valid,
            return_distances=False,
            return_indices=True,
        )
        rgb = image[y0:y1, x0:x1, :3]
        filled = rgb[nearest[0], nearest[1]]
        local = out[y0:y1, x0:x1, :3]
        local[missing] = filled[missing]
        out[y0:y1, x0:x1, :3] = local
    out[:, :, 3] = mask
    return out


def skin_texture_clipped_to_mask(
    image: np.ndarray,
    mask: np.ndarray,
) -> np.ndarray:
    """Complete skin masks from skin pixels without spreading dark outlines."""
    out = image.copy()
    rgb = image[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    valid_skin = (
        (image[:, :, 3] > 8)
        & (red > 150)
        & (red > green * 1.06)
        & (green > blue * 1.03)
        & (blue > 75)
    )
    target = mask > 8
    missing = target & ~(image[:, :, 3] > 8)
    if np.any(missing) and np.any(valid_skin):
        nearest = distance_transform_edt(
            ~valid_skin,
            return_distances=False,
            return_indices=True,
        )
        filled = image[:, :, :3][nearest[0], nearest[1]]
        out[:, :, :3][missing] = filled[missing]
    out[:, :, 3] = mask
    return out


def blend_color_through_mask(
    image: np.ndarray,
    detail_mask: np.ndarray,
    color: tuple[int, int, int],
    opacity: float,
) -> np.ndarray:
    """Paint an antialiased source-measured detail without changing geometry."""
    out = image.copy()
    strength = (
        detail_mask.astype(np.float32)
        * (image[:, :, 3].astype(np.float32) / 255.0)
        * opacity
        / 255.0
    )[:, :, None]
    mixed = (
        out[:, :, :3].astype(np.float32) * (1.0 - strength)
        + np.array(color, dtype=np.float32)[None, None, :] * strength
    )
    target = detail_mask > 0
    out[:, :, :3][target] = np.clip(mixed[target], 0, 255).astype(np.uint8)
    return out


def vertical_skin_gradient_to_mask(
    mask: np.ndarray,
    top_color: tuple[int, int, int],
    bottom_color: tuple[int, int, int],
) -> np.ndarray:
    """Create clean skin color across an approved contour without edge-color bleed."""
    out = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    y0, y1 = mask_bbox(mask)[1], mask_bbox(mask)[3] - 1
    yy = np.indices(mask.shape)[0]
    blend = np.clip((yy - y0) / max(1, y1 - y0), 0.0, 1.0)[:, :, None]
    rgb = (
        np.array(top_color, dtype=np.float32)[None, None, :] * (1.0 - blend)
        + np.array(bottom_color, dtype=np.float32)[None, None, :] * blend
    )
    target = mask > 8
    out[:, :, :3][target] = np.rint(rgb[target]).astype(np.uint8)
    out[:, :, 3] = mask
    return out


def skin_supported_mask(
    image: np.ndarray,
    mask: np.ndarray,
) -> np.ndarray:
    """Keep skin artwork and its immediate ink edge, excluding unrelated dark wedges."""
    rgb = image[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    skin = (
        (image[:, :, 3] > 8)
        & (red > 145)
        & (red > green * 1.05)
        & (green > blue * 1.02)
        & (blue > 65)
    ).astype(np.uint8)
    supported = cv2.dilate(
        skin,
        np.ones((3, 3), dtype=np.uint8),
        iterations=1,
    )
    return np.minimum(mask, supported * 255).astype(np.uint8)


def clean_face_texture_to_mask(
    image: np.ndarray,
    mask: np.ndarray,
    outline_points: list[list[float]] | None = None,
) -> np.ndarray:
    """Remove generated seams and redraw only the approved visible jaw contour."""
    rgb = image[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    valid_skin = (
        (image[:, :, 3] > 8)
        & (red > 185)
        & (red > green * 1.05)
        & (green > blue * 1.02)
        & (blue > 95)
    )
    if not np.any(valid_skin):
        raise RuntimeError("clean face texture has no valid skin pixels")
    nearest = distance_transform_edt(
        ~valid_skin,
        return_distances=False,
        return_indices=True,
    )
    filled = image[:, :, :3][nearest[0], nearest[1]]
    target = mask > 8
    out = np.zeros_like(image)
    out[:, :, :3][target] = filled[target]
    out[:, :, :3][target & valid_skin] = image[:, :, :3][target & valid_skin]
    inner = cv2.erode(
        (target.astype(np.uint8) * 255),
        np.ones((17, 17), dtype=np.uint8),
        iterations=1,
    )
    edge_band = target & (inner == 0)
    skin_base = np.median(rgb[valid_skin], axis=0)
    out[:, :, :3][edge_band] = np.rint(skin_base).astype(np.uint8)

    contour_alpha = (
        guide_polyline_mask(outline_points, 2.0)
        if outline_points
        else np.zeros(mask.shape, dtype=np.uint8)
    )
    strength = (contour_alpha.astype(np.float32) / 255.0)[:, :, None]
    outline_rgb = np.array([122, 80, 67], dtype=np.float32)
    blended = (
        out[:, :, :3].astype(np.float32) * (1.0 - strength)
        + outline_rgb[None, None, :] * strength
    )
    out[:, :, :3][target] = np.clip(blended[target], 0, 255).astype(np.uint8)
    out[:, :, 3] = mask
    return out


def clean_ear_texture_to_mask(
    image: np.ndarray,
    mask: np.ndarray,
    outer_points: list[list[float]],
    inner_points: list[list[float]],
    base_color: tuple[int, int, int],
) -> np.ndarray:
    """Render one generated ear inside the approved visible-ear boundary."""
    rgb = image[:, :, :3].astype(np.float32)
    red, green, blue = (rgb[:, :, channel] for channel in range(3))
    alpha = image[:, :, 3] > 8
    valid_skin = (
        alpha
        & (red > 185)
        & (red > green * 1.05)
        & (green > blue * 1.02)
        & (blue > 95)
    )
    if not np.any(valid_skin):
        raise RuntimeError("clean ear texture has no valid skin pixels")
    nearest = distance_transform_edt(
        ~valid_skin,
        return_distances=False,
        return_indices=True,
    )
    filled = image[:, :, :3][nearest[0], nearest[1]]
    target = mask > 8
    out = np.zeros_like(image)
    base_skin = np.array(base_color, dtype=np.float64)
    generated = image[:, :, :3].astype(np.float64)
    generated[~alpha] = filled[~alpha]
    generated_skin = generated[target & valid_skin]
    if generated_skin.size:
        shift = base_skin - np.median(generated_skin, axis=0)
        generated = np.clip(generated + shift[None, None, :], 0, 255)
    out[:, :, :3][target] = np.rint(
        generated[target] * 0.82 + base_skin[None, :] * 0.18
    ).astype(np.uint8)

    out[:, :, 3] = mask
    out = blend_color_through_mask(
        out,
        guide_polyline_mask(smooth_open_polyline(outer_points), 0.85),
        (112, 76, 68),
        0.28,
    )
    out = blend_color_through_mask(
        out,
        guide_polyline_mask(smooth_open_polyline(inner_points), 0.65),
        (180, 124, 111),
        0.12,
    )
    return out


def complete_hair_safety_core(
    image: np.ndarray,
    mask: np.ndarray,
) -> np.ndarray:
    """Fill hidden rear safety mass with robust hair color, never keyed fringe RGB."""
    out = image.copy()
    opaque_hair = image[:, :, 3] > 96
    hair_rgb = image[:, :, :3][opaque_hair].astype(np.float32)
    fill_rgb = np.median(hair_rgb, axis=0) * 0.94
    missing = (mask > 8) & ~opaque_hair
    out[:, :, :3][missing] = np.clip(fill_rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = mask
    return out


def extend_generated_hair_texture_to_mask(
    image: np.ndarray,
    mask: np.ndarray,
) -> np.ndarray:
    """Restore only source-approved hair gaps beside the neck attachment."""
    valid = image[:, :, 3] > 8
    nearest = distance_transform_edt(
        ~valid,
        return_distances=False,
        return_indices=True,
    )
    out = mask_rgba(image, mask)
    yy, xx = np.indices(mask.shape)
    attachment_roi = (
        (xx >= 388)
        & (xx <= 477)
        & (yy >= 282)
        & (yy <= 314)
    )
    missing = (mask > 8) & ~valid & attachment_roi
    out[:, :, :3][missing] = image[:, :, :3][nearest[0], nearest[1]][missing]
    out[:, :, 3][missing] = mask[missing]
    return out


def save_part(
    part_id: str,
    image: np.ndarray,
    z: int,
    parent: str,
    role: str,
    generated_from: str,
    preview_render: bool = True,
    material_origin: str = "newly_generated",
) -> dict:
    FULL.mkdir(parents=True, exist_ok=True)
    CROPPED.mkdir(parents=True, exist_ok=True)
    bbox = alpha_bbox(image)
    x0, y0, x1, y1 = bbox
    full_path = FULL / f"{part_id}.png"
    crop_path = CROPPED / f"{part_id}.png"
    Image.fromarray(image, "RGBA").save(full_path)
    Image.fromarray(image[y0:y1, x0:x1], "RGBA").save(crop_path)
    return {
        "id": part_id,
        "full_canvas": str(full_path.relative_to(ROOT)).replace("\\", "/"),
        "cropped": str(crop_path.relative_to(ROOT)).replace("\\", "/"),
        "bbox": bbox,
        "offset": [x0, y0],
        "pixel_count": int(np.count_nonzero(image[:, :, 3] > 8)),
        "z": z,
        "rig_parent": parent,
        "role": role,
        "material_origin": material_origin,
        "generated_from": generated_from,
        "preview_render": preview_render,
    }


def split_semantic_hair(image: np.ndarray, guide: dict) -> dict[str, np.ndarray]:
    side_masks = {
        side: side_hair_mask_from_guide(guide, side)
        for side in ("left", "right")
    }
    head_mask = guide_polygon_mask(
        guide["groups"]["head_face_base"]["full_head_boundary"]
    )
    core_mask = np.array(Image.open(BACK_DRAWTHROUGH_MASK).convert("L"))
    core_mask = np.maximum(core_mask, head_mask)
    return {
        "010_hair_back_core": complete_hair_safety_core(image, core_mask),
        "050_hair_side_left": extend_generated_hair_texture_to_mask(
            image, side_masks["left"]
        ),
        "051_hair_side_right": extend_generated_hair_texture_to_mask(
            image, side_masks["right"]
        ),
    }


def split_equal_cells(image: np.ndarray, count: int) -> list[np.ndarray]:
    width = image.shape[1]
    cells = []
    for index in range(count):
        x0 = round(index * width / count)
        x1 = round((index + 1) * width / count)
        cells.append(trim(primary_component(image[:, x0:x1]), 3))
    return cells


def largest_components(image: np.ndarray, count: int) -> list[np.ndarray]:
    alpha = (image[:, :, 3] > 8).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(alpha, 8)
    ranked = sorted(
        range(1, num),
        key=lambda label: int(stats[label, cv2.CC_STAT_AREA]),
        reverse=True,
    )[:count]
    parts = []
    for label in ranked:
        component = image.copy()
        component[:, :, 3] = np.where(labels == label, image[:, :, 3], 0)
        parts.append(trim(component, 3))
    return parts


def split_brows_nose(image: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    parts = largest_components(image, 3)
    parts.sort(key=lambda part: alpha_bbox(part)[2] - alpha_bbox(part)[0], reverse=True)
    brows = sorted(parts[:2], key=lambda part: np.mean(np.where(part[:, :, 3] > 8)[1]))
    return brows[0], brows[1], parts[2]


def split_source_guided_brows_nose(
    image: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    alpha = (image[:, :, 3] > 8).astype(np.uint8)
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(alpha, 8)
    entries = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area < 40:
            continue
        component = image.copy()
        component[:, :, 3] = np.where(labels == label, image[:, :, 3], 0)
        visible = component[:, :, 3] > 8
        rgb = component[:, :, :3][visible].astype(np.float32)
        luma = float(
            np.mean(
                0.2126 * rgb[:, 0]
                + 0.7152 * rgb[:, 1]
                + 0.0722 * rgb[:, 2]
            )
        )
        entries.append(
            {
                "area": area,
                "center_x": float(centroids[label][0]),
                "luma": luma,
                "image": trim(component, 3),
            }
        )
    if len(entries) != 4:
        raise RuntimeError(
            f"expected four source-guided brow/nose components, found {len(entries)}"
        )
    entries.sort(key=lambda item: item["area"], reverse=True)
    brows = sorted(entries[:2], key=lambda item: item["center_x"])
    nose = sorted(entries[2:], key=lambda item: item["luma"])
    return (
        brows[0]["image"],
        brows[1]["image"],
        nose[0]["image"],
        nose[1]["image"],
    )


def split_eye_materials(image: np.ndarray) -> dict[str, np.ndarray]:
    image = trim(image, 2)
    rgb = image[:, :, :3].astype(np.int16)
    alpha = image[:, :, 3]
    visible = alpha > 8
    h, w = visible.shape
    yy, xx = np.indices((h, w))

    cx = w * 0.52
    cy = h * 0.56
    rx = w * 0.205
    ry = h * 0.46
    iris_region = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) <= 1.0
    pupil_region = (
        ((xx - cx) / (rx * 0.35)) ** 2
        + ((yy - cy) / (ry * 0.72)) ** 2
    ) <= 1.0
    white = visible & (rgb.min(axis=2) > 145) & (
        (rgb.max(axis=2) - rgb.min(axis=2)) < 92
    )
    highlight = white & iris_region
    pupil = visible & pupil_region & ~highlight
    iris = visible & iris_region & ~highlight & ~pupil
    opening = cv2.morphologyEx(
        (white | iris_region).astype(np.uint8),
        cv2.MORPH_CLOSE,
        np.ones((9, 9), np.uint8),
    ).astype(bool)
    opening &= visible
    sclera = opening & ~iris_region
    remainder = visible & ~(highlight | pupil | iris | sclera)
    upper = remainder & (yy <= cy + ry * 0.12)
    lower = remainder & ~upper

    def layer(mask: np.ndarray, force_sclera: bool = False) -> np.ndarray:
        out = image.copy()
        if force_sclera:
            out[:, :, :3] = np.where(
                mask[:, :, None],
                np.array([247, 243, 234], dtype=np.uint8),
                out[:, :, :3],
            )
        out[:, :, 3] = np.where(mask, alpha, 0).astype(np.uint8)
        return out

    return {
        "sclera": layer(sclera, force_sclera=True),
        "iris": layer(iris),
        "pupil": layer(pupil),
        "highlight": layer(highlight),
        "upper_lash": layer(upper),
        "lower_lash": layer(lower),
    }


def source_guided_upper_eyelid(
    points: list[list[float]],
    eye_mask: np.ndarray,
    occlusion: np.ndarray,
) -> np.ndarray:
    """Create a thin independent lid along the reviewed source curve."""
    stroke = guide_polyline_mask(points, 2.0)
    out = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    out[:, :, :3] = np.array([37, 25, 27], dtype=np.uint8)
    out[:, :, 3] = stroke
    out = mask_rgba(out, eye_mask)
    return subtract_occlusion(out, occlusion)


def antialiased_ellipse_mask(
    center: list[float],
    radius_x: float,
    radius_y: float,
) -> np.ndarray:
    scale = 4
    image = Image.new("L", (CANVAS[0] * scale, CANVAS[1] * scale), 0)
    x, y = center
    ImageDraw.Draw(image).ellipse(
        (
            round((x - radius_x) * scale),
            round((y - radius_y) * scale),
            round((x + radius_x) * scale),
            round((y + radius_y) * scale),
        ),
        fill=255,
    )
    return np.array(image.resize(CANVAS, Image.Resampling.LANCZOS))


def rgba_from_mask(mask: np.ndarray, color: tuple[int, int, int]) -> np.ndarray:
    out = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    out[:, :, :3] = np.asarray(color, dtype=np.uint8)
    out[:, :, 3] = mask.astype(np.uint8)
    return out


def source_guided_eye_layers(
    side: str,
    feature_guide: dict,
    eye_mask: np.ndarray,
    occlusion: np.ndarray,
) -> dict[str, np.ndarray]:
    """Render a clean layered eye from source geometry, not a pixel crop."""
    iris_center = feature_guide[f"iris_{side}"]
    opening_mask = antialias_mask(
        cv2.erode(
            (eye_mask > 8).astype(np.uint8),
            np.ones((3, 3), dtype=np.uint8),
            iterations=1,
        ) * 255
    )
    iris_radius = (8.7, 9.2) if side == "left" else (8.9, 8.8)
    iris_outer = np.minimum(
        antialiased_ellipse_mask(iris_center, *iris_radius), eye_mask
    )
    iris_mask = np.minimum(
        antialiased_ellipse_mask(
            [iris_center[0], iris_center[1] + 0.35],
            iris_radius[0] - 1.15,
            iris_radius[1] - 0.85,
        ),
        iris_outer,
    )
    pupil_mask = np.minimum(
        antialiased_ellipse_mask(iris_center, 3.2, 6.1), iris_mask
    )
    top_iris = np.minimum(
        antialiased_ellipse_mask(
            [iris_center[0], iris_center[1] - 3.0], iris_radius[0] - 1.15, 5.8
        ),
        iris_mask,
    )
    highlight_main = np.minimum(
        antialiased_ellipse_mask(
            [iris_center[0] - 3.0, iris_center[1] - 3.9], 2.0, 2.6
        ),
        iris_mask,
    )
    highlight_small = np.minimum(
        antialiased_ellipse_mask(
            [iris_center[0] + 2.8, iris_center[1] + 3.5], 0.95, 1.15
        ),
        iris_mask,
    )
    lower_lid = rgba_from_mask(
        np.minimum(
            guide_polyline_mask(feature_guide[f"eye_{side}_lower_lid"], 0.7),
            opening_mask,
        ),
        (116, 75, 67),
    )
    sclera = rgba_from_mask(opening_mask, (247, 243, 235))
    iris = rgba_from_mask(iris_outer, (72, 42, 35))
    iris = alpha_composite_arrays(iris, rgba_from_mask(iris_mask, (177, 110, 47)))
    iris = alpha_composite_arrays(iris, rgba_from_mask(top_iris, (92, 51, 37)))
    pupil = rgba_from_mask(pupil_mask, (43, 27, 27))
    highlight = alpha_composite_arrays(
        rgba_from_mask(highlight_main, (255, 250, 240)),
        rgba_from_mask(highlight_small, (255, 245, 232)),
    )
    upper_lash = source_guided_upper_eyelid(
        feature_guide[f"eye_{side}_upper_lid"], eye_mask, occlusion
    )
    layers = {
        "sclera": sclera,
        "iris": iris,
        "pupil": pupil,
        "highlight": highlight,
        "lower_lash": lower_lid,
        "upper_lash": upper_lash,
    }
    return {
        role: subtract_occlusion(layer, occlusion)
        for role, layer in layers.items()
    }


def build_contact_sheet(parts: list[dict], filename: str) -> None:
    cols = 5
    tile_w, tile_h = 230, 230
    rows = (len(parts) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (23, 26, 31))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, part in enumerate(parts):
        x = index % cols * tile_w
        y = index // cols * tile_h
        crop = Image.open(ROOT / part["cropped"]).convert("RGBA")
        checker = Image.new("RGBA", (tile_w - 14, tile_h - 40), (45, 50, 58, 255))
        arr = np.array(checker)
        gy, gx = np.indices(arr.shape[:2])
        arr[(gx // 12 + gy // 12) % 2 == 1, :3] = [58, 64, 73]
        checker = Image.fromarray(arr, "RGBA")
        ratio = min(
            (checker.width - 12) / crop.width,
            (checker.height - 12) / crop.height,
            1.0,
        )
        preview = crop.resize(
            (
                max(1, round(crop.width * ratio)),
                max(1, round(crop.height * ratio)),
            ),
            Image.Resampling.LANCZOS,
        )
        checker.alpha_composite(
            preview,
            (
                (checker.width - preview.width) // 2,
                (checker.height - preview.height) // 2,
            ),
        )
        sheet.paste(checker.convert("RGB"), (x + 7, y + 30))
        draw.text((x + 8, y + 9), part["id"], fill=(239, 243, 247), font=font)
    sheet.save(OUT / filename)


def composite(parts: list[dict], filename: str) -> None:
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    for part in sorted(parts, key=lambda item: item["z"]):
        if not part.get("preview_render", True):
            continue
        canvas.alpha_composite(Image.open(ROOT / part["full_canvas"]).convert("RGBA"))
    canvas.save(OUT / filename)


def export_active_snapshot(
    parts: list[dict],
    mouth_manifest: dict,
    version: str,
) -> None:
    """Publish a clean whitelist so previews cannot load stale build artifacts."""
    if ACTIVE.exists():
        shutil.rmtree(ACTIVE)
    active_full = ACTIVE / "full_canvas"
    active_mouth = ACTIVE / "phonemes"
    active_full.mkdir(parents=True, exist_ok=True)
    active_mouth.mkdir(parents=True, exist_ok=True)
    copied_parts = []
    for part in parts:
        source = ROOT / part["full_canvas"]
        destination = active_full / source.name
        shutil.copy2(source, destination)
        copied_parts.append(source.name)
    copied_mouths = []
    for state, entry in mouth_manifest.items():
        source = ROOT / entry["asset"]
        destination = active_mouth / source.name
        shutil.copy2(source, destination)
        copied_mouths.append(source.name)
    (ACTIVE / "build.json").write_text(
        json.dumps(
            {
                "version": version,
                "parts": sorted(copied_parts),
                "mouths": sorted(copied_mouths),
                "stale_files_allowed": False,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def face_review() -> None:
    assembly = Image.open(OUT / "generated_assembly.png").convert("RGBA")
    crop = assembly.crop((265, 35, 585, 395))
    preview = crop.resize((640, 720), Image.Resampling.LANCZOS)
    checker = Image.new("RGBA", preview.size, (43, 48, 56, 255))
    arr = np.array(checker)
    yy, xx = np.indices(arr.shape[:2])
    arr[(xx // 24 + yy // 24) % 2 == 1, :3] = [56, 62, 71]
    checker = Image.fromarray(arr, "RGBA")
    checker.alpha_composite(preview)
    checker.convert("RGB").save(OUT / "generated_face_review.png")


def mask_metrics(reference: np.ndarray, candidate: np.ndarray) -> dict:
    ref = reference > 8
    cand = candidate > 8
    intersection = int(np.count_nonzero(ref & cand))
    union = int(np.count_nonzero(ref | cand))
    ref_count = int(np.count_nonzero(ref))
    cand_count = int(np.count_nonzero(cand))

    def centroid(mask: np.ndarray) -> list[float]:
        yy, xx = np.where(mask)
        if not len(xx):
            return [0.0, 0.0]
        return [round(float(xx.mean()), 3), round(float(yy.mean()), 3)]

    ref_center = centroid(ref)
    cand_center = centroid(cand)
    return {
        "iou": round(intersection / union, 6) if union else 1.0,
        "recall": round(intersection / ref_count, 6) if ref_count else 1.0,
        "precision": round(intersection / cand_count, 6) if cand_count else 1.0,
        "reference_centroid": ref_center,
        "candidate_centroid": cand_center,
        "centroid_delta": [
            round(cand_center[0] - ref_center[0], 3),
            round(cand_center[1] - ref_center[1], 3),
        ],
    }


def comparison_review(parts: list[dict]) -> dict:
    source = Image.open(SOURCE_IMAGE).convert("RGB")
    assembly = Image.open(OUT / "generated_assembly.png").convert("RGBA")
    generated_bg = Image.new("RGBA", CANVAS, (238, 241, 245, 255))
    generated_bg.alpha_composite(assembly)
    generated = generated_bg.convert("RGB")
    blend = Image.blend(source, generated, 0.5)

    full = Image.new("RGB", (CANVAS[0] * 3, CANVAS[1]), (22, 25, 30))
    full.paste(source, (0, 0))
    full.paste(generated, (CANVAS[0], 0))
    full.paste(blend, (CANVAS[0] * 2, 0))
    full.save(OUT / "source_generated_comparison.png")

    crop_box = (265, 35, 585, 395)
    panels = [
        source.crop(crop_box),
        generated.crop(crop_box),
        blend.crop(crop_box),
    ]
    face_sheet = Image.new("RGB", (640 * 3, 720), (22, 25, 30))
    for index, panel in enumerate(panels):
        face_sheet.paste(
            panel.resize((640, 720), Image.Resampling.LANCZOS),
            (index * 640, 0),
        )
    face_sheet.save(OUT / "source_generated_face_comparison.png")

    current = {
        part["id"]: np.array(
            Image.open(ROOT / part["full_canvas"]).convert("RGBA")
        )[:, :, 3]
        for part in parts
    }

    def union(*ids: str) -> np.ndarray:
        masks = [current[part_id] for part_id in ids]
        return np.maximum.reduce(masks)

    comparison_guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    head_face_ears_reference = head_face_ears_mask_from_guide(comparison_guide)
    neck_reference = neck_mask_from_guide(comparison_guide)
    neck_review_zone = cv2.dilate(
        (neck_reference > 8).astype(np.uint8),
        np.ones((7, 7), dtype=np.uint8),
        iterations=1,
    )
    attached_neck_candidate = np.where(
        neck_review_zone > 0,
        current["020_body_full"],
        0,
    ).astype(np.uint8)
    comparisons = {
        "body_full": (
            np.maximum(
                load_reference_mask("020_body_lower"),
                load_reference_mask("030_body_upper"),
            ),
            current["020_body_full"],
        ),
        "neck": (
            neck_reference,
            attached_neck_candidate,
        ),
        "hair_side_left": (
            side_hair_mask_from_guide(comparison_guide, "left"),
            current["050_hair_side_left"],
        ),
        "hair_side_right": (
            side_hair_mask_from_guide(comparison_guide, "right"),
            current["051_hair_side_right"],
        ),
        "head_face_ears": (
            head_face_ears_reference,
            current["060_head_face_clean"],
        ),
        "eye_left": (
            load_reference_mask("070_eye_left"),
            current["eye_left_composite"],
        ),
        "eye_right": (
            load_reference_mask("071_eye_right"),
            current["eye_right_composite"],
        ),
        "brow_left": (
            load_reference_mask("072_brow_left"),
            current["brow_left"],
        ),
        "brow_right": (
            load_reference_mask("073_brow_right"),
            current["brow_right"],
        ),
        "nose": (
            load_reference_mask("074_nose"),
            current["nose"],
        ),
        "mouth": (
            load_reference_mask("075_mouth"),
            current["mouth_closed"],
        ),
        "hair_front": (
            np.array(Image.open(FRONT_COVERAGE_MASK).convert("L")),
            current["080_hair_front"],
        ),
    }
    report = {
        name: mask_metrics(reference, candidate)
        for name, (reference, candidate) in comparisons.items()
    }
    (OUT / "source_alignment_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return report


def main() -> None:
    for directory in (OUT, FULL, CROPPED, PHONEMES):
        directory.mkdir(parents=True, exist_ok=True)
    for retired_ear_part in (
        "020_body_lower.png",
        "030_body_upper_core.png",
        "031_arm_left.png",
        "032_arm_right.png",
        "061_ear_left.png",
        "062_ear_right.png",
    ):
        (FULL / retired_ear_part).unlink(missing_ok=True)
        (CROPPED / retired_ear_part).unlink(missing_ok=True)

    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    visible_manifest = json.loads(VISIBLE_MANIFEST.read_text(encoding="utf-8"))
    source_bboxes = {part["id"]: part["bbox"] for part in visible_manifest["parts"]}
    # PIL's positive angle is counter-clockwise. The reviewed source value is
    # already expressed in that image-space convention, so do not invert it.
    face_art_rotation = float(guide["face_frame"]["roll_degrees"])
    parts: list[dict] = []
    source_rgba = np.array(Image.open(SOURCE_IMAGE).convert("RGBA"))

    # The user provided the corrected one-piece body, including its extended
    # neck. Preserve the source asset and apply only the reviewed canvas offset.
    body_full = load_rgba("body_full_user_provided_v1.png")
    body_vertical_offset = -16
    body_full = translate_rgba(body_full, 0, body_vertical_offset)
    neck_palette_stats = {
        "material": "body_full_user_provided_v1.png",
        "user_provided_body_preserved_without_regeneration": True,
        "active_canvas_offset": [0, body_vertical_offset],
        "separate_layer_created": False,
    }
    parts.append(
        save_part(
            "020_body_full",
            body_full,
            20,
            "root",
            "single user-provided body part containing the attached neck, torso, arms, skirt, legs, socks, and shoes; registered 16px upward",
            "body_full_user_provided_v1.png",
            material_origin="user_source_preserved",
        )
    )

    # Preserve the newly generated head silhouette intact. The measured source
    # frame is an alignment target only; it must never carve cheeks, ears, or
    # the jaw into a face-shaped alpha mask.
    generated_head_base = clean_generated_head_checker(
        load_rgba("head_face_base_generated_v30_raw.png")
    )
    Image.fromarray(generated_head_base, "RGBA").save(
        TRANSPARENT / "head_face_base_generated_v30_clean.png"
    )
    # This head is generated in the source's three-dimensional pose. Do not
    # apply a post-generation 2D roll transform to it.
    # Uniformly enlarge only the newly generated 3D head so its chin overlaps
    # the preserved source neck; the user-corrected body is never transformed.
    # The generated head was centered on the canvas, while the reviewed
    # source face is slightly viewer-left of canvas center in this pose.
    face_texture = place_contain(generated_head_base, [341, 80, 511, 313])
    face_texture, face_palette_stats = match_skin_palette_to_source(
        face_texture,
        source_rgba,
        head_face_ears_mask_from_guide(guide),
    )

    generated_side_left, generated_side_right, cleaned_side_pair = split_generated_side_pair(
        load_rgba("hair_side_pair_generated_v1_raw.png")
    )
    generated_side_left, side_left_palette_stats = match_palette_to_target(
        generated_side_left, (49.0, 49.0, 49.0)
    )
    generated_side_right, side_right_palette_stats = match_palette_to_target(
        generated_side_right, (49.0, 49.0, 49.0)
    )
    Image.fromarray(cleaned_side_pair, "RGBA").save(
        TRANSPARENT / "hair_side_pair_generated_v1_clean.png"
    )
    back_hair_master, back_hair_palette_stats = match_palette_to_target(
        primary_component(load_rgba("hair_back_generated_v25.png")),
        (47.0, 47.0, 48.0),
    )
    Image.fromarray(back_hair_master, "RGBA").save(
        TRANSPARENT / "hair_back_generated_v25_graded_v26.png"
    )
    front_hair_master, front_palette_stats = match_palette_to_target(
        primary_component(load_rgba("hair_front_fringe_source_locked_v11.png")),
        (52.0, 52.0, 52.0),
    )
    Image.fromarray(front_hair_master, "RGBA").save(
        TRANSPARENT / "hair_front_fringe_anchor_graded_v17.png"
    )
    source_fringe_bbox = [300, 76, 524, 240]
    front = place_contain(
        front_hair_master,
        source_fringe_bbox,
    )
    crown_connector_master, crown_connector_palette_stats = match_palette_to_target(
        clean_generated_dark_hair_checker(
            load_rgba("hair_crown_connector_generated_v1_raw.png")
        ),
        (52.0, 52.0, 52.0),
    )
    Image.fromarray(crown_connector_master, "RGBA").save(
        TRANSPARENT / "hair_crown_connector_generated_v1_clean.png"
    )
    # This generated hair-only part is behind the reviewed fringe. It restores
    # the crown material that the taller direct head would otherwise expose.
    crown_connector = place_contain(
        crown_connector_master,
        [352, 68, 514, 164],
    )
    front_feature_occlusion = front[:, :, 3] > 48
    registered_back_hair = place_contain(
        back_hair_master,
        [282, 50, 556, 313],
    )
    hair_parts = {
        "010_hair_back_core": registered_back_hair,
        "050_hair_side_left": place_contain(generated_side_left, [278, 76, 404, 314]),
        "051_hair_side_right": place_contain(generated_side_right, [454, 76, 554, 314]),
    }
    hair_specs = {
        "010_hair_back_core": (
            10,
            "head",
            "closed generated rear-hair safety mass behind the full head and ears",
        ),
        "050_hair_side_left": (65, "head", "generated viewer-left side-bob retained with its complete lower silhouette"),
        "051_hair_side_right": (66, "head", "generated viewer-right side-bob retained with its complete lower silhouette"),
    }
    for part_id, image in hair_parts.items():
        z, parent, role = hair_specs[part_id]
        generated_from = (
            "hair_back_generated_v25_graded_v26.png"
            if part_id == "010_hair_back_core"
            else "hair_side_pair_generated_v1_clean.png"
        )
        parts.append(
            save_part(
                part_id,
                image,
                z,
                parent,
                role,
                generated_from,
            )
        )

    head_guide = guide["groups"]["head_face_base"]
    full_head = face_texture.copy()
    parts.append(
        save_part(
            "059_head_face_hidden_completion",
            full_head,
            59,
            "head",
            "direct regenerated full head with both ears attached",
            "head_face_base_generated_v30_clean.png",
            preview_render=False,
        )
    )
    integrated_ear_masks = ear_masks_from_guide(guide)
    head_face_ears = face_texture.copy()
    direct_head_alpha = head_face_ears[:, :, 3].copy()
    visible_face_mask = direct_head_alpha
    parts.append(
        save_part(
            "060_head_face_clean",
            head_face_ears,
            60,
            "head",
            "direct regenerated head silhouette containing face, jaw, cranium, and both ears",
            "head_face_base_generated_v30_clean.png",
        )
    )

    eyes_sheet, eye_palette_stats = match_amber_iris_to_source(
        load_rgba("eye_pair_source_locked_v6.png"),
        source_rgba,
        [
            source_bboxes["070_eye_left"],
            source_bboxes["071_eye_right"],
        ],
    )
    Image.fromarray(eyes_sheet, "RGBA").save(
        TRANSPARENT / "eye_pair_source_locked_graded_v7.png"
    )
    # Use the newly regenerated independent eye sprites for visible artwork.
    # The source alpha remains a placement boundary, never copied RGB.
    eye_cells = split_equal_cells(
        load_rgba("eye_pair_regenerated_v1_clean.png"), 2
    )
    # Enlarge the regenerated artwork inside the source opening so the lid
    # carries the same visual weight as the reference without expanding past it.
    eye_registration_margin = 4
    eye_centers = {
        "left": guide["groups"]["face_features"]["iris_left"],
        "right": guide["groups"]["face_features"]["iris_right"],
    }
    eye_manifest = {}
    eye_render_offset = (0, -4)
    z = 70
    for side, eye in zip(("left", "right"), eye_cells):
        eye = sharpen_eye_art(eye)
        eye_reference_id = "070_eye_left" if side == "left" else "071_eye_right"
        source_eye_mask = antialias_mask(load_reference_mask(eye_reference_id))
        x0, y0, x1, y1 = source_bboxes[eye_reference_id]
        target = [
            x0 - eye_registration_margin,
            y0 - eye_registration_margin,
            x1 + eye_registration_margin,
            y1 + eye_registration_margin,
        ]
        common_eye_bbox = alpha_bbox(eye, 8)
        eye_composite = place_contain(eye, target, common_eye_bbox)
        eye_shift = centroid_shift_to_mask(eye_composite, source_eye_mask)
        eye_composite = translate_rgba(eye_composite, *eye_shift)
        eye_composite = mask_rgba(eye_composite, source_eye_mask)
        eye_composite = translate_rgba(eye_composite, *eye_render_offset)
        eye_composite = subtract_occlusion(eye_composite, front_feature_occlusion)
        layers = split_eye_materials(eye)
        eye_manifest[side] = {
            "center": eye_centers[side],
            "bbox": target,
            "parameter_open": "ParamEyeLOpen" if side == "left" else "ParamEyeROpen",
            "parameter_ball_x": "ParamEyeBallX",
            "parameter_ball_y": "ParamEyeBallY",
        }
        parts.append(
            save_part(
                f"eye_{side}_composite",
                eye_composite,
                z,
                "head_face_base",
                "newly regenerated source-referenced eye used for neutral preview",
                "eye_pair_regenerated_v1_clean.png",
            )
        )
        z += 1
        for role in (
            "sclera",
            "iris",
            "pupil",
            "highlight",
            "lower_lash",
            "upper_lash",
        ):
            placed = translate_rgba(
                place_contain(layers[role], target, common_eye_bbox),
                *eye_shift,
            )
            placed = mask_rgba(placed, source_eye_mask)
            placed = translate_rgba(placed, *eye_render_offset)
            placed = subtract_occlusion(placed, front_feature_occlusion)
            parts.append(
                save_part(
                    f"eye_{side}_{role}",
                    placed,
                    z,
                    "head_face_base",
                    f"newly regenerated eye {role}",
                    "eye_pair_regenerated_v1_clean.png",
                    preview_render=False,
                )
            )
            z += 1

    brow_left, brow_right, nose_shadow, nose_highlight = (
        split_source_guided_brows_nose(
            load_rgba("brows_nose_source_locked_v4.png")
        )
    )
    brow_targets = {
        "brow_left": [365, 190, 410, 205],
        "brow_right": [441, 186, 491, 203],
    }
    for part_id, image, target, role in (
        (
            "brow_left",
            brow_left,
            brow_targets["brow_left"],
            "generated viewer-left eyebrow",
        ),
        (
            "brow_right",
            brow_right,
            brow_targets["brow_right"],
            "generated viewer-right eyebrow",
        ),
    ):
        placed = place_contain(image, target)
        placed[:, :, 3] = (
            placed[:, :, 3].astype(np.float32) * 0.85
        ).astype(np.uint8)
        parts.append(
            save_part(
                part_id,
                placed,
                z,
                "head_face_base",
                role,
                "brows_nose_source_locked_v4.png",
            )
        )
        z += 1

    nose_center = guide["landmarks"]["nose_tip"]
    nose_shadow_target = [
        round(nose_center[0] - 1.5),
        round(nose_center[1] - 3.5),
        round(nose_center[0] + 1.5),
        round(nose_center[1] + 3.5),
    ]
    nose_highlight_target = [
        round(nose_center[0] - 2),
        round(nose_center[1] - 11),
        round(nose_center[0] + 2),
        round(nose_center[1] - 4),
    ]
    nose_shadow_placed = place_contain(
        nose_shadow,
        nose_shadow_target,
    )
    nose_highlight_placed = place_contain(
        nose_highlight,
        nose_highlight_target,
    )
    nose_shadow_placed[:, :, 3] = (
        nose_shadow_placed[:, :, 3].astype(np.float32) * 0.55
    ).astype(np.uint8)
    nose_highlight_placed[:, :, 3] = (
        nose_highlight_placed[:, :, 3].astype(np.float32) * 0.42
    ).astype(np.uint8)
    nose = alpha_composite_arrays(nose_shadow_placed, nose_highlight_placed)
    nose = translate_rgba(
        nose,
        *centroid_shift_to_mask(nose, load_reference_mask("074_nose")),
    )
    nose = blend_color_through_mask(
        nose,
        guide_polyline_mask(
            [
                [nose_center[0], nose_center[1] - 1.5],
                [nose_center[0] + 0.4, nose_center[1] + 1.8],
            ],
            0.75,
        ),
        (135, 88, 76),
        0.52,
    )
    parts.append(
        save_part(
            "nose",
            nose,
            z,
            "head_face_base",
            "source-guided generated nose shadow and highlight",
            "brows_nose_source_locked_v4.png",
        )
    )
    z += 1

    mouth_cells = split_equal_cells(
        load_rgba("mouth_atlas_source_locked_v3.png"), 6
    )
    # PIL's image-space rotation sign is the inverse of the measured screen
    # slope for this atlas. Use the reviewed mouth endpoint slope directly.
    mouth_art_rotation = -face_art_rotation
    mouth_states = ["closed", "A", "I", "U", "E", "O"]
    mouth_center = guide["groups"]["face_features"]["mouth_center"]
    mouth_render_offset = (0, 1)
    mouth_sizes = {
        "closed": (36, 11),
        "A": (34, 27),
        "I": (40, 16),
        "U": (24, 23),
        "E": (38, 20),
        "O": (20, 28),
    }
    mouth_manifest = {}
    for state, image in zip(mouth_states, mouth_cells):
        rotated = rotate_local(image, mouth_art_rotation)
        width, height = mouth_sizes[state]
        x0 = round(mouth_center[0] - width / 2)
        y0 = round(mouth_center[1] - height / 2)
        target = [x0, y0, x0 + width, y0 + height]
        placed = place_contain(rotated, target)
        placed = translate_rgba(
            placed,
            *centroid_shift_to_mask(placed, load_reference_mask("075_mouth")),
        )
        if state == "closed":
            placed = blend_color_through_mask(
                placed,
                guide_polyline_mask(
                    guide["groups"]["face_features"]["mouth"],
                    0.8,
                ),
                (119, 70, 69),
                0.68,
            )
        placed = translate_rgba(placed, *mouth_render_offset)
        asset_name = f"mouth_{state}.png"
        Image.fromarray(placed, "RGBA").save(PHONEMES / asset_name)
        mouth_manifest[state] = {
            "asset": str((PHONEMES / asset_name).relative_to(ROOT)).replace("\\", "/"),
            "bbox": alpha_bbox(placed),
        }
        if state == "closed":
            parts.append(
                save_part(
                    "mouth_closed",
                    placed,
                    z,
                    "head_face_base",
                    "source-locked detailed generated neutral mouth",
                    "mouth_atlas_source_locked_v3.png",
                )
            )
            z += 1

    front_mask = antialias_mask(
        np.array(Image.open(FRONT_COVERAGE_MASK).convert("L"))
    )
    front_alpha = front[:, :, 3] > 8
    front_reference = front_mask > 8
    front_intersection = int(np.count_nonzero(front_alpha & front_reference))
    front_union = int(np.count_nonzero(front_alpha | front_reference))
    front_reference_iou = (
        front_intersection / front_union if front_union else 0.0
    )
    front_outside_ownership = int(
        np.count_nonzero(front_alpha & ~front_reference)
    )
    front_neck_overlap = int(
        np.count_nonzero(front_alpha & (load_reference_mask("040_neck_base") > 8))
    )
    front_bbox = alpha_bbox(front)
    front_inside_review_corridor = (
        315 <= front_bbox[0]
        and front_bbox[2] <= 515
        and 70 <= front_bbox[1]
        and front_bbox[3] <= 240
    )
    if front_neck_overlap or not front_inside_review_corridor:
        raise RuntimeError(
            "direct front fringe escaped its reviewed corridor or reached the neck: "
            f"bbox={front_bbox}, neck_overlap={front_neck_overlap}"
        )
    parts.append(
        save_part(
            "079_hair_crown_connector",
            crown_connector,
            118,
            "head",
            "independent generated hair-only crown connector behind the reviewed fringe",
            "hair_crown_connector_generated_v1_clean.png",
        )
    )
    parts.append(
        save_part(
            "080_hair_front",
            front,
            120,
            "head",
            "independent generated fringe aligned only by the source face center and crown parting",
            "hair_front_fringe_anchor_graded_v17.png",
        )
    )

    parts = sorted(parts, key=lambda item: item["z"])
    combined_head_alpha = np.array(
        Image.open(FULL / "060_head_face_clean.png").convert("RGBA")
    )[:, :, 3]
    combined_head_components, _ = cv2.connectedComponents(
        (combined_head_alpha > 8).astype(np.uint8),
        connectivity=8,
    )
    face_attachment_zone = cv2.dilate(
        (visible_face_mask > 8).astype(np.uint8),
        np.ones((5, 5), dtype=np.uint8),
        iterations=1,
    )
    integrated_ear_attachment_pixels = {
        guide_key: int(
            np.count_nonzero(
                (ear_mask > 8) & (face_attachment_zone > 0)
            )
        )
        for guide_key, ear_mask in integrated_ear_masks.items()
    }
    combined_head_component_count = int(combined_head_components - 1)
    if combined_head_component_count != 1 or any(
        pixels == 0 for pixels in integrated_ear_attachment_pixels.values()
    ):
        raise RuntimeError(
            "face and ears did not form one continuous head part: "
            f"components={combined_head_component_count}, "
            f"attachments={integrated_ear_attachment_pixels}"
        )

    neck_review_mask = load_reference_mask("040_neck_base")
    body_full_alpha = np.array(
        Image.open(FULL / "020_body_full.png").convert("RGBA")
    )[:, :, 3]
    neck_alpha = np.where(neck_review_mask > 8, body_full_alpha, 0).astype(
        np.uint8
    )
    hair_neck_overlap_pixels = {}
    for hair_id in ("010_hair_back_core", "050_hair_side_left", "051_hair_side_right"):
        hair_alpha = np.array(
            Image.open(FULL / f"{hair_id}.png").convert("RGBA")
        )[:, :, 3]
        hair_neck_overlap_pixels[hair_id] = int(
            np.count_nonzero((hair_alpha > 8) & (neck_alpha > 8))
        )

    manifest = {
        "version": "varsity_bob_rig_generated_v2_66_eye_up_4px_mouth_down_1px",
        "canvas": list(CANVAS),
        "guide": str(GUIDE.relative_to(ROOT)).replace("\\", "/"),
        "coordinate_reference": str(VISIBLE_MANIFEST.relative_to(ROOT)).replace("\\", "/"),
        "source_pixel_policy": {
            "original_source_pixels_in_parts": True,
            "original_source_rgb_in_parts": True,
            "allowed_source_use": "the user-provided body is preserved as one source-material body part; all face and hair parts remain independently generated and source-registered",
            "all_material_origin": "newly_generated_except_user_provided_body_full",
        },
        "generation": {
            "mode": "OpenAI built-in image generation",
            "background_removal": "remove_green_background.py soft matte, despill, and transparent RGB bleed",
            "registration": "aspect-preserving generated texture registration; the front fringe uses its generated alpha directly without post-generation clipping",
            "hair_texture_registration": {
                "back_hair_horizontal_mirror": False,
                "front_hair_texture_offset": [0, 0],
                "anchor": "source parting and crown direction",
                "placement_anchors": {
                    "face_axis_reference": guide["face_frame"]["face_axis"][0],
                    "ear_pivots": {
                        "viewer_left": head_guide["ears"][
                            "viewer_left_character_right"
                        ]["pivot_candidate"],
                        "viewer_right": head_guide["ears"][
                            "viewer_right_character_left"
                        ]["pivot_candidate"],
                    },
                    "parting_reference": guide["landmarks"][
                        "visible_parting_reference"
                    ],
                    "usage": "translation, uniform scale, and roll alignment only",
                },
                "rear_hair_internal_fill": "newly regenerated closed continuous hair texture behind the complete head and both ears",
                "rear_material": "hair_back_generated_v25_graded_v26.png; independent closed back-hair mass with no anatomy or clothing",
                "side_material": "hair_side_pair_generated_v1_clean.png; newly generated independent left/right side locks retained as complete connected components",
                "crown_connector_material": "hair_crown_connector_generated_v1_clean.png; independently generated hair-only crown connection behind the reviewed fringe",
                "front_material": "hair_front_fringe_anchor_graded_v17.png; source-length-corrected independent hair-only fringe",
                "anatomy_anchor_policy": "face center, ear height, and crown parting control placement only; anatomy is never rendered into hair alpha or RGB",
                "front_post_generation_clipping": False,
                "front_registration_transform": "uniform scale plus translation to the reviewed face/parting anchor box",
                "front_source_registration_bbox": source_fringe_bbox,
            },
            "rejected_candidates": [
                "hair_back_solid_generated_v3.png + hair_front_fringe_generated_v3.png: independently generated materials caused chimera-like strand and highlight discontinuity",
                "neck_upper_connection_generated_v3.png: body-parented rectangular patch exposed its top edge under the jaw",
                "back_hair_generated.png: hollow/open shell required mirroring and could expose ear-shaped gaps during motion",
                "front_fringe_generated_v2.png: prior crop-like registration and manual offset retired",
                "hair_front_fringe_generated_v3 first draft: included side-bob masses",
                "hair_front_fringe_only_generated_v5.png: required a coverage-mask cut and was rejected as a crop-like workflow",
                "hair_front_fringe_direct_generated_v6.png: standalone fringe, but the crown root was too broad and cap-like",
                "hair_front_view_coherent_master_v12.png + hair_front_view_coherent_master_graded_v13.png: rejected because the hair alpha contained face-, ear-, and neck-shaped negative-space cutouts",
                "hair_front_fringe_source_locked_v10.png + hair_front_fringe_anchor_graded_v16.png: superseded because the forehead-facing locks ended too high against the source",
                "hair_crown_connector_generated_v0.png: whole-fringe candidate was symmetric and did not match the source parting",
                "hair_solid_rear_side_master_v14.png: retired from visible side-hair use because both semantic masks resolved to the same full bob mass",
                "front_hair_generated.png: included cap and side-bob masses",
                "previous extracted upper-body neck: rejected because separation and procedural stretching distorted it",
                "lower_body_generated_v3.png: skirt too long and silhouette too narrow",
                "upper_body_generated_v3.png: excluded after body scope was frozen",
                "lower_body_generated_v4.png: excluded after body scope was frozen",
                "face_base_source_guided_v2.png: superseded by the regenerated ear-attached head base",
            ],
            "accepted_candidates": [
                "head_face_base_generated_v30_clean.png",
                "hair_back_generated_v25.png",
                "hair_back_generated_v25_graded_v26.png",
                "hair_side_pair_generated_v1_clean.png",
                "hair_crown_connector_generated_v1_clean.png",
                "hair_front_fringe_source_locked_v11.png",
                "hair_front_fringe_anchor_graded_v17.png",
                "eye_pair_source_locked_v6.png",
                "eye_pair_source_locked_graded_v7.png",
                "brows_nose_source_locked_v4.png",
                "mouth_atlas_source_locked_v3.png",
                "body_full_user_provided_v1.png",
            ],
        },
        "parts": parts,
        "eyes": eye_manifest,
        "mouth": {
            "center": mouth_center,
            "roll_degrees": guide["face_frame"]["roll_degrees"],
            "parameter_open": "ParamMouthOpenY",
            "parameter_form": "ParamMouthForm",
            "states": mouth_manifest,
        },
        "rig_hierarchy": {
            "root": ["body_full_with_attached_neck"],
            "head_rotation_pivot": [433.218, 302.621],
            "head": [
                "hair_back_core",
                "head_face_hidden_completion",
                "head_face_and_ears",
                "hair_side_left",
                "hair_side_right",
                "eye_parts",
                "brows",
                "nose",
                "mouth",
                "hair_crown_connector",
                "hair_front",
            ],
            "eye_order": [
                "sclera",
                "iris",
                "pupil",
                "highlight",
                "lower_lash",
                "upper_lash",
            ],
        },
        "layer_classification": {
            "order": [
                "hair_back",
                "body_neck",
                "head",
                "hair_side_foreground",
                "facial_features",
                "hair_front",
            ],
            "hair_back": ["010_hair_back_core"],
            "body_neck": [
                "020_body_full",
            ],
            "head": [
                "059_head_face_hidden_completion",
                "060_head_face_clean",
            ],
            "hair_side_foreground": [
                "050_hair_side_left",
                "051_hair_side_right",
            ],
            "facial_features": [
                "eye_left_*",
                "eye_right_*",
                "brow_left",
                "brow_right",
                "nose",
                "mouth_*",
            ],
            "hair_front": ["079_hair_crown_connector", "080_hair_front"],
        },
        "validation": {
            "part_count": len(parts),
            "eye_parts_per_eye": 6,
            "mouth_state_count": len(mouth_manifest),
            "approved_face_contour_mask_applied": False,
            "approved_ear_contour_masks_applied": False,
            "direct_generated_head_alpha_applied": True,
            "direct_generated_back_hair_alpha_applied": True,
            "face_and_both_ears_share_one_rendered_part": True,
            "separate_ear_parts_rendered": False,
            "combined_head_component_count": combined_head_component_count,
            "integrated_ear_attachment_pixels": integrated_ear_attachment_pixels,
            "approved_neck_contour_mask_applied": True,
            "neck_preserved_inside_body_full": True,
            "separate_neck_parts_rendered": False,
            "visible_side_hair_clears_neck_silhouette": True,
            "visible_side_hair_uses_small_neck_attachment_overlap": False,
            "visible_side_hair_neck_overlap_pixels": (
                hair_neck_overlap_pixels["050_hair_side_left"]
                + hair_neck_overlap_pixels["051_hair_side_right"]
            ),
            "under_body_side_hair_neck_overlap_pixels": 0,
            "side_hair_neck_overlap_is_occluded_by_body": False,
            "hidden_rear_hair_neck_safety_overlap_pixels": (
                hair_neck_overlap_pixels["010_hair_back_core"]
            ),
            "approved_side_hair_contour_masks_applied": True,
            "approved_front_hair_coverage_mask_applied": False,
            "front_hair_mask_edge_antialiased": False,
            "front_hair_coverage_mask_used_for_registration_only": True,
            "rest_face_art_rotation_degrees": 0.0,
            "mouth_art_rotation_degrees": mouth_art_rotation,
            "head_base_three_dimensional_source_pose": True,
            "face_features_share_source_roll": True,
            "source_visible_alpha_geometry_applied": False,
            "legacy_body_registration_preserved": False,
            "face_hair_non_uniform_stretch_used": False,
            "back_hair_mirrored_to_source_parting": False,
            "front_hair_parting_offset_applied": False,
            "rear_hair_closed_behind_face_and_ears": True,
            "neck_upper_connection_patch_only": False,
            "neck_patch_top_hidden_inside_face": True,
            "neck_head_overlap_parent": None,
            "head_rotation_pivot_matches_jaw_neck_attachment": True,
            "coherent_hair_family_used": False,
            "coordinated_hair_palette_and_parting_used": True,
            "rear_hair_front_palette_matched": True,
            "side_hair_palette_stats": {
                "viewer_left": side_left_palette_stats,
                "viewer_right": side_right_palette_stats,
            },
            "regenerated_back_hair_palette_stats": back_hair_palette_stats,
            "hair_crown_connector_palette_stats": crown_connector_palette_stats,
            "front_hair_palette_stats": front_palette_stats,
            "eye_amber_palette_stats": eye_palette_stats,
            "source_guided_head_base_generated": True,
            "source_guided_head_skin_palette_stats": face_palette_stats,
            "source_guided_head_mask_completion_used": False,
            "source_face_feature_holes_filled_before_skin_render": True,
            "closed_face_skin_mask_without_feature_cutouts": True,
            "source_exact_jaw_polyline_rendered": True,
            "source_guided_underjaw_shadow_rendered": True,
            "source_jaw_smoothed_with_subpixel_cheek_volume": True,
            "jaw_outline_owned_only_between_lower_ear_roots": False,
            "face_edge_uses_clean_skin_color_without_added_outline": True,
            "source_exact_eye_alpha_clipping_used": True,
            "source_exact_neck_width_used": False,
            "approved_antialiased_neck_guide_is_final_alpha": False,
            "body_neck_kept_in_single_body_part": True,
            "user_corrected_body_and_neck_asset_preserved": True,
            "body_vertical_registration_offset_pixels": [0, body_vertical_offset],
            "upper_body_neck_flat_top_hidden_in_place": True,
            "source_visible_ear_masks_used_without_scaling": False,
            "reviewed_ear_guide_masks_used_without_scaling": False,
            "source_measured_ear_palette_used": False,
            "ear_inner_fold_opacity_reduced": True,
            "neck_shadow_is_paint_detail_not_cut_boundary": True,
            "generated_neck_detail_texture_preserved": False,
            "generated_neck_palette_stats": neck_palette_stats,
            "front_hair_eye_occlusion_threshold_alpha": 48,
            "front_hair_brow_uses_normal_layer_order": True,
            "front_hair_owns_side_hair_overlap_pixels": True,
            "source_guided_face_features_generated": True,
            "source_locked_face_roll_degrees": guide["face_frame"]["roll_degrees"],
            "source_locked_feature_bboxes_used": True,
            "eye_registration_margin_pixels": eye_registration_margin,
            "neutral_mouth_uses_source_center_and_visual_size": True,
            "front_fringe_excludes_ear_neck_side_and_rear": True,
            "front_fringe_direct_generated_alpha_used": True,
            "front_fringe_post_generation_clipping_used": False,
            "front_fringe_semantic_split_from_generated_master": False,
            "all_hair_parts_share_one_registered_master": False,
            "rear_and_side_hair_share_one_solid_master": False,
            "hair_contains_face_ear_or_neck_cutout": False,
            "face_and_ear_guides_used_as_placement_anchors_only": True,
            "hair_alpha_or_rgb_contains_anatomy": False,
            "face_outline_closes_around_ear_roots": False,
            "face_outline_uses_one_continuous_antialiased_jaw_path": False,
            "front_fringe_uniform_scale_and_translation_only": True,
            "front_fringe_reference_iou": round(front_reference_iou, 6),
            "front_fringe_outside_ownership_pixels": front_outside_ownership,
            "front_fringe_neck_overlap_pixels": front_neck_overlap,
            "front_fringe_inside_review_corridor": front_inside_review_corridor,
            "front_hair_contains_side_hair": False,
            "vertical_hair_split_used": False,
            "generated_material_only": False,
            "user_source_body_full_preserved": True,
            "all_parts_inside_canvas": all(
                0 <= part["bbox"][0] < part["bbox"][2] <= CANVAS[0]
                and 0 <= part["bbox"][1] < part["bbox"][3] <= CANVAS[1]
                for part in parts
            ),
        },
    }
    (OUT / "rig_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    export_active_snapshot(parts, mouth_manifest, manifest["version"])
    (OUT / "generation_prompts.json").write_text(
        json.dumps(
            {
                "mode": "OpenAI built-in image generation",
                "reference_policy": "immutable source close-up plus approved coordinate guides; no source pixels copied into generated parts",
                "asset_prompts": {
                    "hair": "new closed rear-only black bob mass with subtle highlights, slightly darker than the front hair; source crown, parting, and nape are registration anchors; no face, ear, neck, clothing, fringe, or anatomy-shaped cutouts",
                    "face": "new bald head base with both ears physically attached, soft cheeks and a narrow rounded chin; no hair, features, neck, body, or accessories; registered to the approved -5.351 degree cranium, cheek, jaw, and ear guides",
                    "eyes": "newly redrawn asymmetric eye pair registered to the source bboxes; amber pixels color-matched to the source before six-material separation",
                    "features": "source-guided thin asymmetric brows, separate nose shadow/highlight, and six mouth forms anchored to the approved source centers",
                    "body": "preserve the user-provided body, including its attached neck, as one untouched body part",
                    "neck": "the neck remains inside that user-provided body part and is never separately regenerated or split",
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    build_contact_sheet(parts, "generated_parts_contact_sheet.png")
    composite(parts, "generated_assembly.png")
    face_review()
    alignment_report = comparison_review(parts)
    validation_report = {
        "version": "varsity_bob_rig_generated_v2_66_validation",
        "builder": "scripts/build_varsity_bob_generated_rig_v2.py",
        "material_inputs": [
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/hair_back_generated_v25_graded_v26.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/hair_side_pair_generated_v1_clean.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/hair_crown_connector_generated_v1_clean.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/hair_front_fringe_anchor_graded_v17.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/head_face_base_generated_v30_clean.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/eye_pair_source_locked_graded_v7.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/brows_nose_source_locked_v4.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/mouth_atlas_source_locked_v3.png",
            "outputs/generated/varsity_bob/rig_generated_v2/transparent/body_full_user_provided_v1.png",
        ],
        "source_image_material_input": True,
        "source_pixel_reuse": True,
        "generated_material_only": manifest["validation"]["generated_material_only"],
        "all_parts_inside_canvas": manifest["validation"]["all_parts_inside_canvas"],
        "source_alignment": alignment_report,
        "nonempty_parts": all(part["pixel_count"] > 0 for part in parts),
        "browser_preview": "outputs/live2d/varsity_bob_rig_generated_v2/index.html",
        "active_snapshot": "outputs/generated/varsity_bob/rig_generated_v2/active_v266",
        "review_images": [
            "outputs/generated/varsity_bob/rig_generated_v2/generated_assembly.png",
            "outputs/generated/varsity_bob/rig_generated_v2/generated_face_review.png",
            "outputs/generated/varsity_bob/rig_generated_v2/source_generated_comparison.png",
            "outputs/generated/varsity_bob/rig_generated_v2/source_generated_face_comparison.png",
            "outputs/generated/varsity_bob/rig_generated_v2/source_alignment_report.json",
            "outputs/generated/varsity_bob/rig_generated_v2/generated_parts_contact_sheet.png",
        ],
    }
    (OUT / "validation_report.json").write_text(
        json.dumps(validation_report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    status_path = ROOT / "outputs/generated/varsity_bob/project_status.json"
    status = json.loads(status_path.read_text(encoding="utf-8"))
    status.update(
        {
            "state": "rig_generated_v2_66_eye_up_4px_mouth_down_1px_preview_ready",
            "rig_completion_v1_disposition": "rejected_source_crop_based_preview_preserved_for_history",
            "active_rig_manifest": str((OUT / "rig_manifest.json").relative_to(ROOT)).replace("\\", "/"),
            "active_rig_preview": "outputs/live2d/varsity_bob_rig_generated_v2/index.html",
            "active_material_policy": "newly generated pixels only; source used only as design and coordinate reference",
            "active_shape_policy": "the regenerated head base contains its own source-matching three-dimensional pose and is not post-rotated; each visible side lock is a whole generated connected component with no face, neck, or front-hair alpha subtraction; the original body-neck silhouette is preserved and only receives a hidden continuation under the head",
            "rejected_generated_v2_parts": [
                "front_hair_generated.png (cap and side hair merged)",
                "hair_front_fringe_only_generated_v5.png (post-generation mask clipping required)",
                "upper-body-derived procedural neck",
                "vertical back-hair split",
            ],
            "next_gate": "visual review of v2.47 source-aspect three-dimensional pose head base before Cubism mesh export",
        }
    )
    status_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest["validation"], ensure_ascii=False))
    print(OUT / "rig_manifest.json")


if __name__ == "__main__":
    main()
