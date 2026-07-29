"""Measure the varsity_bob source with the anime-face-detector landmark model.

The detector produces 28 anime-specific face landmarks.  This script keeps its
raw result separate from the reviewed source guide so a bad automatic fit cannot
silently become a rig anchor.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from anime_face_detector import create_detector


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
RAW_JSON = OUTPUT_DIR / "anime_face_detector_raw_v1.json"
OVERLAY = OUTPUT_DIR / "anime_face_detector_eye_overlay_v1.png"

# Hysts/anime-face-detector uses these 28 landmarks: jaw 0..4, brows 5..10,
# eyes 11..16 and 17..22, nose 23, mouth 24..27.
EYE_GROUPS = {
    "viewer_left": [11, 12, 13, 16, 15, 14],
    "viewer_right": [17, 18, 19, 22, 21, 20],
}


def rounded_point(point: np.ndarray) -> list[float]:
    return [round(float(point[0]), 3), round(float(point[1]), 3)]


def eye_measurement(image: np.ndarray, keypoints: np.ndarray, indices: list[int]) -> dict[str, object]:
    points = keypoints[indices, :2]
    confidences = keypoints[indices, 2]
    center = points.mean(axis=0)
    left_x, top_y = points.min(axis=0)
    right_x, bottom_y = points.max(axis=0)
    iris_mask = np.zeros(image.shape[:2], dtype=np.uint8)
    polygon = np.round(points).astype(np.int32)
    cv2.fillPoly(iris_mask, [polygon], 255)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    warm_pigment = (
        (hsv[:, :, 0] >= 5)
        & (hsv[:, :, 0] <= 25)
        & (hsv[:, :, 1] >= 80)
        & (iris_mask > 0)
    )
    iris_y, iris_x = np.where(warm_pigment)
    if len(iris_x) == 0:
        raise RuntimeError("No iris pigment pixels found inside a detected eye contour")
    saturation = hsv[iris_y, iris_x, 1].astype(float)
    darkness = 1.0 + (255.0 - hsv[iris_y, iris_x, 2].astype(float)) / 255.0
    iris_center = np.array([
        np.average(iris_x, weights=saturation * darkness),
        np.average(iris_y, weights=saturation * darkness),
    ])
    return {
        "indices": indices,
        "points": [rounded_point(point) for point in points],
        "center": rounded_point(center),
        "bbox": [round(float(left_x), 3), round(float(top_y), 3), round(float(right_x), 3), round(float(bottom_y), 3)],
        "width": round(float(right_x - left_x), 3),
        "height": round(float(bottom_y - top_y), 3),
        "mean_confidence": round(float(confidences.mean()), 4),
        "min_confidence": round(float(confidences.min()), 4),
        "iris_color_center": rounded_point(iris_center),
        "iris_color_pixels": int(len(iris_x)),
        "iris_color_method": "warm high-saturation pigment centroid within the detector eye polygon",
    }


def draw_overlay(image: np.ndarray, keypoints: np.ndarray, measurements: dict[str, dict[str, object]]) -> np.ndarray:
    crop_x0, crop_y0, crop_x1, crop_y1 = 335, 180, 515, 265
    crop = image[crop_y0:crop_y1, crop_x0:crop_x1].copy()
    colors = {"viewer_left": (72, 224, 220), "viewer_right": (255, 196, 65)}

    for eye_name in EYE_GROUPS:
        measurement = measurements[eye_name]
        color = colors[eye_name]
        indices = measurement["indices"]
        points = np.array([keypoints[index, :2] - [crop_x0, crop_y0] for index in indices], dtype=np.int32)
        cv2.polylines(crop, [points], True, color, 1, cv2.LINE_AA)
        for point in points:
            cv2.circle(crop, tuple(point), 2, color, -1, cv2.LINE_AA)
        center = np.array(measurement["center"], dtype=float) - [crop_x0, crop_y0]
        center = center.astype(int)
        cv2.circle(crop, tuple(center), 2, (255, 255, 255), 1, cv2.LINE_AA)
        iris_center = np.array(measurement["iris_color_center"], dtype=float) - [crop_x0, crop_y0]
        cv2.drawMarker(crop, tuple(iris_center.astype(int)), color, cv2.MARKER_CROSS, 9, 1, cv2.LINE_AA)

    roll = measurements["roll_degrees"]
    enlarged = cv2.resize(crop, None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, f"anime detector eye baseline {roll:+.2f} deg", (12, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)

    detector = create_detector("yolov3", device="cpu")
    predictions = detector(image)
    if len(predictions) != 1:
        raise RuntimeError(f"Expected one near-frontal anime face, found {len(predictions)}")

    prediction = predictions[0]
    keypoints = np.asarray(prediction["keypoints"], dtype=float)
    measurements = {name: eye_measurement(image, keypoints, indices) for name, indices in EYE_GROUPS.items()}
    left_center = np.array(measurements["viewer_left"]["center"], dtype=float)
    right_center = np.array(measurements["viewer_right"]["center"], dtype=float)
    roll_degrees = math.degrees(math.atan2(right_center[1] - left_center[1], right_center[0] - left_center[0]))
    measurements["roll_degrees"] = round(roll_degrees, 3)

    left = measurements["viewer_left"]
    right = measurements["viewer_right"]
    width_ratio = min(left["width"], right["width"]) / max(left["width"], right["width"])
    height_ratio = min(left["height"], right["height"]) / max(left["height"], right["height"])
    acceptance = {
        "single_face_detected": True,
        "minimum_eye_keypoint_confidence": round(min(left["min_confidence"], right["min_confidence"]), 4),
        "eye_width_ratio": round(width_ratio, 4),
        "eye_height_ratio": round(height_ratio, 4),
        "automatic_landmarks_allowed_as_review_candidate": bool(min(left["min_confidence"], right["min_confidence"]) >= 0.8 and width_ratio >= 0.85 and height_ratio >= 0.85),
        "note": "Automatic landmarks remain a review candidate until the source overlay is approved. They are never promoted by detection confidence alone.",
    }

    payload = {
        "version": "varsity_bob_anime_face_detector_raw_v1",
        "tool": "hysts/anime-face-detector",
        "model": {"detector": "yolov3", "landmarks": "hrnetv2", "device": "cpu"},
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "coordinate_origin": "source image upper-left",
        "face_bbox": [round(float(value), 3) for value in prediction["bbox"]],
        "eye_measurements": measurements,
        "raw_keypoints": [[round(float(value), 3) for value in point] for point in keypoints],
        "acceptance": acceptance,
        "overlay": OVERLAY.relative_to(ROOT).as_posix(),
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    cv2.imwrite(str(OVERLAY), draw_overlay(image, keypoints, measurements))
    print(json.dumps({"raw_json": str(RAW_JSON), "overlay": str(OVERLAY), "acceptance": acceptance}, indent=2))


if __name__ == "__main__":
    main()
