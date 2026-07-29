"""Reject back-hair masks that retain source background inside the exterior."""

from __future__ import annotations

import json
from pathlib import Path

import cv2


ROOT = Path(__file__).resolve().parents[1]
MASK_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_drawthrough_mask_v4.png"
REPORT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_drawthrough_mask_report_v4.json"


def main() -> None:
    mask = cv2.imread(str(MASK_PATH), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise FileNotFoundError(MASK_PATH)
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    for item in report["transparent_hole_samples"]:
        x, y = item["point"]
        if int(mask[y, x]) > 12:
            errors.append(f"background hole remains opaque at {(x, y)}")
    for item in report["excluded_neck_garment_samples"]:
        x, y = item["point"]
        if int(mask[y, x]) > 12:
            errors.append(f"neck or garment remains in back-hair mask at {(x, y)}")
    for item in report["drawthrough_samples"]:
        x, y = item["point"]
        if int(mask[y, x]) < 245:
            errors.append(f"hidden back-hair draw-through was cut out at {(x, y)}")
    if report.get("classification") != "geometry_mask_not_final_painted_part":
        errors.append("mask is misclassified as a finished painted part")
    if errors:
        for error in errors:
            print(f"BACK HAIR MASK REJECTED: {error}")
        raise SystemExit(1)
    print("BACK HAIR MASK ACCEPTED AS A BACKGROUND-HOLE-PRESERVING, GARMENT-EXCLUDED REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
