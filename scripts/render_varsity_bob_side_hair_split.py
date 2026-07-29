"""Render the full non-bang hair mass split left/right at the parting root."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v24.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "side_hair_crown_split_overlay_v2.png"
CROP = (270, 45, 560, 320)


def polygon(side: dict) -> np.ndarray:
    values = (
        side["parting_to_outer"]
        + side["outer_edge"][1:]
        + side["lower_inner_boundary"][1:]
        + list(reversed(side["center_divide"][:-1]))
    )
    return np.array([[round(x), round(y)] for x, y in values], dtype=np.int32)


def local(values: np.ndarray, x0: int, y0: int) -> np.ndarray:
    return values - np.array([x0, y0], dtype=np.int32)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    data = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    crop = source[y0:y1, x0:x1].copy()
    colours = {
        "hair_side_left": (62, 196, 238),
        "hair_side_right": (96, 224, 142),
    }
    for key, colour in colours.items():
        side = data[key]
        cv2.polylines(crop, [local(np.array(side["parting_to_outer"], dtype=np.int32), x0, y0)], False, colour, 1, cv2.LINE_AA)
        cv2.polylines(crop, [local(np.array(side["outer_edge"], dtype=np.int32), x0, y0)], False, colour, 1, cv2.LINE_AA)
        cv2.polylines(crop, [local(np.array(side["lower_inner_boundary"], dtype=np.int32), x0, y0)], False, colour, 1, cv2.LINE_AA)
    split = np.array([[round(x - x0), round(y - y0)] for x, y in data["hair_side_left"]["visible_crown_split"]], dtype=np.int32)
    cv2.polylines(crop, [split], False, (245, 245, 245), 1, cv2.LINE_AA)
    for section in data["hair_front"]["bang_tip_sections"]:
        line = np.array([[round(x - x0), round(y - y0)] for x, y in section], dtype=np.int32)
        cv2.polylines(crop, [line], False, (222, 104, 255), 1, cv2.LINE_AA)
    root = data["hair_side_left"]["parting_root"]
    cv2.circle(crop, (root[0] - x0, root[1] - y0), 3, (245, 245, 245), 1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "SIDE HAIR: FULL NON-BANG MASS SPLIT AT PARTING / PINK = FRONT BANGS", (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (232, 232, 232), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
