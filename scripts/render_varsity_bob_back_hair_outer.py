"""Render only the source-facing exterior contour of the back hair."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v4.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_outer_overlay_v3.png"
CROP = (270, 45, 560, 320)


def local(points: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in points], dtype=np.int32)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    data = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["hair_back"]
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    for key in ("outer_left", "outer_right"):
        cv2.polylines(crop, [local(data[key], x0, y0)], False, (96, 230, 156), 1, cv2.LINE_AA)
    cv2.polylines(crop, [local(data["lower_inner_boundary"], x0, y0)], False, (255, 184, 74), 1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "BACK HAIR - OUTER TRACE + JAW-LOCKED LOWER CLOSURE", (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (232, 232, 232), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
