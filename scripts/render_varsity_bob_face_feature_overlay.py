"""Render the reviewed cheek, nose, and mouth anchors over the source."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
GUIDE = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "face_feature_alignment_overlay_v1.png"
CROP = (350, 190, 515, 315)


def local(points: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in points], dtype=np.int32)


def mark(image: np.ndarray, point: list[float], x0: int, y0: int, colour: tuple[int, int, int]) -> None:
    x, y = round(point[0] - x0), round(point[1] - y0)
    cv2.circle(image, (x, y), 4, colour, 1, cv2.LINE_AA)
    cv2.line(image, (x - 7, y), (x + 7, y), colour, 1, cv2.LINE_AA)
    cv2.line(image, (x, y - 7), (x, y + 7), colour, 1, cv2.LINE_AA)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    face = guide["groups"]["head_face_base"]
    features = guide["groups"]["face_features"]
    cv2.polylines(crop, [local(face["visible_face_contour"], x0, y0)], False, (220, 224, 76), 2, cv2.LINE_AA)
    cv2.polylines(crop, [local(features["mouth"], x0, y0)], False, (154, 110, 255), 2, cv2.LINE_AA)
    mark(crop, features["nose"][0], x0, y0, (68, 196, 255))
    mark(crop, features["mouth_center"], x0, y0, (154, 110, 255))
    enlarged = cv2.resize(crop, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "source cheek / nose / mouth anchors", (12, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
