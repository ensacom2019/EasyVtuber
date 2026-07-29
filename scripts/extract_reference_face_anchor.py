from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "outputs" / "live2d" / "chisa_anime25d_preview"


def component_boxes(mask: np.ndarray) -> list[dict]:
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    boxes = []
    for label in range(1, count):
        x, y, w, h, area = stats[label]
        if area <= 0:
            continue
        boxes.append(
            {
                "label": int(label),
                "bbox": [int(x), int(y), int(x + w), int(y + h)],
                "area": int(area),
                "center": [float(centroids[label][0]), float(centroids[label][1])],
            }
        )
    return boxes


def detect_eye_anchors(rgb: np.ndarray) -> dict:
    h, w, _ = rgb.shape
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    yy, xx = np.indices((h, w))

    red = (
        (r > 115)
        & (r > g + 28)
        & (r > b + 12)
        & (xx > w * 0.25)
        & (xx < w * 0.76)
        & (yy > h * 0.34)
        & (yy < h * 0.55)
    )
    red = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
    candidates = [
        box
        for box in component_boxes(red)
        if 10 <= box["area"] <= 700
        and 3 <= box["bbox"][2] - box["bbox"][0] <= w * 0.04
        and 3 <= box["bbox"][3] - box["bbox"][1] <= h * 0.05
    ]
    if len(candidates) < 2:
        raise RuntimeError("Could not detect two red eye anchors from the reference image.")

    candidates.sort(key=lambda item: item["area"], reverse=True)
    best_pair = None
    best_score = -1.0
    for i, left in enumerate(candidates):
        for right in candidates[i + 1 :]:
            lx, ly = left["center"]
            rx, ry = right["center"]
            if lx > rx:
                left, right = right, left
                lx, ly = left["center"]
                rx, ry = right["center"]
            dx = rx - lx
            dy = abs(ry - ly)
            if dx < w * 0.12 or dx > w * 0.32 or dy > h * 0.035:
                continue
            pair_center_x = (lx + rx) / 2
            expected_dx = w * 0.165
            score = (
                min(left["area"] + right["area"], 500)
                - dy * 18
                - abs(pair_center_x - w * 0.5) * 1.4
                - abs(dx - expected_dx) * 0.35
            )
            if score > best_score:
                best_pair = (left, right)
                best_score = score
    if not best_pair:
        candidates.sort(key=lambda item: item["center"][0])
        best_pair = (candidates[0], candidates[-1])

    left, right = best_pair
    x0 = min(left["bbox"][0], right["bbox"][0])
    y0 = min(left["bbox"][1], right["bbox"][1])
    x1 = max(left["bbox"][2], right["bbox"][2])
    y1 = max(left["bbox"][3], right["bbox"][3])
    cx = (left["center"][0] + right["center"][0]) / 2
    eye_y = (left["center"][1] + right["center"][1]) / 2
    eye_span = max(1.0, right["center"][0] - left["center"][0])
    return {
        "eye_left": [round(left["center"][0], 2), round(left["center"][1], 2)],
        "eye_right": [round(right["center"][0], 2), round(right["center"][1], 2)],
        "eye_line_y": round(eye_y, 2),
        "eye_pair_bbox": [int(x0), int(y0), int(x1), int(y1)],
        "face_center_x": round(cx, 2),
        "eye_span": round(eye_span, 2),
    }


