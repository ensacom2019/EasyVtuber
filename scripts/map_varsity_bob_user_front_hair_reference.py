"""Map the user's coarse front-hair annotation into source coordinates."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_reference_v1.png"
OVERLAY_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_user_boundary_overlay_v1.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_user_boundary_mapped_review_v1.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_user_boundary_report_v1.json"
CROP = (250, 25, 585, 350)
AFFINE = np.array(
    [[1.34446792, 0.000786584, 254.412387], [-0.000786584, 1.34446792, 27.443404]],
    dtype=np.float32,
)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    reference = cv2.imread(str(REFERENCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    if reference is None:
        raise FileNotFoundError(REFERENCE)

    blue, green, red = cv2.split(reference)
    red_mask = ((red.astype(np.int16) - np.maximum(blue, green).astype(np.int16) > 65) & (red > 120)).astype(np.uint8) * 255
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(red_mask, connectivity=8)
    kept = np.zeros_like(red_mask)
    components = []
    for label in range(1, count):
        centroid_x, centroid_y = centroids[label]
        is_source_mouth_false_positive = 115 <= centroid_x <= 150 and centroid_y >= 175
        if is_source_mouth_false_positive:
            continue
        kept[labels == label] = 255
        ys, xs = np.where(labels == label)
        transformed = cv2.transform(np.column_stack([xs, ys]).astype(np.float32)[None], AFFINE)[0]
        components.append(
            {
                "reference_component": label,
                "area": int(stats[label, cv2.CC_STAT_AREA]),
                "source_bbox": [
                    round(float(transformed[:, 0].min()), 3),
                    round(float(transformed[:, 1].min()), 3),
                    round(float(transformed[:, 0].max()), 3),
                    round(float(transformed[:, 1].max()), 3),
                ],
            }
        )

    mapped = cv2.warpAffine(kept, AFFINE, (source.shape[1], source.shape[0]), flags=cv2.INTER_NEAREST)
    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[:, :, :3] = (32, 40, 255)
    overlay[:, :, 3] = np.round(mapped.astype(np.float32) * 0.9).astype(np.uint8)
    cv2.imwrite(str(OVERLAY_OUTPUT), overlay)

    colour = np.zeros_like(source)
    colour[:] = (32, 40, 255)
    mix = (mapped[..., None].astype(np.float32) / 255.0) * 0.9
    review = (source * (1.0 - mix) + colour * mix).astype(np.uint8)
    x0, y0, x1, y1 = CROP
    crop = cv2.resize(review[y0:y1, x0:x1], None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
    header = np.full((34, crop.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "USER FRONT-HAIR BOUNDARY MAPPED TO SOURCE - MOUTH FALSE POSITIVE REMOVED", (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([header, crop]))

    report = {
        "version": "varsity_bob_user_front_hair_reference_v1_source_mapped",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "reference": "workspace/source_character/varsity_bob/user_front_hair_reference_v1.png",
        "overlay": "outputs/generated/varsity_bob/front_hair_user_boundary_overlay_v1.png",
        "review": "outputs/generated/varsity_bob/front_hair_user_boundary_mapped_review_v1.png",
        "reference_to_source_affine": AFFINE.tolist(),
        "affine_fit": {"sift_matches": 97, "ransac_inliers": 86, "median_reprojection_error_px": 0.393, "max_inlier_error_px": 1.987},
        "ownership_regions": ["main_fringe", "viewer_left_temple_lock", "viewer_right_ear_front_lock"],
        "kept_components": components,
        "discarded_false_positive": "source mouth colour component",
        "classification": "user_coarse_boundary_pending_source_ink_refinement",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(OVERLAY_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
