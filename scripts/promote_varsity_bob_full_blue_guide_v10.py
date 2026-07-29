"""Promote the user's full cyan front-hair guide and subtract brows only."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_full_blue_reference_v6.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
BASE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v11_blue_minus_brow_alpha.png"
MAPPED_CYAN = OUTPUT_DIR / "front_hair_full_blue_reference_mapped_v1.png"
CYAN_SKELETON = OUTPUT_DIR / "front_hair_full_blue_skeleton_v1.png"
SOURCE_TRACE = OUTPUT_DIR / "front_hair_full_blue_source_ink_trace_v1.png"
ACTIVE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v13_source_ink_minus_brow_alpha.png"
ACTIVE_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v13_source_ink_minus_brow_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_full_blue_source_ink_review_v2.png"
REPORT = OUTPUT_DIR / "front_hair_full_blue_source_ink_report_v2.json"

BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.int32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.int32)


def cyan_mask(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return (
        (hsv[:, :, 0] >= 78)
        & (hsv[:, :, 0] <= 100)
        & (hsv[:, :, 1] >= 120)
        & (hsv[:, :, 2] >= 150)
    ).astype(np.uint8) * 255


def estimate_registration(reference: np.ndarray, source: np.ndarray, cyan: np.ndarray) -> tuple[np.ndarray, dict]:
    ignore = cv2.dilate(cyan, np.ones((5, 5), dtype=np.uint8))
    ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
    src_gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    sift = cv2.SIFT_create(nfeatures=6000)
    ref_points, ref_descriptors = sift.detectAndCompute(ref_gray, 255 - ignore)
    src_points, src_descriptors = sift.detectAndCompute(src_gray, None)
    matches = cv2.BFMatcher().knnMatch(ref_descriptors, src_descriptors, k=2)
    good = [first for first, second in matches if first.distance < 0.72 * second.distance]
    points_a = np.float32([ref_points[item.queryIdx].pt for item in good])
    points_b = np.float32([src_points[item.trainIdx].pt for item in good])
    affine, inliers = cv2.estimateAffinePartial2D(
        points_a,
        points_b,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.0,
        maxIters=10000,
        confidence=0.999,
    )
    if affine is None or inliers is None:
        raise RuntimeError("failed to register the full-blue reference")
    prediction = cv2.transform(points_a[None], affine)[0]
    error = np.linalg.norm(prediction - points_b, axis=1)[inliers.ravel() > 0]
    return affine.astype(np.float32), {
        "sift_matches": len(good),
        "ransac_inliers": int(inliers.sum()),
        "median_reprojection_error_px": round(float(np.median(error)), 4),
        "max_inlier_error_px": round(float(np.max(error)), 4),
    }


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_NEAREST)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    reference = cv2.imread(str(REFERENCE), cv2.IMREAD_COLOR)
    base = cv2.imread(str(BASE_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or reference is None or base is None:
        raise FileNotFoundError("full-blue promotion input is missing")

    cyan = cyan_mask(reference)
    affine, registration = estimate_registration(reference, source, cyan)
    mapped = cv2.warpAffine(cyan, affine, (source.shape[1], source.shape[0]), flags=cv2.INTER_NEAREST)
    skeleton = skeletonize(mapped > 0).astype(np.uint8) * 255
    cv2.imwrite(str(MAPPED_CYAN), mapped)
    cv2.imwrite(str(CYAN_SKELETON), skeleton)

    brow_mask = np.zeros_like(base)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(brow_mask, [brow.reshape(-1, 1, 2)], False, 255, 7, cv2.LINE_8)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    guide_distance = cv2.distanceTransform((skeleton == 0).astype(np.uint8), cv2.DIST_L2, 5)
    dark_ink = (gray <= 66) & (guide_distance <= 3.0) & (brow_mask == 0)
    source_trace = skeletonize(dark_ink)
    trace_mask = source_trace.astype(np.uint8) * 255
    cv2.imwrite(str(SOURCE_TRACE), trace_mask)

    combined_support = (base >= 8) | source_trace
    removed_brow = combined_support & (brow_mask > 0)
    active_support = combined_support & (brow_mask == 0)
    active = active_support.astype(np.uint8) * 255
    cv2.imwrite(str(ACTIVE_ALPHA), active)

    overlay = np.zeros((*active.shape, 4), dtype=np.uint8)
    overlay[active_support, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.round(active.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(ACTIVE_OVERLAY), overlay)

    mapped_panel = source.copy()
    mapped_panel[mapped > 0] = (0, 235, 235)
    skeleton_panel = source.copy()
    skeleton_panel[source_trace] = (90, 225, 115)
    for brow in (BROW_LEFT, BROW_RIGHT):
        cv2.polylines(skeleton_panel, [brow.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    active_panel = source.copy()
    active_panel[active_support] = (235, 190, 76)

    x0, y0, x1, y1 = 320, 125, 515, 245
    panels = [
        labelled_panel(mapped_panel[y0:y1, x0:x1], "MAPPED USER CYAN"),
        labelled_panel(skeleton_panel[y0:y1, x0:x1], "SOURCE DARK INK / RED BROW"),
        labelled_panel(active_panel[y0:y1, x0:x1], "FINAL SOURCE INK MINUS BROW"),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2]]))

    base_support = base >= 8
    component_count = cv2.connectedComponents(active_support.astype(np.uint8), connectivity=8)[0] - 1
    skeleton_to_trace = cv2.distanceTransform((trace_mask == 0).astype(np.uint8), cv2.DIST_L2, 5)
    skeleton_supported_ratio = float(np.mean(skeleton_to_trace[skeleton > 0] <= 6.0))
    checks = {
        "registration_max_error_below_2px": registration["max_inlier_error_px"] < 2.0,
        "base_blue_is_preserved_except_brow": bool(np.all(~(base_support & (brow_mask == 0)) | active_support)),
        "active_brow_overlap_is_zero": not bool(np.any(active_support & (brow_mask > 0))),
        "all_added_geometry_comes_from_source_dark_ink": bool(np.all(~(active_support & ~base_support) | source_trace)),
        "all_source_trace_pixels_are_dark_ink": bool(np.all(~source_trace | (gray <= 66))),
        "user_guide_supported_by_source_ink": skeleton_supported_ratio >= 0.80,
    }
    payload = {
        "version": "varsity_bob_front_hair_full_blue_source_ink_v2",
        "rule": "use user cyan only as a search corridor, skeletonize source pixels with luminance at most 66 inside a 3px corridor, and subtract eyebrows",
        "registration": registration,
        "reference_to_source_affine": affine.tolist(),
        "metrics": {
            "reference_cyan_pixels": int(np.sum(cyan > 0)),
            "mapped_cyan_pixels": int(np.sum(mapped > 0)),
            "approved_skeleton_pixels": int(np.sum(skeleton > 0)),
            "source_dark_ink_pixels": int(np.sum(source_trace)),
            "user_guide_source_support_ratio": round(skeleton_supported_ratio, 4),
            "removed_brow_overlap_pixels": int(np.sum(removed_brow)),
            "active_blue_pixels": int(np.sum(active_support)),
            "active_component_count": int(component_count),
        },
        "checks": checks,
        "artifacts": {
            "reference": "workspace/source_character/varsity_bob/user_front_hair_full_blue_reference_v6.png",
            "mapped_cyan": "outputs/generated/varsity_bob/front_hair_full_blue_reference_mapped_v1.png",
            "analysis_skeleton_not_rendered": "outputs/generated/varsity_bob/front_hair_full_blue_skeleton_v1.png",
            "source_ink_trace": "outputs/generated/varsity_bob/front_hair_full_blue_source_ink_trace_v1.png",
            "active_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v13_source_ink_minus_brow_alpha.png",
            "active_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v13_source_ink_minus_brow_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_full_blue_source_ink_review_v2.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (MAPPED_CYAN, CYAN_SKELETON, SOURCE_TRACE, ACTIVE_ALPHA, ACTIVE_OVERLAY, REVIEW, REPORT):
        print(path)
    if not all(checks.values()):
        raise SystemExit("full-blue source-ink promotion failed")


if __name__ == "__main__":
    main()
