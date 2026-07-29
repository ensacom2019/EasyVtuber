"""Render the inferred hair-excluded head volume over the source."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "head_cranium_measurement_v4.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "head_cranium_overlay_v4.png"
CROP = (315, 35, 540, 325)


def local(points: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in points], dtype=np.int32)


def dashed_polyline(image: np.ndarray, points: np.ndarray, colour: tuple[int, int, int]) -> None:
    for index in range(len(points) - 1):
        if index % 2 == 0:
            cv2.line(image, tuple(points[index]), tuple(points[index + 1]), colour, 2, cv2.LINE_AA)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    measurement = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    full = local(measurement["full_head_boundary"], x0, y0)
    hidden = local(measurement["hidden_cranium_contour"], x0, y0)
    face_count = len(measurement["full_head_boundary"]) - len(measurement["hidden_cranium_contour"]) + 1
    face = full[:face_count]
    fill = crop.copy()
    cv2.fillPoly(fill, [full], (96, 182, 125), cv2.LINE_AA)
    crop = cv2.addWeighted(fill, 0.18, crop, 0.82, 0)
    cv2.polylines(crop, [face], False, (220, 224, 76), 2, cv2.LINE_AA)
    dashed_polyline(crop, hidden, (96, 230, 156))
    top = measurement["cranium_top"]
    cv2.circle(crop, (round(top[0] - x0), round(top[1] - y0)), 4, (96, 230, 156), 1, cv2.LINE_AA)
    parting = measurement["visible_parting_reference"]
    cv2.circle(crop, (round(parting[0] - x0), round(parting[1] - y0)), 3, (255, 196, 68), 1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "rolled cranium estimate - parting anchored, hair excluded", (12, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 230), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
