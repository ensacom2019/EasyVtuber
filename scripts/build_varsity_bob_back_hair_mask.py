"""Build a back-hair draw-through mask while preserving source background holes."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
GUIDE = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v4.json"
MASK_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_drawthrough_mask_v4.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_drawthrough_mask_review_v4.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "back_hair_drawthrough_mask_report_v4.json"
CROP = (270, 45, 560, 320)


def polygon(points: list[list[float]]) -> np.ndarray:
    return np.array([[round(x), round(y)] for x, y in points], dtype=np.int32)


def checkerboard(height: int, width: int, tile: int = 12) -> np.ndarray:
    yy, xx = np.indices((height, width))
    cells = (xx // tile + yy // tile) % 2
    board = np.where(cells[..., None] == 0, 214, 174).astype(np.uint8)
    return np.repeat(board, 3, axis=2)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    back = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["hair_back"]
    height, width = source.shape[:2]

    outer = back["outer_left"] + back["lower_inner_boundary"][1:-1] + list(reversed(back["outer_right"]))
    volume = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(volume, [polygon(outer)], 255, cv2.LINE_AA)

    head = np.zeros_like(volume)
    cv2.fillPoly(head, [polygon(guide["groups"]["head_face_base"]["full_head_boundary"])], 255, cv2.LINE_AA)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY).astype(np.float32)
    chroma = source.max(axis=2).astype(np.float32) - source.min(axis=2).astype(np.float32)
    background_strength = np.clip((gray - 195.0) * 12.0 - np.maximum(chroma - 12.0, 0.0) * 10.0, 0.0, 255.0)
    removable_background = (head == 0) & (background_strength > 0)

    alpha = volume.astype(np.float32)
    alpha[removable_background] = np.minimum(alpha[removable_background], 255.0 - background_strength[removable_background])
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.6)
    alpha[volume == 0] = 0
    alpha = np.clip(alpha, 0, 255).astype(np.uint8)

    MASK_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(MASK_OUTPUT), alpha)

    x0, y0, x1, y1 = CROP
    mask_crop = alpha[y0:y1, x0:x1]
    board = checkerboard(y1 - y0, x1 - x0)
    fill_colour = np.full_like(board, (43, 45, 51), dtype=np.uint8)
    mix = mask_crop[..., None].astype(np.float32) / 255.0
    review = (fill_colour * mix + board * (1.0 - mix)).astype(np.uint8)
    review = cv2.resize(review, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
    header = np.full((34, review.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "BACK HAIR MASK - CHECKERBOARD SHOWS REMOVED BACKGROUND", (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([header, review]))

    hole_samples = [[390, 65], [291, 180], [289, 220], [545, 230], [540, 250], [320, 290]]
    excluded_neck_garment_samples = [[391, 312], [400, 315], [430, 315], [470, 315], [478, 312]]
    ys, xs = np.nonzero(alpha)
    report = {
        "version": "varsity_bob_back_hair_drawthrough_mask_v4_garment_excluded",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "mask": "outputs/generated/varsity_bob/back_hair_drawthrough_mask_v4.png",
        "review": "outputs/generated/varsity_bob/back_hair_drawthrough_mask_review_v4.png",
        "classification": "geometry_mask_not_final_painted_part",
        "policy": back["mask_policy"],
        "alpha_bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "opaque_pixels": int(np.count_nonzero(alpha >= 250)),
        "partial_alpha_pixels": int(np.count_nonzero((alpha > 0) & (alpha < 250))),
        "transparent_hole_samples": [{"point": point, "alpha": int(alpha[point[1], point[0]])} for point in hole_samples],
        "excluded_neck_garment_samples": [{"point": point, "alpha": int(alpha[point[1], point[0]])} for point in excluded_neck_garment_samples],
        "drawthrough_samples": [
            {"point": [432, 120], "alpha": int(alpha[120, 432])},
            {"point": [430, 250], "alpha": int(alpha[250, 430])},
        ],
        "review_status": "candidate_pending_checkerboard_review",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(MASK_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