def build_skin_mask(rgb: np.ndarray, eye: dict) -> tuple[np.ndarray, list[int]]:
    h, w, _ = rgb.shape
    cx = float(eye["face_center_x"])
    eye_y = float(eye["eye_line_y"])
    face_w = max(float(eye["eye_span"]) * 2.35, w * 0.28)
    roi = [
        max(0, round(cx - face_w * 0.66)),
        max(0, round(eye_y - face_w * 0.50)),
        min(w, round(cx + face_w * 0.66)),
        min(h, round(eye_y + face_w * 0.88)),
    ]

    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
    lum = (0.299 * r + 0.587 * g + 0.114 * b)
    yy, xx = np.indices((h, w))
    inside_roi = (xx >= roi[0]) & (xx < roi[2]) & (yy >= roi[1]) & (yy < roi[3])

    skin = (
        inside_roi
        & (r > 120)
        & (g > 72)
        & (b > 58)
        & (r >= g - 4)
        & (r > b + 18)
        & (g > b - 10)
        & ((r - g) < 95)
        & (lum > 105)
    )
    skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)

    count, labels, stats, centroids = cv2.connectedComponentsWithStats(skin.astype(np.uint8), 8)
    seed = np.array([cx, eye_y + face_w * 0.22])
    best_label = 0
    best_score = -1.0
    for label in range(1, count):
        area = stats[label, cv2.CC_STAT_AREA]
        if area < 100:
            continue
        centroid = centroids[label]
        distance = float(np.linalg.norm(centroid - seed))
        score = area - distance * 18
        if score > best_score:
            best_label = label
            best_score = score
    if best_label == 0:
        raise RuntimeError("Could not isolate a visible skin face component.")

    face = labels == best_label
    lower_limit = round(eye_y + face_w * 0.74)
    neck_cut = detect_neck_cut(face, float(eye["face_center_x"]), float(eye["eye_line_y"]), float(eye["eye_span"]))
    if neck_cut is not None:
        lower_limit = min(lower_limit, neck_cut)
    face &= yy <= lower_limit
    face = cv2.morphologyEx(face.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((13, 13), np.uint8)).astype(bool)
    return face, roi


def detect_neck_cut(mask: np.ndarray, cx: float, eye_y: float, eye_span: float) -> int | None:
    y0 = max(0, round(eye_y + eye_span * 0.45))
    y1 = min(mask.shape[0] - 1, round(eye_y + eye_span * 1.08))
    if y1 <= y0:
        return None

    samples = []
    for y in range(y0, y1 + 1):
        xs = np.where(mask[y])[0]
        if xs.size < 8:
            continue
        left = int(xs.min())
        right = int(xs.max())
        center = (left + right) / 2
        if abs(center - cx) > eye_span * 0.42:
            continue
        samples.append((y, right - left + 1))
    if len(samples) < 12:
        return None

    best_y = None
    best_score = 0.0
    for index, (y, width) in enumerate(samples):
        before = [w for _, w in samples[max(0, index - 8) : index + 1]]
        after = [w for _, w in samples[index + 1 : index + 14]]
        if len(before) < 4 or len(after) < 4:
            continue
        before_med = float(np.median(before))
        after_med = float(np.median(after))
        if width > eye_span * 0.72:
            continue
        expansion = after_med / max(1.0, width)
        taper = before_med / max(1.0, width)
        score = expansion * 1.4 + taper
        if expansion >= 1.45 and score > best_score:
            best_y = y
            best_score = score
    if best_y is None:
        return None
    return int(best_y + 2)


