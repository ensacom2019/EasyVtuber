"""Keep only the darkest source ink around the accepted front-hair guide."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
GUIDE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v13_source_ink_minus_brow_alpha.png"
DARKEST_TRACE = OUTPUT_DIR / "front_hair_darkest_ink_trace_v1.png"
ACTIVE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v15_darkest_ink_alpha.png"
ACTIVE_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v15_darkest_ink_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_darkest_ink_review_v1.png"
REPORT = OUTPUT_DIR / "front_hair_darkest_ink_report_v1.json"
SEMANTIC_REPORT = OUTPUT_DIR / "front_hair_semantic_silhouette_report_v4.json"

BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.int32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.int32)
DARKEST_LUMA_MAX = 42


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
    guide = cv2.imread(str(GUIDE_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or guide is None or not SEMANTIC_REPORT.exists():
        raise FileNotFoundError("darkest-ink input is missing")
    semantic = json.loads(SEMANTIC_REPORT.read_text(encoding="utf-8"))
    anchor_mask = np.zeros_like(guide)
    for x, y in semantic.get("left_lock_source_anchors", []):
        cv2.circle(anchor_mask, (int(x), int(y)), 2, 255, -1, cv2.LINE_8)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    guide_centerline = skeletonize(guide >= 8)
    guide_distance = cv2.distanceTransform((~guide_centerline).astype(np.uint8), cv2.DIST_L2, 5)

    brow_mask = np.zeros_like(guide)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(brow_mask, [brow.reshape(-1, 1, 2)], False, 255, 7, cv2.LINE_8)

    darkest = (gray <= DARKEST_LUMA_MAX) & (guide_distance <= 3.0) & (brow_mask == 0)
    raw_trace = skeletonize(darkest).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(raw_trace, connectivity=8)
    clean_trace = np.zeros_like(raw_trace)
    removed_components = 0
    removed_pixels = 0
    preserved_anchor_components = 0
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        touches_reviewed_anchor = bool(np.any((labels == label) & (anchor_mask > 0)))
        if area >= 4 or touches_reviewed_anchor:
            clean_trace[labels == label] = 1
            if area < 4:
                preserved_anchor_components += 1
        else:
            removed_components += 1
            removed_pixels += area
    cv2.imwrite(str(DARKEST_TRACE), clean_trace * 255)

    smooth = cv2.GaussianBlur(clean_trace * 255, (0, 0), 0.65)
    smooth[smooth < 6] = 0
    smooth[brow_mask > 0] = 0
    support = smooth >= 6
    cv2.imwrite(str(ACTIVE_ALPHA), smooth)

    overlay = np.zeros((*smooth.shape, 4), dtype=np.uint8)
    overlay[support, :3] = (235, 190, 76)
    overlay[:, :, 3] = smooth
    cv2.imwrite(str(ACTIVE_OVERLAY), overlay)

    previous = source.copy()
    previous[guide >= 8] = (235, 190, 76)
    darkest_panel = source.copy()
    darkest_panel[clean_trace > 0] = (235, 190, 76)
    smooth_panel = blend_guide(source, smooth)
    x0, y0, x1, y1 = 320, 70, 515, 245
    panels = [
        labelled_panel(previous[y0:y1, x0:x1], "PREVIOUS SOURCE INK", cv2.INTER_NEAREST),
        labelled_panel(darkest_panel[y0:y1, x0:x1], "DARKEST SOURCE INK <= 42", cv2.INTER_NEAREST),
        labelled_panel(smooth_panel[y0:y1, x0:x1], "DARKEST INK SMOOTHED", cv2.INTER_CUBIC),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2]]))

    distance_to_core = cv2.distanceTransform((clean_trace == 0).astype(np.uint8), cv2.DIST_L2, 5)
    drift = distance_to_core[support]
    component_count = cv2.connectedComponents(support.astype(np.uint8), connectivity=8)[0] - 1
    checks = {
        "all_trace_pixels_are_luma_42_or_darker": bool(np.all((clean_trace == 0) | (gray <= DARKEST_LUMA_MAX))),
        "all_darkest_core_pixels_are_preserved": bool(np.all(smooth[clean_trace > 0] >= 6)),
        "smoothing_drift_max_within_2px": float(np.max(drift)) <= 2.0,
        "brow_overlap_is_zero": not bool(np.any(support & (brow_mask > 0))),
        "only_sub_4px_unanchored_components_are_removed": all(
            int(stats[label, cv2.CC_STAT_AREA]) < 4
            and not bool(np.any((labels == label) & (anchor_mask > 0)))
            for label in range(1, count)
            if not np.any(clean_trace[labels == label])
        ),
    }
    payload = {
        "version": "varsity_bob_front_hair_darkest_ink_v1",
        "rule": "retain only source luminance 42 or darker within 3px of the accepted guide, remove components under 4px, and antialias at sigma 0.65",
        "metrics": {
            "darkest_luminance_max": DARKEST_LUMA_MAX,
            "raw_darkest_pixels": int(np.sum(raw_trace)),
            "clean_darkest_pixels": int(np.sum(clean_trace)),
            "removed_short_component_count": removed_components,
            "removed_short_pixel_count": removed_pixels,
            "preserved_sub_4px_anchor_component_count": preserved_anchor_components,
            "active_support_pixels": int(np.sum(support)),
            "active_component_count": int(component_count),
            "support_drift_max_px": round(float(np.max(drift)), 4),
        },
        "checks": checks,
        "artifacts": {
            "darkest_trace": "outputs/generated/varsity_bob/front_hair_darkest_ink_trace_v1.png",
            "active_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_alpha.png",
            "active_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_darkest_ink_review_v1.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (DARKEST_TRACE, ACTIVE_ALPHA, ACTIVE_OVERLAY, REVIEW, REPORT):
        print(path)
    if not all(checks.values()):
        raise SystemExit("darkest-ink promotion failed")


if __name__ == "__main__":
    main()
