"""Map the user's filled front-hair interior seed into source coordinates."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_inside_seed_v2.png"
MASK_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_mapped_mask_v2.png"
OVERLAY_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_mapped_overlay_v2.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_mapped_review_v2.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_inside_seed_mapping_report_v2.json"
CROP = (270, 70, 535, 315)


def red_mask(image: np.ndarray) -> np.ndarray:
    blue, green, red = cv2.split(image)
    return (
        (red.astype(np.int16) - np.maximum(blue, green).astype(np.int16) > 80)
        & (red > 160)
    ).astype(np.uint8) * 255


def estimate_affine(reference: np.ndarray, source: np.ndarray, annotation: np.ndarray) -> tuple[np.ndarray, dict]:
    ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
    src_gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    ref_gray[annotation > 0] = 255
    sift = cv2.SIFT_create(nfeatures=5000)
    ref_keypoints, ref_descriptors = sift.detectAndCompute(ref_gray, 255 - annotation)
    src_keypoints, src_descriptors = sift.detectAndCompute(src_gray, None)
    matches = cv2.BFMatcher().knnMatch(ref_descriptors, src_descriptors, k=2)
    good = [first for first, second in matches if first.distance < 0.72 * second.distance]
    ref_points = np.float32([ref_keypoints[match.queryIdx].pt for match in good])
    src_points = np.float32([src_keypoints[match.trainIdx].pt for match in good])
    affine, inliers = cv2.estimateAffinePartial2D(
        ref_points,
        src_points,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.0,
        maxIters=10000,
        confidence=0.999,
    )
    if affine is None or inliers is None:
        raise RuntimeError("failed to register the filled front-hair seed to the source")
    predicted = cv2.transform(ref_points[None], affine)[0]
    errors = np.linalg.norm(predicted - src_points, axis=1)[inliers.ravel() > 0]
    metrics = {
        "sift_matches": len(good),
        "ransac_inliers": int(inliers.sum()),
        "median_reprojection_error_px": round(float(np.median(errors)), 4),
        "p95_reprojection_error_px": round(float(np.percentile(errors, 95)), 4),
        "max_inlier_error_px": round(float(np.max(errors)), 4),
    }
    return affine.astype(np.float32), metrics


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    reference = cv2.imread(str(REFERENCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    if reference is None:
        raise FileNotFoundError(REFERENCE)
    annotation = red_mask(reference)
    affine, fit = estimate_affine(reference, source, annotation)
    mapped = cv2.warpAffine(annotation, affine, (source.shape[1], source.shape[0]), flags=cv2.INTER_NEAREST)
    cv2.imwrite(str(MASK_OUTPUT), mapped)

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[:, :, :3] = (32, 40, 255)
    overlay[:, :, 3] = np.where(mapped > 0, 155, 0).astype(np.uint8)
    cv2.imwrite(str(OVERLAY_OUTPUT), overlay)

    colour = np.full_like(source, (32, 40, 255))
    alpha = (mapped[..., None].astype(np.float32) / 255.0) * 0.58
    composed = np.round(source * (1.0 - alpha) + colour * alpha).astype(np.uint8)
    x0, y0, x1, y1 = CROP
    crop = cv2.resize(composed[y0:y1, x0:x1], None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
    header = np.full((40, crop.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "USER FILLED FRONT-HAIR INTERIOR SEED MAPPED TO SOURCE", (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([header, crop]))

    ys, xs = np.where(mapped > 0)
    report = {
        "version": "varsity_bob_front_hair_inside_seed_mapping_v2",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "reference": "workspace/source_character/varsity_bob/user_front_hair_inside_seed_v2.png",
        "mapped_mask": "outputs/generated/varsity_bob/front_hair_inside_seed_mapped_mask_v2.png",
        "mapped_overlay": "outputs/generated/varsity_bob/front_hair_inside_seed_mapped_overlay_v2.png",
        "mapped_review": "outputs/generated/varsity_bob/front_hair_inside_seed_mapped_review_v2.png",
        "reference_to_source_affine": affine.tolist(),
        "affine_fit": fit,
        "reference_red_pixel_count": int(np.count_nonzero(annotation)),
        "mapped_red_pixel_count": int(np.count_nonzero(mapped)),
        "mapped_bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "classification": "user_filled_interior_seed_not_final_boundary",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(MASK_OUTPUT)
    print(OVERLAY_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
