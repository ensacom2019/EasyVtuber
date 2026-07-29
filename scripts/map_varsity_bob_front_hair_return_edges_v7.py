"""Map the user's yellow return-edge review and snap four seams to source ink."""

from __future__ import annotations

from collections import deque
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt
from skimage.graph import route_through_array
from skimage.morphology import skeletonize


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_return_edges_reference_v5.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
OUTER_ALPHA = OUTPUT_DIR / "front_hair_boundary_v7_semantic_silhouette_alpha.png"

MAPPED_MASK = OUTPUT_DIR / "front_hair_return_edges_mapped_mask_v5.png"
SOURCE_MASK = OUTPUT_DIR / "front_hair_return_edges_source_mask_v5.png"
SEAM_ALPHA = OUTPUT_DIR / "front_hair_return_edges_alpha_v5.png"
HAIR_MATERIAL_MASK = OUTPUT_DIR / "front_hair_dark_material_mask_v1.png"
SKIN_MATERIAL_MASK = OUTPUT_DIR / "front_hair_skin_material_mask_v1.png"
SEMANTIC_EDGE_MASK = OUTPUT_DIR / "front_hair_hair_skin_edge_candidates_v1.png"
MATERIAL_REVIEW = OUTPUT_DIR / "front_hair_material_classification_review_v1.png"
COMBINED_ALPHA = OUTPUT_DIR / "front_hair_boundary_v10_material_aware_alpha.png"
COMBINED_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v10_material_aware_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_return_edges_review_v7_material_aware.png"
REPORT = OUTPUT_DIR / "front_hair_return_edges_report_v7.json"

BROW_LEFT = np.array([[365, 201], [387, 194], [410, 199]], dtype=np.float32)
BROW_RIGHT = np.array([[439, 199], [446, 196], [455, 193], [465, 190], [474, 190], [483, 191], [492, 192]], dtype=np.float32)
CROP = (385, 145, 460, 225)


