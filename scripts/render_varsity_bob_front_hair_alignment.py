"""Render the source-measured parting anchor and front-bang boundaries."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v24.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_alignment_overlay_v2.png"
CROP = (330, 45, 510, 225)


def local(values: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in values], dtype=np.int32)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    front = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["hair_front"]
    x0, y0, x1, y1 = CROP
    crop = source[y0:y1, x0:x1].copy()
    for path in front["root_rays"]:
        cv2.polylines(crop, [local(path, x0, y0)], False, (238, 220, 70), 1, cv2.LINE_AA)
    for path in front["bang_tip_sections"]:
        cv2.polylines(crop, [local(path, x0, y0)], False, (218, 92, 255), 1, cv2.LINE_AA)
    cv2.polylines(crop, [local(front["front_side_seam_left"], x0, y0)], False, (90, 222, 252), 2, cv2.LINE_AA)
    cv2.polylines(crop, [local(front["front_side_seam_right"], x0, y0)], False, (90, 222, 252), 2, cv2.LINE_AA)
    root = front["parting_root"]
    root_local = (root[0] - x0, root[1] - y0)
    cv2.drawMarker(crop, root_local, (80, 235, 255), cv2.MARKER_CROSS, 7, 1, cv2.LINE_AA)
    cv2.circle(crop, root_local, 4, (80, 235, 255), 1, cv2.LINE_AA)
    cv2.putText(crop, f"parting {root[0]},{root[1]}", (root_local[0] + 6, root_local[1] - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.28, (80, 235, 255), 1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "FRONT HAIR - SOURCE PARTING + INK / SKIN BOUNDARIES", (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.47, (232, 232, 232), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
