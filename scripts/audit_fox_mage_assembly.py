"""Create a review-only face analysis for the fox mage assembled candidate.

It combines hysts/anime-face-detector landmarks with a source-colour skin
contour.  Neither result is artwork and neither can be promoted directly to a
Live2D part; this script only records the geometry that generated parts must
follow.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np
from anime_face_detector import create_detector


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/generated/fox_mage/reference_first_v1/step_03_assembled_candidate.png"
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
PREVIEW = OUT / "step_03_candidate_face_analysis.png"
REPORT = OUT / "step_03_candidate_face_analysis.json"

EYES = {
    "viewer_left": [11, 12, 13, 16, 15, 14],
    "viewer_right": [17, 18, 19, 22, 21, 20],
}


def point(value: np.ndarray) -> list[float]:
    return [round(float(value[0]), 3), round(float(value[1]), 3)]


def pigment_center(image: np.ndarray, points: np.ndarray) -> list[float]:
    mask = np.zeros(image.shape[:2], dtype=np.uint8)
    cv2.fillPoly(mask, [np.round(points).astype(np.int32)], 255)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    warm = (mask > 0) & (hsv[:, :, 0] >= 5) & (hsv[:, :, 0] <= 27) & (hsv[:, :, 1] >= 75)
    ys, xs = np.where(warm)
    if not len(xs):
        return point(points.mean(axis=0))
    weights = hsv[ys, xs, 1].astype(float) + (255 - hsv[ys, xs, 2].astype(float)) * 0.35
    return [round(float(np.average(xs, weights=weights)), 3), round(float(np.average(ys, weights=weights)), 3)]


def visible_skin_contour(image: np.ndarray, bbox: np.ndarray, face_center: np.ndarray, chin_y: float) -> np.ndarray:
    """Return the largest central peach component, never a generic face oval."""
    height, width = image.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in bbox[:4]]
    pad_x, pad_y = 28, 22
    x0, y0 = max(0, x0 - pad_x), max(0, y0 - pad_y)
    x1, y1 = min(width, x1 + pad_x), min(height, y1 + pad_y)
    # Promote before arithmetic.  uint8 addition wraps around and can turn a
    # dark hair pixel into a false skin match near a cheek boundary.
    b, g, r = (channel.astype(np.int16) for channel in cv2.split(image))
    # Brown hair shares red dominance with skin.  Require the brighter peach
    # range as well, otherwise the contour jumps into the fringe and becomes
    # unusable as a jaw/cheek review guide.
    skin = (
        (r > 155) & (g > 118) & (b > 105)
        & (r > g + 8) & (r < g + 92) & (g >= b - 4) & (g < b + 72)
        & (np.indices((height, width))[1] >= x0) & (np.indices((height, width))[1] < x1)
        & (np.indices((height, width))[0] >= y0) & (np.indices((height, width))[0] < y1)
    ).astype(np.uint8)
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    count, labels, stats, centers = cv2.connectedComponentsWithStats(skin, 8)
    target = np.asarray(face_center, dtype=float)
    best, best_score = 0, float("-inf")
    for label in range(1, count):
        area = float(stats[label, cv2.CC_STAT_AREA])
        if area < 100:
            continue
        distance = float(np.linalg.norm(centers[label] - target))
        score = area - distance * 30
        if score > best_score:
            best, best_score = label, score
    result = (labels == best).astype(np.uint8) * 255
    # Neck shares the same contiguous skin material, but the detector's middle
    # jaw landmark is the stage-1 boundary.  Neck belongs to the one-piece body
    # layer in stage 2, never to the head contour.
    result[int(round(chin_y)) + 3 :, :] = 0
    return result


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    detector = create_detector("yolov3", device="cpu")
    predictions = detector(image)
    if len(predictions) != 1:
        raise RuntimeError(f"Expected one near-front face, received {len(predictions)}")
    prediction = predictions[0]
    keypoints = np.asarray(prediction["keypoints"], dtype=float)
    face_bbox = np.asarray(prediction["bbox"], dtype=float)
    features: dict[str, dict[str, object]] = {}
    for name, indices in EYES.items():
        points = keypoints[indices, :2]
        features[name] = {
            "landmark_indices": indices,
            "contour": [point(p) for p in points],
            "bbox": [round(float(points[:, 0].min()), 3), round(float(points[:, 1].min()), 3), round(float(points[:, 0].max()), 3), round(float(points[:, 1].max()), 3)],
            "center": point(points.mean(axis=0)),
            "iris_center": pigment_center(image, points),
            "minimum_confidence": round(float(keypoints[indices, 2].min()), 4),
        }
    left_center = np.asarray(features["viewer_left"]["center"], dtype=float)
    right_center = np.asarray(features["viewer_right"]["center"], dtype=float)
    roll = math.degrees(math.atan2(right_center[1] - left_center[1], right_center[0] - left_center[0]))
    face_center = (left_center + right_center) / 2
    skin = visible_skin_contour(image, face_bbox, face_center, keypoints[2, 1])
    contours, _ = cv2.findContours(skin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    pad = 38
    x0 = max(0, int(face_bbox[0]) - pad)
    y0 = max(0, int(face_bbox[1]) - pad)
    x1 = min(image.shape[1], int(face_bbox[2]) + pad)
    y1 = min(image.shape[0], int(face_bbox[3]) + pad)
    review = image[y0:y1, x0:x1].copy()
    for contour in contours:
        shifted = contour.copy()
        shifted[:, :, 0] -= x0
        shifted[:, :, 1] -= y0
        cv2.drawContours(review, [shifted], -1, (221, 213, 49), 1, cv2.LINE_AA)
    colors = {"viewer_left": (230, 207, 64), "viewer_right": (81, 174, 255)}
    for name, feature in features.items():
        color = colors[name]
        contour = np.asarray(feature["contour"], dtype=float)
        contour -= [x0, y0]
        cv2.polylines(review, [np.round(contour).astype(np.int32)], True, color, 1, cv2.LINE_AA)
        for xy in contour:
            cv2.circle(review, tuple(np.round(xy).astype(int)), 2, color, -1, cv2.LINE_AA)
        iris = np.asarray(feature["iris_center"], dtype=float) - [x0, y0]
        cv2.drawMarker(review, tuple(np.round(iris).astype(int)), color, cv2.MARKER_CROSS, 10, 1, cv2.LINE_AA)
    jaw = keypoints[0:5, :2] - [x0, y0]
    cv2.polylines(review, [np.round(jaw).astype(np.int32)], False, (218, 220, 56), 1, cv2.LINE_AA)
    brow_left = keypoints[5:8, :2] - [x0, y0]
    brow_right = keypoints[8:11, :2] - [x0, y0]
    cv2.polylines(review, [np.round(brow_left).astype(np.int32), np.round(brow_right).astype(np.int32)], False, (53, 176, 255), 1, cv2.LINE_AA)
    nose = keypoints[23, :2] - [x0, y0]
    mouth = keypoints[24:28, :2] - [x0, y0]
    cv2.drawMarker(review, tuple(np.round(nose).astype(int)), (79, 221, 255), cv2.MARKER_TILTED_CROSS, 10, 1, cv2.LINE_AA)
    cv2.polylines(review, [np.round(mouth).astype(np.int32)], False, (215, 81, 255), 1, cv2.LINE_AA)
    axis_top = [round(float(face_center[0])), round(float(keypoints[5:11, 1].mean()))]
    axis_bottom = [round(float(keypoints[2, 0])), round(float(keypoints[2, 1]))]
    cv2.line(review, (axis_top[0] - x0, axis_top[1] - y0), (axis_bottom[0] - x0, axis_bottom[1] - y0), (74, 229, 216), 1, cv2.LINE_AA)
    enlarged = cv2.resize(review, None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST)
    header = np.full((42, enlarged.shape[1], 3), 25, dtype=np.uint8)
    text = f"STEP 01  source face analysis | anime-face-detector + source skin contour | roll {roll:+.2f} deg"
    cv2.putText(header, text, (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (230, 235, 240), 1, cv2.LINE_AA)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(PREVIEW), np.vstack((header, enlarged)))
    report = {
        "version": "fox_mage_reference_first_v1_step_01",
        "stage": "face analysis only; no artwork extraction or generation",
        "sources": ["hysts/anime-face-detector (28 HRNet landmarks)", "source-colour connected skin contour"],
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "face_bbox": [round(float(v), 3) for v in face_bbox],
        "face_axis": {"top": axis_top, "bottom": axis_bottom, "roll_degrees": round(roll, 3)},
        "features": features,
        "jaw_landmarks": [point(p) for p in keypoints[0:5, :2]],
        "brow_landmarks": [point(p) for p in keypoints[5:11, :2]],
        "nose_landmark": point(keypoints[23, :2]),
        "mouth_landmarks": [point(p) for p in keypoints[24:28, :2]],
        "acceptance": {"single_face_detected": True, "minimum_eye_confidence": round(float(min(features['viewer_left']['minimum_confidence'], features['viewer_right']['minimum_confidence'])), 4), "requires_visual_review_before_stage_02": True},
        "preview": PREVIEW.relative_to(ROOT).as_posix(),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"preview": str(PREVIEW), "report": str(REPORT), "roll": report["face_axis"]["roll_degrees"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
