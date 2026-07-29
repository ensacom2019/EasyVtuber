"""Promote the reviewed blue front-hair guide after subtracting brows only."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
BLUE_INPUT = OUTPUT_DIR / "front_hair_boundary_v10_material_aware_alpha.png"
ACTIVE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v11_blue_minus_brow_alpha.png"
ACTIVE_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v11_blue_minus_brow_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_blue_minus_brow_review_v1.png"
REPORT = OUTPUT_DIR / "front_hair_blue_minus_brow_report_v1.json"

BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.int32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.int32)


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_NEAREST)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    blue_input = cv2.imread(str(BLUE_INPUT), cv2.IMREAD_GRAYSCALE)
    if source is None or blue_input is None:
        raise FileNotFoundError("blue front-hair input is missing")

    brow_mask = np.zeros_like(blue_input)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(brow_mask, [brow.reshape(-1, 1, 2)], False, 255, 3, cv2.LINE_8)

    active = blue_input.copy()
    input_support = blue_input >= 8
    overlap = input_support & (brow_mask > 0)
    active[brow_mask > 0] = 0
    active_support = active >= 8

    cv2.imwrite(str(ACTIVE_ALPHA), active)
    overlay = np.zeros((*active.shape, 4), dtype=np.uint8)
    overlay[active_support, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.round(active.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(ACTIVE_OVERLAY), overlay)

    before = source.copy()
    before[input_support] = (235, 190, 76)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(before, [brow.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    after = source.copy()
    after[active_support] = (235, 190, 76)

    x0, y0, x1, y1 = 325, 135, 505, 240
    panels = [
        labelled_panel(before[y0:y1, x0:x1], "BLUE INPUT / RED BROW"),
        labelled_panel(after[y0:y1, x0:x1], "ACTIVE BLUE MINUS BROW"),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1]]))

    input_pixels = int(np.sum(input_support))
    removed_pixels = int(np.sum(overlap))
    active_pixels = int(np.sum(active_support))
    active_component_count = cv2.connectedComponents(active_support.astype(np.uint8), connectivity=8)[0] - 1
    checks = {
        "active_is_subset_of_reviewed_blue": bool(np.all(~active_support | input_support)),
        "brow_overlap_is_zero": not bool(np.any(active_support & (brow_mask > 0))),
        "only_brow_overlap_was_removed": active_pixels == input_pixels - removed_pixels,
        "at_least_95_percent_of_blue_is_preserved": active_pixels >= input_pixels * 0.95,
    }
    payload = {
        "version": "varsity_bob_front_hair_blue_minus_brow_v1",
        "rule": "use the reviewed blue front-hair guide unchanged and subtract only the registered eyebrow paths",
        "metrics": {
            "input_blue_pixels": input_pixels,
            "removed_brow_overlap_pixels": removed_pixels,
            "active_blue_pixels": active_pixels,
            "retained_ratio": round(active_pixels / input_pixels, 6),
            "active_component_count": int(active_component_count),
        },
        "checks": checks,
        "artifacts": {
            "input_blue": "outputs/generated/varsity_bob/front_hair_boundary_v10_material_aware_alpha.png",
            "active_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v11_blue_minus_brow_alpha.png",
            "active_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v11_blue_minus_brow_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_blue_minus_brow_review_v1.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (ACTIVE_ALPHA, ACTIVE_OVERLAY, REVIEW, REPORT):
        print(path)
    if not all(checks.values()):
        raise SystemExit("blue-minus-brow promotion failed")


if __name__ == "__main__":
    main()