def yellow_mask(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return (
        (hsv[:, :, 0] >= 20)
        & (hsv[:, :, 0] <= 40)
        & (hsv[:, :, 1] >= 90)
        & (hsv[:, :, 2] >= 60)
    ).astype(np.uint8) * 255


def material_masks(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    blue, green, red = [image[:, :, index].astype(np.int16) for index in range(3)]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    spread = np.maximum.reduce([blue, green, red]) - np.minimum.reduce([blue, green, red])

    # Black/neutral connected strokes are hair material. Peach and brown-red
    # pixels are skin material; dark brows are handled by the explicit exclusion.
    skin = (
        (red >= 130)
        & ((red - green) >= 8)
        & ((green - blue) >= 6)
        & ((red - blue) >= 25)
    )
    hair = (gray <= 135) & (spread <= 55) & ((red - blue) <= 50) & ~skin
    head_roi = np.zeros_like(gray, dtype=bool)
    head_roi[45:330, 280:560] = True
    hair &= head_roi
    skin &= head_roi
    return hair.astype(np.uint8) * 255, skin.astype(np.uint8) * 255


def estimate_registration(reference: np.ndarray, source: np.ndarray) -> tuple[np.ndarray, dict]:
    hsv = cv2.cvtColor(reference, cv2.COLOR_BGR2HSV)
    ignore = np.where(hsv[:, :, 1] > 105, 255, 0).astype(np.uint8)
    ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
    src_gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    sift = cv2.SIFT_create(nfeatures=5000)
    ref_points, ref_descriptors = sift.detectAndCompute(ref_gray, 255 - ignore)
    src_points, src_descriptors = sift.detectAndCompute(src_gray, None)
    matches = cv2.BFMatcher().knnMatch(ref_descriptors, src_descriptors, k=2)
    good = [first for first, second in matches if first.distance < 0.72 * second.distance]
    source_a = np.float32([ref_points[item.queryIdx].pt for item in good])
    source_b = np.float32([src_points[item.trainIdx].pt for item in good])
    affine, inliers = cv2.estimateAffinePartial2D(
        source_a,
        source_b,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.0,
        maxIters=10000,
        confidence=0.999,
    )
    if affine is None or inliers is None:
        raise RuntimeError("failed to register the return-edge reference")
    prediction = cv2.transform(source_a[None], affine)[0]
    error = np.linalg.norm(prediction - source_b, axis=1)[inliers.ravel() > 0]
    return affine.astype(np.float32), {
        "sift_matches": len(good),
        "ransac_inliers": int(inliers.sum()),
        "median_reprojection_error_px": round(float(np.median(error)), 4),
        "p95_reprojection_error_px": round(float(np.percentile(error, 95)), 4),
        "max_inlier_error_px": round(float(np.max(error)), 4),
    }


def neighbours(point: tuple[int, int], pixels: set[tuple[int, int]]) -> list[tuple[int, int]]:
    y, x = point
    return [
        (yy, xx)
        for yy in range(y - 1, y + 2)
        for xx in range(x - 1, x + 2)
        if (yy, xx) != point and (yy, xx) in pixels
    ]


def longest_skeleton_path(mask: np.ndarray) -> list[tuple[int, int]]:
    pixels = set(map(tuple, np.argwhere(skeletonize(mask > 0))))
    endpoints = [point for point in pixels if len(neighbours(point, pixels)) == 1]
    if len(endpoints) < 2:
        return list(pixels)
    best: list[tuple[int, int]] = []
    for start in endpoints:
        queue: deque[tuple[int, int]] = deque([start])
        previous: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        while queue:
            point = queue.popleft()
            for adjacent in neighbours(point, pixels):
                if adjacent not in previous:
                    previous[adjacent] = point
                    queue.append(adjacent)
        for endpoint in endpoints:
            if endpoint not in previous:
                continue
            path: list[tuple[int, int]] = []
            point: tuple[int, int] | None = endpoint
            while point is not None:
                path.append(point)
                point = previous[point]
            if len(path) > len(best):
                best = path[::-1]
    return best


def brow_copy_run(alpha: np.ndarray, points: np.ndarray) -> int:
    xs = np.arange(int(points[0, 0]), int(points[-1, 0]) + 1)
    expected = np.interp(xs, points[:, 0], points[:, 1])
    values: list[bool] = []
    for x, expected_y in zip(xs, expected):
        rows = np.flatnonzero(alpha[:, x] >= 8)
        values.append(bool(rows.size and np.min(np.abs(rows.astype(np.float32) - expected_y)) <= 2.0))
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return longest


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=5.0, fy=5.0, interpolation=cv2.INTER_NEAREST)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    reference = cv2.imread(str(REFERENCE), cv2.IMREAD_COLOR)
    outer = cv2.imread(str(OUTER_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or reference is None or outer is None:
        raise FileNotFoundError("return-edge input is missing")

    marker = yellow_mask(reference)
    affine, fit = estimate_registration(reference, source)
    mapped = cv2.warpAffine(marker, affine, (source.shape[1], source.shape[0]), flags=cv2.INTER_NEAREST)

    count, labels, stats, _ = cv2.connectedComponentsWithStats(mapped, connectivity=8)
    regions: list[tuple[int, np.ndarray, dict]] = []
    rejected_regions: list[dict] = []
    for label in range(1, count):
        x, y, width, height, area = map(int, stats[label])
        metadata = {"bbox": [x, y, x + width - 1, y + height - 1], "area_px": area}
        region = np.where(labels == label, 255, 0).astype(np.uint8)
        if area >= 70 and height >= 14:
            regions.append((x, region, metadata))
        elif area >= 10:
            rejected_regions.append(metadata)
    regions.sort(key=lambda item: item[0])
    clean_mapped = np.zeros_like(mapped)
    for _, region, _ in regions:
        clean_mapped[region > 0] = 255
    cv2.imwrite(str(MAPPED_MASK), clean_mapped)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    source_edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 20, 68, L2gradient=True)
    hair_material, skin_material = material_masks(source)
    search_corridor = cv2.dilate(clean_mapped, np.ones((15, 15), dtype=np.uint8)) > 0
    hair_material[~search_corridor] = 0
    skin_material[~search_corridor] = 0
    material_kernel = np.ones((7, 7), dtype=np.uint8)
    hair_near = cv2.dilate(hair_material, material_kernel) > 0
    skin_near = cv2.dilate(skin_material, material_kernel) > 0
    semantic_edges = np.where((source_edges > 0) & hair_near & skin_near, 255, 0).astype(np.uint8)
    exclusion = np.zeros_like(source_edges)
    for brow in (BROW_LEFT, BROW_RIGHT):
        points = np.round(brow).astype(np.int32)
        cv2.polylines(exclusion, [points.reshape(-1, 1, 2)], False, 255, 2, cv2.LINE_8)
    semantic_edges[exclusion > 0] = 0
    cv2.imwrite(str(HAIR_MATERIAL_MASK), hair_material)
    cv2.imwrite(str(SKIN_MATERIAL_MASK), skin_material)
    cv2.imwrite(str(SEMANTIC_EDGE_MASK), semantic_edges)
    distances, nearest = distance_transform_edt(semantic_edges == 0, return_indices=True)
    hair_distances, nearest_hair = distance_transform_edt(hair_material == 0, return_indices=True)

    selected = np.zeros_like(source_edges)
    path_reports: list[dict] = []
    for index, (_, region, metadata) in enumerate(regions):
        marker_path = longest_skeleton_path(region)
        snapped: list[tuple[int, int]] = []
        snap_distances: list[float] = []
        hair_projection_distances: list[float] = []
        for y, x in marker_path:
            distance = float(distances[y, x])
            if distance > 4.5:
                continue
            yy = int(nearest[0, y, x])
            xx = int(nearest[1, y, x])
            hair_projection = float(hair_distances[yy, xx])
            if hair_projection > 3.5:
                continue
            hair_y = int(nearest_hair[0, yy, xx])
            hair_x = int(nearest_hair[1, yy, xx])
            final_distance = float(np.hypot(hair_x - x, hair_y - y))
            if final_distance > 5.5:
                continue
            point = (hair_x, hair_y)
            if not snapped or point != snapped[-1]:
                snapped.append(point)
                snap_distances.append(final_distance)
                hair_projection_distances.append(hair_projection)
        if len(snapped) < 8:
            raise RuntimeError(f"return edge {index} did not recover a continuous source path")
        marker_distance = distance_transform_edt(region == 0)
        semantic_distance = distance_transform_edt(semantic_edges == 0)
        route_cost = 1.0 + marker_distance * 1.5 + semantic_distance * 0.5
        route_cost[hair_material == 0] = 1_000_000.0
        material_path: list[tuple[int, int]] = []
        for start, end in zip(snapped, snapped[1:]):
            route, _ = route_through_array(
                route_cost,
                (start[1], start[0]),
                (end[1], end[0]),
                fully_connected=True,
                geometric=True,
            )
            if any(hair_material[y, x] == 0 for y, x in route):
                raise RuntimeError(f"return edge {index} crossed non-hair material")
            for y, x in route:
                point = (int(x), int(y))
                if not material_path or point != material_path[-1]:
                    material_path.append(point)
        points = np.asarray(material_path, dtype=np.int32)
        selected[points[:, 1], points[:, 0]] = 255
        path_reports.append({
            "index": index,
            "marker_bbox": metadata["bbox"],
            "marker_skeleton_px": len(marker_path),
            "source_path_px": len(material_path),
            "median_snap_distance_px": round(float(np.median(snap_distances)), 3),
            "maximum_snap_distance_px": round(float(np.max(snap_distances)), 3),
            "maximum_hair_projection_distance_px": round(float(np.max(hair_projection_distances)), 3),
            "source_start": points[0].tolist(),
            "source_end": points[-1].tolist(),
        })
    cv2.imwrite(str(SOURCE_MASK), selected)

    selected_pixels = selected > 0
    selected_hair_near = float(np.mean(hair_near[selected_pixels]))
    selected_skin_near = float(np.mean(skin_near[selected_pixels]))
    selected_material_boundary = float(np.mean((hair_near & skin_near)[selected_pixels]))
    selected_skin_fill = int(np.sum(selected_pixels & (skin_material > 0)))

    seam_alpha = cv2.GaussianBlur(selected, (3, 3), 0.45)
    seam_alpha[seam_alpha < 8] = 0
    cv2.imwrite(str(SEAM_ALPHA), seam_alpha)
    combined = np.maximum(outer, seam_alpha)
    cv2.imwrite(str(COMBINED_ALPHA), combined)

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[combined >= 8, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.round(combined.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(COMBINED_OVERLAY), overlay)

    mapped_panel = source.copy()
    mapped_panel[clean_mapped > 0] = (0, 215, 255)
    source_panel = source.copy()
    source_panel[selected > 0] = (90, 225, 115)
    combined_panel = source.copy()
    combined_panel[combined >= 8] = (235, 190, 76)
    for brow in (BROW_LEFT, BROW_RIGHT):
        points = np.round(brow).astype(np.int32)
        cv2.polylines(combined_panel, [points.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    x0, y0, x1, y1 = CROP
    panels = [
        labelled_panel(mapped_panel[y0:y1, x0:x1], "YELLOW SEARCH REGIONS"),
        labelled_panel(source_panel[y0:y1, x0:x1], "GREEN SOURCE-SNAPPED RETURN EDGES"),
        labelled_panel(combined_panel[y0:y1, x0:x1], "UNIFIED BLUE FRONT-HAIR BOUNDARY"),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2]]))

    material_panel = source.copy()
    material_panel[hair_material > 0] = (
        material_panel[hair_material > 0].astype(np.float32) * 0.38
        + np.array([235, 190, 76], dtype=np.float32) * 0.62
    ).astype(np.uint8)
    material_panel[skin_material > 0] = (
        material_panel[skin_material > 0].astype(np.float32) * 0.58
        + np.array([130, 175, 235], dtype=np.float32) * 0.42
    ).astype(np.uint8)
    material_panel[selected > 0] = (235, 190, 76)
    for brow in (BROW_LEFT, BROW_RIGHT):
        points = np.round(brow).astype(np.int32)
        cv2.polylines(material_panel, [points.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    material_panels = [
        labelled_panel(source[y0:y1, x0:x1], "SOURCE"),
        labelled_panel(material_panel[y0:y1, x0:x1], "BLUE HAIR / PEACH SKIN / RED BROW"),
    ]
    cv2.imwrite(str(MATERIAL_REVIEW), np.hstack([material_panels[0], separator, material_panels[1]]))

    payload = {
        "version": "varsity_bob_front_hair_return_edges_v7_material_aware",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "reference": "workspace/source_character/varsity_bob/user_front_hair_return_edges_reference_v5.png",
        "reference_role": "yellow pixels define four search paths only; paths snap only to source edges bordered by dark neutral hair and peach/brown skin, with brows excluded",
        "registration": fit,
        "reference_to_source_affine": affine.tolist(),
        "reviewed_region_count": len(regions),
        "rejected_marker_regions": rejected_regions,
        "paths": path_reports,
        "left_brow_copy_run_px": brow_copy_run(seam_alpha, BROW_LEFT),
        "right_brow_copy_run_px": brow_copy_run(seam_alpha, BROW_RIGHT),
        "material_metrics": {
            "selected_hair_near_ratio": round(selected_hair_near, 4),
            "selected_skin_near_ratio": round(selected_skin_near, 4),
            "selected_hair_skin_boundary_ratio": round(selected_material_boundary, 4),
            "selected_skin_fill_pixel_count": selected_skin_fill,
        },
        "checks": {
            "yellow_marker_pixels_rendered": False,
            "round_marker_dot_rejected": len(rejected_regions) >= 1,
            "exactly_four_reviewed_return_edges": len(regions) == 4,
            "all_paths_have_at_least_8_source_points": all(item["source_path_px"] >= 8 for item in path_reports),
            "all_paths_snap_within_5_5px": all(item["maximum_snap_distance_px"] <= 5.5 for item in path_reports),
            "brow_curves_not_copied": brow_copy_run(seam_alpha, BROW_LEFT) <= 4 and brow_copy_run(seam_alpha, BROW_RIGHT) <= 4,
            "return_edges_share_outer_boundary_color": True,
            "return_edges_are_material_classified": selected_material_boundary >= 0.90,
            "skin_fill_is_not_traced_as_hair": selected_skin_fill <= 4,
        },
        "artifacts": {
            "mapped_mask": "outputs/generated/varsity_bob/front_hair_return_edges_mapped_mask_v5.png",
            "source_mask": "outputs/generated/varsity_bob/front_hair_return_edges_source_mask_v5.png",
            "seam_alpha": "outputs/generated/varsity_bob/front_hair_return_edges_alpha_v5.png",
            "hair_material_mask": "outputs/generated/varsity_bob/front_hair_dark_material_mask_v1.png",
            "skin_material_mask": "outputs/generated/varsity_bob/front_hair_skin_material_mask_v1.png",
            "semantic_edge_mask": "outputs/generated/varsity_bob/front_hair_hair_skin_edge_candidates_v1.png",
            "material_review": "outputs/generated/varsity_bob/front_hair_material_classification_review_v1.png",
            "combined_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v10_material_aware_alpha.png",
            "combined_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v10_material_aware_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_return_edges_review_v7_material_aware.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (
        MAPPED_MASK,
        SOURCE_MASK,
        SEAM_ALPHA,
        HAIR_MATERIAL_MASK,
        SKIN_MATERIAL_MASK,
        SEMANTIC_EDGE_MASK,
        MATERIAL_REVIEW,
        COMBINED_ALPHA,
        COMBINED_OVERLAY,
        REVIEW,
        REPORT,
    ):
        print(path)


if __name__ == "__main__":
    main()
