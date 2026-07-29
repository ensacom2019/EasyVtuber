from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
LOCK_PATH = GPT_DIR / "USER_LOCKED_PLACEMENT.json"
OUTPUT_PATH = GPT_DIR / "alpha" / "gpt_head_face_base_candidate_05_source_jaw_tone_alpha.png"
REPORT_PATH = GPT_DIR / "head_face_base_source_jaw_tone_manifest.json"
PREVIEW_PATH = GPT_DIR / "previews" / "gpt_head_face_base_candidate_05_source_jaw_tone_review.png"

CANVAS = (1024, 1536)
ALPHA_THRESHOLD = 8


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def find_layer(placement: dict, name: str) -> dict:
    for layer in placement["layers"]:
        if layer["name"] == name:
            return layer
    raise KeyError(f"Missing placement layer: {name}")


def alpha_bbox(rgba: np.ndarray) -> list[int]:
    ys, xs = np.where(rgba[..., 3] > ALPHA_THRESHOLD)
    if not len(xs):
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def effective_transform(image: Image.Image, transform: dict) -> dict:
    width = max(1, round(image.width * float(transform["scale"])))
    height = max(1, round(image.height * float(transform["scale"])))
    return {
        "left": round(float(transform["left"])),
        "top": round(float(transform["top"])),
        "width": width,
        "height": height,
        "scale_x": width / image.width,
        "scale_y": height / image.height,
    }


