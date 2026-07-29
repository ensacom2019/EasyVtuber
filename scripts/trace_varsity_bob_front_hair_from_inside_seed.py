"""Trace source edges near the mapped filled front-hair seed boundary."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
SEED = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_mapped_mask_v2.png"
EDGE_MASK_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_nearby_edge_mask_v1.png"
OVERLAY_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_nearby_edge_overlay_v1.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_nearby_edge_review_v1.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_nearby_edge_report_v1.json"
CROP = (270, 70, 535, 315)


def checkerboard(height: int, width: int, tile: int = 12) -> np.ndarray:
    yy, xx = np.indices((height, width))
    cells = (xx // tile + yy // tile) % 2
    board = np.where(cells[..., None] == 0, 52, 38).astype(np.uint8)
    return np.repeat(board, 3, axis=2)


def remove_short_components(mask: np.ndarray, minimum_pixels: int = 12) -> tuple[np.ndarray, list[int]]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    sizes: list[int] = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area >= minimum_pixels:
            cleaned[labels == label] = 255
            sizes.append(area)
    return cleaned, sorted(sizes, reverse=True)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    seed = cv2.imread(str(SEED), cv2.IMREAD_GRAYSCALE)
    if source is None:
        raise FileNotFoundError(SOURCE)
    if seed is None:
        raise FileNotFoundError(SEED)

    seed = np.where(seed > 0, 255, 0).astype(np.uint8)
    outer = cv2.dilate(seed, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    search_band = cv2.bitwise_and(outer, cv2.bitwise_not(seed))

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    canny = cv2.Canny(blurred, 28, 82, L2gradient=True)
    nearby = cv2.bitwise_and(canny, search_band)
    hair_like = (gray <= 105).astype(np.float32)
    local_hair_fraction = cv2.boxFilter(hair_like, cv2.CV_32F, (7, 7), normalize=True)
    nearby[local_hair_fraction < 0.34] = 0
    nearby = np.where(skeletonize(nearby > 0), 255, 0).astype(np.uint8)
    nearby, component_sizes = remove_short_components(nearby)
    cv2.imwrite(str(EDGE_MASK_OUTPUT), nearby)

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[:, :, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.where(nearby > 0, 245, 0).astype(np.uint8)
    cv2.imwrite(str(OVERLAY_OUTPUT), overlay)

    x0, y0, x1, y1 = CROP
    source_crop = source[y0:y1, x0:x1]
    seed_crop = seed[y0:y1, x0:x1]
    edge_crop = nearby[y0:y1, x0:x1]
    red = np.full_like(source_crop, (32, 40, 255))
    seed_alpha = (seed_crop[..., None].astype(np.float32) / 255.0) * 0.55
    seed_panel = np.round(source_crop * (1.0 - seed_alpha) + red * seed_alpha).astype(np.uint8)
    edge_panel = source_crop.copy()
    edge_panel[edge_crop > 0] = (235, 190, 76)

    panels = []
    for panel, title in ((seed_panel, "MAPPED INTERIOR SEED"), (edge_panel, "SOURCE EDGES WITHIN SEED BOUNDARY BAND")):
        enlarged = cv2.resize(panel, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
        header = np.full((40, enlarged.shape[1], 3), 24, dtype=np.uint8)
        cv2.putText(header, title, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (232, 232, 232), 1, cv2.LINE_AA)
        panels.append(np.vstack([header, enlarged]))
    separator = np.full((panels[0].shape[0], 8, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW_OUTPUT), np.hstack([panels[0], separator, panels[1]]))

    report = {
        "version": "varsity_bob_front_hair_inside_seed_nearby_edges_v1",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "mapped_seed": "outputs/generated/varsity_bob/front_hair_inside_seed_mapped_mask_v2.png",
        "edge_mask": "outputs/generated/varsity_bob/front_hair_inside_seed_nearby_edge_mask_v1.png",
        "overlay": "outputs/generated/varsity_bob/front_hair_inside_seed_nearby_edge_overlay_v1.png",
        "review": "outputs/generated/varsity_bob/front_hair_inside_seed_nearby_edge_review_v1.png",
        "search_band": {"outside_px": 8, "inside_px": 0, "direction": "outward_from_user_seed"},
        "edge_detector": {"type": "Canny", "low": 28, "high": 82, "l2_gradient": True},
        "hair_context_filter": {"gray_max": 105, "window_px": 7, "minimum_fraction": 0.34},
        "minimum_component_pixels": 12,
        "kept_component_count": len(component_sizes),
        "kept_edge_pixel_count": int(np.count_nonzero(nearby)),
        "largest_components_px": component_sizes[:20],
        "classification": "source_edge_candidates_near_user_filled_seed_not_final_outline",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(EDGE_MASK_OUTPUT)
    print(OVERLAY_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