def mask_bbox(mask: np.ndarray) -> list[int]:
    ys, xs = np.where(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def nearest_mask_point(mask: np.ndarray, target_x: float, y_min: float, y_max: float, side: str) -> list[int]:
    ys, xs = np.where(mask)
    band = (ys >= y_min) & (ys <= y_max)
    if not np.any(band):
        band = np.ones_like(ys, dtype=bool)
    xs = xs[band]
    ys = ys[band]
    if side == "left":
        idx = int(np.argmin(xs))
    elif side == "right":
        idx = int(np.argmax(xs))
    else:
        idx = int(np.argmin(np.abs(xs - target_x)))
    return [int(xs[idx]), int(ys[idx])]


def chin_point(mask: np.ndarray, target_x: float, face_width: float, y_min: float) -> list[int]:
    ys, xs = np.where(mask)
    band = (ys >= y_min) & (np.abs(xs - target_x) <= face_width * 0.28)
    if not np.any(band):
        band = ys >= y_min
    xs = xs[band]
    ys = ys[band]
    max_y = int(ys.max())
    bottom = np.abs(ys - max_y) <= 2
    return [int(np.median(xs[bottom])), max_y]


def extract_anchor(image_path: Path) -> tuple[dict, np.ndarray, np.ndarray]:
    image = Image.open(image_path).convert("RGB")
    rgb = np.array(image)
    eye = detect_eye_anchors(rgb)
    face_mask, roi = build_skin_mask(rgb, eye)
    bbox = mask_bbox(face_mask)
    x0, y0, x1, y1 = bbox
    cx = float(eye["face_center_x"])
    eye_y = float(eye["eye_line_y"])
    face_width = max(1.0, x1 - x0)
    chin = chin_point(face_mask, cx, face_width, eye_y)
    cheek_y0 = eye_y + (chin[1] - eye_y) * 0.22
    cheek_y1 = eye_y + (chin[1] - eye_y) * 0.62
    left_cheek = nearest_mask_point(face_mask, cx, cheek_y0, cheek_y1, "left")
    right_cheek = nearest_mask_point(face_mask, cx, cheek_y0, cheek_y1, "right")
    top_band = face_mask.copy()
    top_band[:, : max(0, round(cx - (x1 - x0) * 0.34))] = False
    top_band[:, min(face_mask.shape[1], round(cx + (x1 - x0) * 0.34)) :] = False
    top_bbox = mask_bbox(top_band) if np.any(top_band) else bbox
    forehead_top_y = top_bbox[1]

    anchor = {
        "method": "visible_face_anchor_v1",
        "source_image": str(image_path),
        "roi": roi,
        "visible_face_bbox": bbox,
        "visible_face_center": [round((left_cheek[0] + right_cheek[0]) / 2, 2), round((forehead_top_y + chin[1]) / 2, 2)],
        "forehead_skin_top_y": int(forehead_top_y),
        "chin": chin,
        "left_cheek": left_cheek,
        "right_cheek": right_cheek,
        **eye,
    }
    return anchor, face_mask, rgb


def save_preview(anchor: dict, face_mask: np.ndarray, rgb: np.ndarray, output_path: Path) -> None:
    image = Image.fromarray(rgb, "RGB").convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    overlay_arr = np.array(overlay)
    overlay_arr[face_mask] = [20, 180, 230, 64]
    overlay = Image.fromarray(overlay_arr, "RGBA")
    image.alpha_composite(overlay)
    draw = ImageDraw.Draw(image, "RGBA")
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 26)
        small = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 20)
    except OSError:
        font = None
        small = None

    contours, _ = cv2.findContours(face_mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        points = [(int(p[0][0]), int(p[0][1])) for p in contour]
        if len(points) > 2:
            draw.line(points + [points[0]], fill=(20, 180, 230, 255), width=5)

    x0, y0, x1, y1 = anchor["visible_face_bbox"]
    draw.rectangle([x0, y0, x1, y1], outline=(20, 180, 230, 160), width=2)
    draw.text((x0, max(0, y0 - 32)), "visible face mask", fill=(20, 180, 230, 255), font=font)

    eye_y = anchor["eye_line_y"]
    draw.line([(x0 - 30, eye_y), (x1 + 30, eye_y)], fill=(230, 55, 70, 220), width=3)
    for key, color in [
        ("eye_left", (230, 55, 70, 255)),
        ("eye_right", (230, 55, 70, 255)),
        ("chin", (40, 120, 255, 255)),
        ("left_cheek", (255, 180, 20, 255)),
        ("right_cheek", (255, 180, 20, 255)),
    ]:
        x, y = anchor[key]
        draw.ellipse([x - 9, y - 9, x + 9, y + 9], fill=color)
        draw.text((x + 12, y - 14), key, fill=color, font=small)
    fx, fy = anchor["visible_face_center"]
    draw.ellipse([fx - 7, fy - 7, fx + 7, fy + 7], outline=(255, 255, 255, 255), width=3)
    draw.text((fx + 12, fy - 14), "face center", fill=(255, 255, 255, 255), font=small)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    anchor, face_mask, rgb = extract_anchor(args.image)
    out_dir = args.output_dir
    preview_path = out_dir / "previews" / "reference_face_anchor_new.png"
    json_path = out_dir / "reference_face_anchor.json"
    save_preview(anchor, face_mask, rgb, preview_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(anchor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "preview": str(preview_path), "anchor": anchor}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
