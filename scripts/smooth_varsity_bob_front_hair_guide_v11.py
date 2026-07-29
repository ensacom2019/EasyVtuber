"""Smooth the accepted source-ink front-hair guide without moving its core."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
BASE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v11_blue_minus_brow_alpha.png"
SOURCE_TRACE = OUTPUT_DIR / "front_hair_full_blue_source_ink_trace_v1.png"
RAW_ALPHA = OUTPUT_DIR / "front_hair_boundary_v13_source_ink_minus_brow_alpha.png"
SMOOTH_ALPHA = OUTPUT_DIR / "front_hair_boundary_v14_smoothed_source_ink_alpha.png"
SMOOTH_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v14_smoothed_source_ink_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_smoothed_source_ink_review_v1.png"
REPORT = OUTPUT_DIR / "front_hair_smoothed_source_ink_report_v1.json"

BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.int32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.int32)


def labelled_panel(image: np.ndarray, title: str, interpolation: int) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=3.0, fy=3.0, interpolation=interpolation)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def blend_guide(source: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    amount = (alpha.astype(np.float32) / 255.0)[:, :, None]
    cyan = np.full_like(source, (235, 190, 76))
    return np.round(source.astype(np.float32) * (1.0 - amount) + cyan.astype(np.float32) * amount).astype(np.uint8)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    base = cv2.imread(str(BASE_ALPHA), cv2.IMREAD_GRAYSCALE)
    trace = cv2.imread(str(SOURCE_TRACE), cv2.IMREAD_GRAYSCALE)
    raw = cv2.imread(str(RAW_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or base is None or trace is None or raw is None:
        raise FileNotFoundError("front-hair smoothing input is missing")

    count, labels, stats, _ = cv2.connectedComponentsWithStats((trace > 0).astype(np.uint8), connectivity=8)
    clean_trace = np.zeros_like(trace)
    removed_components = 0
    removed_pixels = 0
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area >= 4:
            clean_trace[labels == label] = 255
        else:
            removed_components += 1
            removed_pixels += area

    brow_mask = np.zeros_like(raw)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(brow_mask, [brow.reshape(-1, 1, 2)], False, 255, 7, cv2.LINE_8)

    clean_support = ((base >= 8) | (clean_trace > 0)) & (brow_mask == 0)
    smooth = cv2.GaussianBlur(clean_support.astype(np.uint8) * 255, (0, 0), 0.65)
    smooth[smooth < 6] = 0
    smooth[brow_mask > 0] = 0
    smooth_support = smooth >= 6
    cv2.imwrite(str(SMOOTH_ALPHA), smooth)

    overlay = np.zeros((*smooth.shape, 4), dtype=np.uint8)
    overlay[smooth_support, :3] = (235, 190, 76)
    overlay[:, :, 3] = smooth
    cv2.imwrite(str(SMOOTH_OVERLAY), overlay)

    raw_panel = source.copy()
    raw_panel[raw >= 8] = (235, 190, 76)
    clean_panel = source.copy()
    clean_panel[clean_support] = (235, 190, 76)
    smooth_panel = blend_guide(source, smooth)
    x0, y0, x1, y1 = 320, 125, 515, 245
    panels = [
        labelled_panel(raw_panel[y0:y1, x0:x1], "RAW PIXEL TRACE", cv2.INTER_NEAREST),
        labelled_panel(clean_panel[y0:y1, x0:x1], "SHORT NOISE REMOVED", cv2.INTER_NEAREST),
        labelled_panel(smooth_panel[y0:y1, x0:x1], "SMOOTH ANTIALIASED GUIDE", cv2.INTER_CUBIC),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2]]))

    distance_to_core = cv2.distanceTransform((~clean_support).astype(np.uint8), cv2.DIST_L2, 5)
    drift = distance_to_core[smooth_support]
    component_count = cv2.connectedComponents(smooth_support.astype(np.uint8), connectivity=8)[0] - 1
    checks = {
        "all_clean_core_pixels_are_preserved": bool(np.all(smooth[clean_support] >= 6)),
        "smoothed_support_p95_within_1_5px": float(np.percentile(drift, 95)) <= 1.5,
        "smoothed_support_max_within_2px": float(np.max(drift)) <= 2.0,
        "brow_overlap_is_zero": not bool(np.any(smooth_support & (brow_mask > 0))),
        "only_sub_4px_source_components_are_removed": removed_pixels <= 7,
    }
    payload = {
        "version": "varsity_bob_front_hair_smoothed_source_ink_v1",
        "rule": "remove only source-trace components smaller than 4 pixels, preserve the accepted core, and antialias with sigma 0.65",
        "metrics": {
            "removed_short_component_count": removed_components,
            "removed_short_pixel_count": removed_pixels,
            "clean_core_pixels": int(np.sum(clean_support)),
            "smoothed_support_pixels": int(np.sum(smooth_support)),
            "smoothed_component_count": int(component_count),
            "support_drift_p95_px": round(float(np.percentile(drift, 95)), 4),
            "support_drift_max_px": round(float(np.max(drift)), 4),
        },
        "checks": checks,
        "artifacts": {
            "smoothed_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v14_smoothed_source_ink_alpha.png",
            "smoothed_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v14_smoothed_source_ink_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_smoothed_source_ink_review_v1.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (SMOOTH_ALPHA, SMOOTH_OVERLAY, REVIEW, REPORT):
        print(path)
    if not all(checks.values()):
        raise SystemExit("front-hair smoothing failed")


if __name__ == "__main__":
    main()