def render_full_canvas(image: Image.Image, transform: dict) -> Image.Image:
    effective = effective_transform(image, transform)
    resized = image.resize((effective["width"], effective["height"]), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    canvas.alpha_composite(resized, (effective["left"], effective["top"]))
    rgba = np.asarray(canvas).copy()
    rgba[rgba[..., 3] <= ALPHA_THRESHOLD] = 0
    return Image.fromarray(rgba, "RGBA")


def median_filter(values: np.ndarray, radius: int = 2) -> np.ndarray:
    result = np.empty_like(values, dtype=np.float64)
    for index in range(len(values)):
        result[index] = np.median(values[max(0, index - radius) : index + radius + 1])
    return result


def source_skin_component(rgb: np.ndarray, face_box: list[float]) -> np.ndarray:
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    skin = (
        (r > 135)
        & (g > 90)
        & (b > 80)
        & ((r - b) > 5)
        & ((r - g) < 100)
        & (g > b - 20)
    )

    x0, y0, x1, y1 = face_box
    roi = np.zeros(skin.shape, dtype=bool)
    roi[
        max(0, round(y0 + 38)) : min(skin.shape[0], round(y1 + 9)),
        max(0, round(x0 - 13)) : min(skin.shape[1], round(x1 + 13)),
    ] = True
    skin &= roi

    count, labels, stats, centroids = cv2.connectedComponentsWithStats(skin.astype(np.uint8), 8)
    seed = np.array([(x0 + x1) / 2, y0 + (y1 - y0) * 0.68])
    best_label = 0
    best_score = -np.inf
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area < 100:
            continue
        distance = float(np.linalg.norm(centroids[label] - seed))
        score = area - distance * 24
        if score > best_score:
            best_label = label
            best_score = score
    if best_label == 0:
        raise RuntimeError("Could not isolate the manually guided source face skin component.")
    return labels == best_label


def extract_source_jaw_mask(
    rgb: np.ndarray,
    face_box: list[float],
    skin_component: np.ndarray,
) -> tuple[np.ndarray, dict]:
    x0, y0, x1, y1 = face_box
    start_y = round(y0 + (y1 - y0) * 0.64)
    side_end_y = round(y1 - 13)
    center_x = (x0 + x1) / 2

    rows = np.arange(start_y, side_end_y + 1)
    left_raw = []
    right_raw = []
    for y in rows:
        xs = np.where(skin_component[y])[0]
        xs = xs[(xs >= x0 - 10) & (xs <= x1 + 10)]
        if not len(xs):
            raise RuntimeError(f"Source jaw skin has no pixels at y={y}.")
        left_raw.append(float(xs.min()))
        right_raw.append(float(xs.max()))

    left_med = median_filter(np.asarray(left_raw, dtype=np.float64))
    right_med = median_filter(np.asarray(right_raw, dtype=np.float64))
    left = np.empty_like(left_med)
    right = np.empty_like(right_med)
    left[0] = left_med[0]
    right[0] = right_med[0]
    for index in range(1, len(rows)):
        left[index] = np.clip(left_med[index], left[index - 1], left[index - 1] + 2.25)
        right[index] = np.clip(right_med[index], right[index - 1] - 2.25, right[index - 1])

    lower_left = round(left[-1])
    lower_right = round(right[-1])
    luminance = (
        rgb[..., 0].astype(np.float64) * 0.299
        + rgb[..., 1].astype(np.float64) * 0.587
        + rgb[..., 2].astype(np.float64) * 0.114
    )
    edge_x = np.arange(lower_left, lower_right + 1)
    edge_y_raw = []
    search_y0 = side_end_y - 4
    search_y1 = round(y1 + 5)
    for x in edge_x:
        drops = luminance[search_y0:search_y1, x] - luminance[search_y0 + 1 : search_y1 + 1, x]
        edge_y_raw.append(float(search_y0 + int(np.argmax(drops))))

    edge_y_med = median_filter(np.asarray(edge_y_raw, dtype=np.float64), radius=2)
    edge_fit = np.polyval(np.polyfit(edge_x - center_x, edge_y_med, 2), edge_x - center_x)
    center_band = np.abs(edge_x - center_x) <= 3
    source_chin_y = float(np.max(edge_y_med[center_band]))
    edge_fit += source_chin_y - float(np.max(edge_fit))
    edge_fit = np.clip(edge_fit, side_end_y, y1)

    polygon = [(round(x), int(y)) for x, y in zip(left, rows)]
    polygon.extend((int(x), round(y)) for x, y in zip(edge_x, edge_fit))
    polygon.extend((round(x), int(y)) for x, y in zip(right[::-1], rows[::-1]))
    jaw_mask = np.zeros(rgb.shape[:2], dtype=np.uint8)
    cv2.fillPoly(jaw_mask, [np.asarray(polygon, dtype=np.int32)], 1)
    jaw_mask = jaw_mask.astype(bool)

    info = {
        "start_y": int(start_y),
        "side_end_y": int(side_end_y),
        "chin_y": int(np.where(jaw_mask)[0].max()),
        "center_x": round(float(center_x), 3),
        "side_samples": {
            str(int(y)): [round(float(l)), round(float(r))]
            for y, l, r in zip(rows[::5], left[::5], right[::5])
        },
        "chin_edge_samples": {
            str(int(x)): round(float(y)) for x, y in zip(edge_x[::5], edge_fit[::5])
        },
    }
    return jaw_mask, info


def calculate_tone_delta(
    source_rgb: np.ndarray,
    before_rgba: np.ndarray,
    skin_component: np.ndarray,
    face_box: list[float],
) -> tuple[np.ndarray, dict, np.ndarray]:
    _, y0, _, y1 = face_box
    yy = np.indices(skin_component.shape)[0]
    source_luma = (
        source_rgb[..., 0].astype(np.float64) * 0.299
        + source_rgb[..., 1].astype(np.float64) * 0.587
        + source_rgb[..., 2].astype(np.float64) * 0.114
    )
    sample = (
        skin_component
        & (yy >= round(y0 + 49))
        & (yy <= round(y1 - 12))
        & (source_luma > 180)
        & (before_rgba[..., 3] > 180)
    )
    source_pixels = source_rgb[sample].astype(np.float64)
    before_pixels = before_rgba[sample, :3].astype(np.float64)
    if len(source_pixels) < 300:
        raise RuntimeError(f"Only {len(source_pixels)} safe source skin pixels were found.")

    pair_delta = source_pixels - before_pixels
    low = np.percentile(pair_delta, 15, axis=0)
    high = np.percentile(pair_delta, 85, axis=0)
    trimmed = np.clip(pair_delta, low, high)
    delta = np.clip(np.mean(trimmed, axis=0), -18, 18)
    delta = np.round(delta, 2)
    stats = {
        "sample_pixels": int(len(source_pixels)),
        "source_median_rgb": np.median(source_pixels, axis=0).round(2).tolist(),
        "before_median_rgb": np.median(before_pixels, axis=0).round(2).tolist(),
        "source_mean_rgb": np.mean(source_pixels, axis=0).round(2).tolist(),
        "before_mean_rgb": np.mean(before_pixels, axis=0).round(2).tolist(),
        "applied_rgb_delta": delta.tolist(),
    }
    return delta, stats, sample


def apply_tone_delta(rgba: np.ndarray, delta: np.ndarray) -> np.ndarray:
    result = rgba.astype(np.float64).copy()
    luminance = (
        result[..., 0] * 0.299 + result[..., 1] * 0.587 + result[..., 2] * 0.114
    )
    weight = np.clip((luminance - 100) / 105, 0, 1)
    weight *= result[..., 3] > ALPHA_THRESHOLD
    result[..., :3] += weight[..., None] * delta[None, None, :]
    result = np.clip(np.round(result), 0, 255).astype(np.uint8)
    result[result[..., 3] <= ALPHA_THRESHOLD] = 0
    return result


def resample_premultiplied_row(row: np.ndarray, width: int) -> np.ndarray:
    if width <= 0:
        return np.zeros((0, 4), dtype=np.uint8)
    source = row.astype(np.float64)
    alpha = source[:, 3] / 255.0
    premultiplied = source[:, :3] * alpha[:, None]
    source_x = np.arange(len(source), dtype=np.float64)
    target_x = np.linspace(0, max(0, len(source) - 1), width)
    sampled_alpha = np.interp(target_x, source_x, alpha)
    sampled_premultiplied = np.stack(
        [np.interp(target_x, source_x, premultiplied[:, channel]) for channel in range(3)],
        axis=1,
    )
    sampled_rgb = np.zeros_like(sampled_premultiplied)
    visible = sampled_alpha > 1e-5
    sampled_rgb[visible] = sampled_premultiplied[visible] / sampled_alpha[visible, None]
    result = np.concatenate([sampled_rgb, sampled_alpha[:, None] * 255], axis=1)
    return np.clip(np.round(result), 0, 255).astype(np.uint8)


def jaw_intervals(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = []
    left = []
    right = []
    for y in range(mask.shape[0]):
        xs = np.where(mask[y])[0]
        if len(xs):
            rows.append(y)
            left.append(xs.min())
            right.append(xs.max())
    return np.asarray(rows), np.asarray(left), np.asarray(right)


def warp_lower_face(
    rgba: np.ndarray,
    jaw_mask: np.ndarray,
    effective: dict,
    start_y: int,
) -> np.ndarray:
    rows, target_left, target_right = jaw_intervals(jaw_mask)
    chin_y = int(rows.max())
    output = rgba.copy()
    source = rgba.copy()

    for raw_y in range(rgba.shape[0]):
        final_y = effective["top"] + raw_y * effective["scale_y"]
        if final_y < start_y:
            continue
        source_xs = np.where(source[raw_y, :, 3] > ALPHA_THRESHOLD)[0]
        if not len(source_xs):
            continue
        if final_y > chin_y + 0.7:
            output[raw_y] = 0
            continue

        target_l = float(np.interp(final_y, rows, target_left))
        target_r = float(np.interp(final_y, rows, target_right))
        source_l = int(source_xs.min())
        source_r = int(source_xs.max())
        source_final_l = effective["left"] + source_l * effective["scale_x"]
        source_final_r = effective["left"] + source_r * effective["scale_x"]
        progress = np.clip((final_y - start_y) / 5.0, 0, 1)
        progress = progress * progress * (3 - 2 * progress)
        target_l = source_final_l * (1 - progress) + target_l * progress
        target_r = source_final_r * (1 - progress) + target_r * progress
        raw_target_l = round((target_l - effective["left"]) / effective["scale_x"])
        raw_target_r = round((target_r - effective["left"]) / effective["scale_x"])
        raw_target_l = max(0, raw_target_l)
        raw_target_r = min(rgba.shape[1] - 1, raw_target_r)
        width = raw_target_r - raw_target_l + 1
        sampled = resample_premultiplied_row(source[raw_y, source_l : source_r + 1], width)
        output[raw_y] = 0
        output[raw_y, raw_target_l : raw_target_r + 1] = sampled

    output[output[..., 3] <= ALPHA_THRESHOLD] = 0
    return output


def contour_rmse(alpha: np.ndarray, target_mask: np.ndarray) -> float:
    rows, target_left, target_right = jaw_intervals(target_mask)
    squared = []
    for y, left, right in zip(rows, target_left, target_right):
        xs = np.where(alpha[y] > 24)[0]
        if not len(xs):
            squared.extend([64.0, 64.0])
            continue
        squared.extend([(float(xs.min()) - left) ** 2, (float(xs.max()) - right) ** 2])
    return float(np.sqrt(np.mean(squared)))


def tone_metrics(
    source_rgb: np.ndarray,
    rgba: np.ndarray,
    sample_mask: np.ndarray,
) -> dict:
    valid = sample_mask & (rgba[..., 3] > 180)
    source_pixels = source_rgb[valid].astype(np.float64)
    pixels = rgba[valid, :3].astype(np.float64)
    source_mean = np.mean(source_pixels, axis=0)
    mean = np.mean(pixels, axis=0)
    source_luma = float(np.dot(source_mean, [0.299, 0.587, 0.114]))
    luma = float(np.dot(mean, [0.299, 0.587, 0.114]))
    return {
        "pixels": int(len(pixels)),
        "source_mean_rgb": source_mean.round(2).tolist(),
        "mean_rgb": mean.round(2).tolist(),
        "rgb_mean_abs_error": round(float(np.mean(np.abs(source_mean - mean))), 3),
        "source_luma": round(source_luma, 3),
        "luma": round(luma, 3),
        "luma_gap": round(abs(source_luma - luma), 3),
    }


def draw_mask_outline(image: Image.Image, mask: np.ndarray, color: tuple[int, int, int], width: int = 1) -> None:
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    draw = ImageDraw.Draw(image)
    for contour in contours:
        points = [(int(point[0][0]), int(point[0][1])) for point in contour]
        if len(points) > 1:
            draw.line(points + [points[0]], fill=color, width=width)


def checker_canvas() -> Image.Image:
    yy, xx = np.indices((CANVAS[1], CANVAS[0]))
    cells = ((xx // 16) + (yy // 16)) % 2
    rgb = np.where(cells[..., None] == 0, 232, 205).astype(np.uint8)
    rgb = np.repeat(rgb, 3, axis=2) if rgb.shape[2] == 1 else rgb
    return Image.fromarray(rgb, "RGB").convert("RGBA")


def make_preview(
    source_rgb: np.ndarray,
    before: Image.Image,
    after: Image.Image,
    jaw_mask: np.ndarray,
) -> None:
    source = Image.fromarray(source_rgb, "RGB")
    before_bg = checker_canvas()
    before_bg.alpha_composite(before)
    after_bg = checker_canvas()
    after_bg.alpha_composite(after)

    source = source.convert("RGBA")
    draw_mask_outline(source, jaw_mask, (0, 190, 220), 1)
    draw_mask_outline(before_bg, jaw_mask, (0, 190, 220), 1)
    draw_mask_outline(before_bg, np.asarray(before)[..., 3] > 24, (235, 68, 79), 1)
    draw_mask_outline(after_bg, jaw_mask, (0, 190, 220), 1)
    draw_mask_outline(after_bg, np.asarray(after)[..., 3] > 24, (38, 190, 110), 1)

    crop = (440, 125, 592, 246)
    scale = 4
    panels = [
        ("source + target contour", source),
        ("before: red / target: cyan", before_bg),
        ("after: green / target: cyan", after_bg),
    ]
    panel_width = (crop[2] - crop[0]) * scale
    panel_height = (crop[3] - crop[1]) * scale
    output = Image.new("RGB", (panel_width * len(panels), panel_height + 34), "white")
    draw = ImageDraw.Draw(output)
    for index, (label, panel) in enumerate(panels):
        resized = panel.crop(crop).convert("RGB").resize((panel_width, panel_height), Image.Resampling.NEAREST)
        output.paste(resized, (index * panel_width, 34))
        draw.text((index * panel_width + 8, 10), label, fill=(20, 20, 20))
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    output.save(PREVIEW_PATH)


def main() -> None:
    placement = read_json(PLACEMENT_PATH)
    lock = read_json(LOCK_PATH)
    layer = find_layer(placement, "head_face_base")
    transform = lock.get("locked_layers", {}).get("head_face_base", layer)
    source_file = GPT_DIR / layer["file"]
    if source_file.resolve() == OUTPUT_PATH.resolve():
        fallback = GPT_DIR / "alpha" / "gpt_head_face_base_candidate_04_source_tone_alpha.png"
        if fallback.exists():
            source_file = fallback

    source_rgb = np.asarray(Image.open(SOURCE_PATH).convert("RGB"))
    raw_image = Image.open(source_file).convert("RGBA")
    raw_rgba = np.asarray(raw_image).copy()
    before = render_full_canvas(raw_image, transform)
    before_rgba = np.asarray(before)
    face_box = [float(value) for value in lock["source_guides"]["source_face"]]
    skin_component = source_skin_component(source_rgb, face_box)
    jaw_mask, jaw_info = extract_source_jaw_mask(source_rgb, face_box, skin_component)
    tone_delta, tone_stats, tone_sample = calculate_tone_delta(
        source_rgb, before_rgba, skin_component, face_box
    )

    toned = apply_tone_delta(raw_rgba, tone_delta)
    effective = effective_transform(raw_image, transform)
    corrected = warp_lower_face(toned, jaw_mask, effective, jaw_info["start_y"])
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(corrected, "RGBA").save(OUTPUT_PATH)

    after_image = Image.fromarray(corrected, "RGBA")
    after = render_full_canvas(after_image, transform)
    after_rgba = np.asarray(after)
    before_rmse = contour_rmse(before_rgba[..., 3], jaw_mask)
    after_rmse = contour_rmse(after_rgba[..., 3], jaw_mask)
    tone_before = tone_metrics(source_rgb, before_rgba, tone_sample)
    tone_after = tone_metrics(source_rgb, after_rgba, tone_sample)
    after_bbox = alpha_bbox(corrected)
    after_full_bbox = alpha_bbox(after_rgba)
    validation = {
        "jaw_contour_improved": after_rmse < before_rmse,
        "jaw_contour_rmse_at_most_2px": after_rmse <= 2.0,
        "chin_matches_source_within_1px": abs((after_full_bbox[3] - 1) - jaw_info["chin_y"]) <= 1,
        "tone_luma_gap_at_most_2": tone_after["luma_gap"] <= 2.0,
        "tone_improved": tone_after["luma_gap"] < tone_before["luma_gap"],
    }
    validation["ok"] = all(validation.values())
    if not validation["ok"]:
        raise RuntimeError(f"Head base refinement did not pass validation: {validation}")

    old_placement_version = placement.get("version")
    placement["version"] = "chisa_gpt_parts_layout_v19_source_jaw_tone_head_base"
    placement["rule"] = (
        "User-reviewed feature placement remains authoritative. head_face_base follows the original source jaw contour "
        "and sampled skin tone without changing its locked transform. hair_back preserves the locked outer silhouette "
        "and keeps accessory_hair_ribbon separate."
    )
    layer["file"] = str(OUTPUT_PATH.relative_to(GPT_DIR)).replace("\\", "/")
    layer["source_bbox"] = after_bbox
    layer["anchor_source"] = "manual_source_jaw_contour_and_skin_tone_calibration"

    old_lock_version = lock.get("version")
    target_lock_version = "chisa_placement_lock_v12_source_jaw_tone_head_base"
    if old_lock_version != target_lock_version:
        lock["previous_version"] = old_lock_version
    lock["version"] = target_lock_version
    lock["placement_mode"] = "manual_jaw_lock_with_source_contour_and_tone_calibrated_head_base"
    lock["head_face_base_refined_at"] = "2026-07-13"
    lock["locked_layers"]["head_face_base"]["anchor_source"] = (
        "manual_source_jaw_contour_and_skin_tone_calibration"
    )
    lock.setdefault("rules", {})["head_face_base_source_fit"] = (
        "Preserve the locked head transform; regenerate the base from the original jaw contour and safe skin-tone samples."
    )

    write_json(PLACEMENT_PATH, placement)
    write_json(LOCK_PATH, lock)
    make_preview(source_rgb, before, after, jaw_mask)

    report = {
        "version": "chisa_head_face_base_source_jaw_tone_v1",
        "ok": True,
        "source": str(SOURCE_PATH.relative_to(ROOT)).replace("\\", "/"),
        "input_candidate": str(source_file.relative_to(ROOT)).replace("\\", "/"),
        "output_candidate": str(OUTPUT_PATH.relative_to(ROOT)).replace("\\", "/"),
        "review_preview": str(PREVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
        "placement_version_before": old_placement_version,
        "placement_version_after": placement["version"],
        "lock_version_before": old_lock_version,
        "lock_version_after": lock["version"],
        "transform_preserved": {
            "left": float(transform["left"]),
            "top": float(transform["top"]),
            "scale": float(transform["scale"]),
        },
        "source_face_guide": face_box,
        "jaw_extraction": jaw_info,
        "tone_calibration": tone_stats,
        "metrics": {
            "jaw_contour_rmse_before_px": round(before_rmse, 3),
            "jaw_contour_rmse_after_px": round(after_rmse, 3),
            "head_full_bbox_before": alpha_bbox(before_rgba),
            "head_full_bbox_after": after_full_bbox,
            "tone_before": tone_before,
            "tone_after": tone_after,
        },
        "validation": validation,
    }
    write_json(REPORT_PATH, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
