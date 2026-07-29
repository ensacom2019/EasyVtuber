"""Render the approved right-brow line over the immutable source."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
GUIDE = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "right_brow_alignment_overlay_v4.png"
CROP = (430, 184, 505, 210)


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    crop = image[y0:y1, x0:x1].copy()
    points = np.array([[x - x0, y - y0] for x, y in guide["groups"]["face_features"]["brow_right"]], dtype=np.int32)
    cv2.polylines(crop, [points], False, (220, 224, 76), 1, cv2.LINE_AA)
    for point in points:
        cv2.circle(crop, tuple(point), 1, (220, 224, 76), -1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=10, fy=10, interpolation=cv2.INTER_CUBIC)
    header = np.full((32, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "source-inked right eyebrow", (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (230, 230, 230), 1, cv2.LINE_AA)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), np.vstack([header, enlarged]))
    print(OUTPUT)


if __name__ == "__main__":
    main()
