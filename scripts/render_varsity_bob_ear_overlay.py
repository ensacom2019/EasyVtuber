"""Render visible and hair-occluded ear guides over the immutable source."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "ear_anchor_measurement_v2.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "ear_alignment_overlay_v2.png"
CROP = (480, 195, 520, 255)


def local(points: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in points], dtype=np.int32)


def dashed_polyline(image: np.ndarray, points: np.ndarray, colour: tuple[int, int, int]) -> None:
    for index in range(len(points) - 1):
        if index % 2 == 0:
            cv2.line(image, tuple(points[index]), tuple(points[index + 1]), colour, 1, cv2.LINE_AA)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    measurement = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    ear = measurement["ears"]["viewer_right_character_left"]
    outer = local(ear["visible_outer"], x0, y0)
    inner = local(ear["inner_fold"], x0, y0)
    attachment = local(ear["face_attachment"], x0, y0)
    hidden_root = local(ear["hidden_root_connection"], x0, y0)
    cv2.polylines(crop, [outer], False, (96, 230, 156), 1, cv2.LINE_AA)
    cv2.polylines(crop, [inner], False, (255, 152, 110), 1, cv2.LINE_AA)
    dashed_polyline(crop, attachment, (154, 110, 255))
    dashed_polyline(crop, hidden_root, (200, 152, 255))
    pivot = ear["pivot_candidate"]
    cv2.circle(crop, (round(pivot[0] - x0), round(pivot[1] - y0)), 2, (96, 230, 156), 1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=10, fy=10, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "right ear: outer / fold / root", (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (230, 230, 230), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
