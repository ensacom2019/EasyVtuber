"""Reject front-hair masks that include face or side-hair regions."""

from __future__ import annotations

import json
from pathlib import Path

import cv2


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_visible_coverage_report_v1.json"


def main() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    mask = cv2.imread(str(ROOT / report["mask"]), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise FileNotFoundError(report["mask"])
    errors: list[str] = []
    for item in report["samples"]["hair"]:
        x, y = item["point"]
        if int(mask[y, x]) < 245:
            errors.append(f"front-hair sample is transparent at {(x, y)}")
    for group in ("skin_gaps", "non_front"):
        for item in report["samples"][group]:
            x, y = item["point"]
            if int(mask[y, x]) > 12:
                errors.append(f"{group} sample remains in front hair at {(x, y)}")
    if report.get("classification") != "visible_geometry_mask_not_final_painted_part":
        errors.append("front-hair mask is misclassified as final painted artwork")
    if errors:
        for error in errors:
            print(f"FRONT HAIR COVERAGE REJECTED: {error}")
        raise SystemExit(1)
    print("FRONT HAIR COVERAGE ACCEPTED AS A PARTING-CONNECTED REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
