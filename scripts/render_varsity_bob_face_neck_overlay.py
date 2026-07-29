"""Render a source overlay for reviewing the separate face and neck contours."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
GUIDE = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "face_neck_split_overlay_v5.png"
CROP = (340, 185, 525, 385)


def local_points(points: list[list[float]], origin: tuple[int, int]) -> np.ndarray:
    return np.array([[round(x - origin[0]), round(y - origin[1])] for x, y in points], dtype=np.int32)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    groups = guide["groups"]
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    face = local_points(groups["head_face_base"]["visible_face_contour"], (x0, y0))
    neck = local_points(groups["neck_base"]["visible_neck_contour"], (x0, y0))
    cv2.polylines(crop, [face], False, (220, 224, 76), 2, cv2.LINE_AA)
    cv2.polylines(crop, [neck], False, (255, 152, 200), 2, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "actual face / visible neck cut boundaries", (12, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
