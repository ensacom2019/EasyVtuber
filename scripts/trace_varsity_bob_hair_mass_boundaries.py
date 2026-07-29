"""Extract hair-mass silhouette and hair/skin boundaries for detailed front-hair review."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
MASK_OUTPUT = OUTPUT_DIR / "front_hair_mass_mask_v1.png"
REVIEW_OUTPUT = OUTPUT_DIR / "front_hair_mass_boundaries_review_v1.png"
DETAIL_EDGE_REVIEW_OUTPUT = OUTPUT_DIR / "front_hair_detail_edges_review_v1.png"
REPORT_OUTPUT = OUTPUT_DIR / "front_hair_mass_boundaries_report_v1.json"
HEAD_CROP = (270, 45, 560, 320)


def fill_small_holes(mask: np.ndarray, maximum_area: float) -> np.ndarray:
    result = mask.copy()
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return result
    for contour, node in zip(contours, hierarchy[0]):
        if node[3] >= 0 and cv2.contourArea(contour) <= maximum_area:
            cv2.drawContours(result, [contour], -1, 255, cv2.FILLED)
    return result


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    x0, y0, x1, y1 = HEAD_CROP
    crop_gray = gray[y0:y1, x0:x1]

    dark = np.where(crop_gray <= 150, 255, 0).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    seed_x, seed_y = 430 - x0, 100 - y0
    selected_label = int(labels[seed_y, seed_x])
    if selected_label == 0:
        raise RuntimeError("crown seed did not land in the hair component")
    selected = np.where(labels == selected_label, 255, 0).astype(np.uint8)
    selected = fill_small_holes(selected, 220.0)

    full_mask = np.zeros_like(gray)
    full_mask[y0:y1, x0:x1] = selected
    cv2.imwrite(str(MASK_OUTPUT), full_mask)

    contours, hierarchy = cv2.findContours(selected, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    review = source.copy()
    records = []
    if hierarchy is not None:
        for index, (contour, node) in enumerate(zip(contours, hierarchy[0])):
            area = float(cv2.contourArea(contour))
            if area < 20:
                continue
            shifted = contour + np.array([[[x0, y0]]], dtype=np.int32)
            is_hole = node[3] >= 0
            colour = (70, 220, 255) if not is_hole else (235, 190, 76)
            cv2.drawContours(review, [shifted], -1, colour, 1, cv2.LINE_AA)
            x, y, width, height = cv2.boundingRect(shifted)
            records.append({
                "index": index,
                "area": round(area, 1),
                "bbox": [int(x), int(y), int(x + width - 1), int(y + height - 1)],
                "role": "hair_outer_silhouette" if not is_hole else "hair_internal_hole_boundary",
                "parent": int(node[3]),
            })

    crop = review[y0:y1, x0:x1]
    enlarged = cv2.resize(crop, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
    header = np.full((42, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "HAIR MASS: YELLOW OUTER / CYAN INTERNAL SKIN-GAP BOUNDARIES", (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.47, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([header, enlarged]))

    canny = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 24, 72, L2gradient=True)
    detail = np.zeros_like(canny)
    detail[145:225, 335:515] = canny[145:225, 335:515]
    detail[175:295, 310:385] = canny[175:295, 310:385]
    detail_review = source.copy()
    detail_review[detail > 0] = (235, 190, 76)
    detail_crop = detail_review[120:310, 295:525]
    detail_enlarged = cv2.resize(detail_crop, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_CUBIC)
    detail_header = np.full((42, detail_enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(detail_header, "RAW SOURCE EDGES: LEFT FLYAWAYS + FOREHEAD HAIR/SKIN BAND", (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.47, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(DETAIL_EDGE_REVIEW_OUTPUT), np.vstack([detail_header, detail_enlarged]))

    report = {
        "version": "varsity_bob_hair_mass_boundaries_v1",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "gray_threshold_max": 150,
        "seed": [430, 100],
        "head_crop": list(HEAD_CROP),
        "mask": "outputs/generated/varsity_bob/front_hair_mass_mask_v1.png",
        "review": "outputs/generated/varsity_bob/front_hair_mass_boundaries_review_v1.png",
        "detail_edge_review": "outputs/generated/varsity_bob/front_hair_detail_edges_review_v1.png",
        "contours": records,
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(MASK_OUTPUT)
    print(REVIEW_OUTPUT)
    print(DETAIL_EDGE_REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
