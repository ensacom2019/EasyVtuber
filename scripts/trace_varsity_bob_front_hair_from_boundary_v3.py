"""Map the user's coarse front-hair boundary and trace a connected source outline."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt, median_filter
from scipy.interpolate import UnivariateSpline
from skimage.morphology import skeletonize


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_boundary_reference_v3.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
MAPPED_MASK_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_mapped_mask.png"
MAPPED_REVIEW_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_mapped_review.png"
EDGE_MASK_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_source_edge_mask.png"
SMOOTH_ALPHA_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_smooth_alpha.png"
DETAIL_MASK_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_detail_edge_mask.png"
HAIR_SKIN_EDGE_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_hair_skin_edge_mask.png"
OVERLAY_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_source_edge_overlay.png"
REVIEW_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_source_edge_review.png"
REPORT_OUTPUT = OUTPUT_DIR / "front_hair_boundary_v3_source_edge_report.json"
CROP = (270, 70, 535, 315)
SNAP_RADIUS_PX = 5.5
MIN_COMPONENT_PX = 12
MIN_TERMINAL_BRANCH_PX = 18
MAX_MARKER_LOOP_AREA_PX = 200
PATH_SIMPLIFY_EPSILON_PX = 1.35
SUPERSAMPLE = 4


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
        raise RuntimeError("failed to register the front-hair boundary to the source")
    predicted = cv2.transform(ref_points[None], affine)[0]
    errors = np.linalg.norm(predicted - src_points, axis=1)[inliers.ravel() > 0]
    return affine.astype(np.float32), {
        "sift_matches": len(good),
        "ransac_inliers": int(inliers.sum()),
        "median_reprojection_error_px": round(float(np.median(errors)), 4),
        "p95_reprojection_error_px": round(float(np.percentile(errors, 95)), 4),
        "max_inlier_error_px": round(float(np.max(errors)), 4),
    }


def neighbours(point: tuple[int, int], pixels: set[tuple[int, int]]) -> list[tuple[int, int]]:
    y, x = point
    return [
        (yy, xx)
        for yy in range(y - 1, y + 2)
        for xx in range(x - 1, x + 2)
        if (yy, xx) != point and (yy, xx) in pixels
    ]


def prune_short_terminal_branches(mask: np.ndarray, minimum_length: int) -> np.ndarray:
    """Remove short dangling strokes while preserving cycles and long hair tips."""
    pixels = set(map(tuple, np.argwhere(mask > 0)))
    changed = True
    while changed:
        changed = False
        endpoints = [point for point in pixels if len(neighbours(point, pixels)) == 1]
        removals: set[tuple[int, int]] = set()
        for endpoint in endpoints:
            chain = [endpoint]
            previous = None
            current = endpoint
            while len(chain) <= minimum_length:
                next_points = [point for point in neighbours(current, pixels) if point != previous]
                if len(next_points) != 1:
                    break
                previous, current = current, next_points[0]
                chain.append(current)
            degree = len(neighbours(current, pixels))
            if len(chain) <= minimum_length and degree >= 3:
                removals.update(chain[:-1])
        if removals:
            pixels.difference_update(removals)
            changed = True
    cleaned = np.zeros_like(mask)
    if pixels:
        yy, xx = zip(*pixels)
        cleaned[np.array(yy), np.array(xx)] = 255
    return cleaned


def remove_short_components(mask: np.ndarray, minimum_pixels: int) -> tuple[np.ndarray, list[int]]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    sizes: list[int] = []
    for label in range(1, count):
        area = int(stats[label, cv2.CC_STAT_AREA])
        if area >= minimum_pixels:
            cleaned[labels == label] = 255
            sizes.append(area)
    return cleaned, sorted(sizes, reverse=True)


def keep_left_flyaway_components(mask: np.ndarray) -> tuple[np.ndarray, list[int]]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    sizes: list[int] = []
    for label in range(1, count):
        x, y, width, height, area = map(int, stats[label])
        keep = area >= 40 or (y >= 245 and area >= 20)
        if keep:
            cleaned[labels == label] = 255
            sizes.append(area)
    return cleaned, sorted(sizes, reverse=True)


def keep_forehead_skin_gap_components(mask: np.ndarray) -> tuple[np.ndarray, list[int]]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    sizes: list[int] = []
    for label in range(1, count):
        _, y, _, _, area = map(int, stats[label])
        if y < 190 and area >= 20:
            cleaned[labels == label] = 255
            sizes.append(area)
    return cleaned, sorted(sizes, reverse=True)


def keep_component_nearest_point(mask: np.ndarray, point: tuple[int, int]) -> tuple[np.ndarray, int, float]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count <= 1:
        raise RuntimeError("no outline component remains after face-feature exclusion")
    target_x, target_y = point
    ys, xs = np.where(mask > 0)
    distances = np.hypot(xs.astype(np.float32) - target_x, ys.astype(np.float32) - target_y)
    nearest_index = int(np.argmin(distances))
    selected_label = int(labels[ys[nearest_index], xs[nearest_index]])
    selected = np.where(labels == selected_label, 255, 0).astype(np.uint8)
    return selected, int(stats[selected_label, cv2.CC_STAT_AREA]), float(distances[nearest_index])


def fill_small_marker_loops(mask: np.ndarray, maximum_area: float) -> np.ndarray:
    """Remove tiny closed marker loops without discarding the long side boundaries."""
    cleaned = mask.copy()
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if hierarchy is None:
        return cleaned
    for contour, node in zip(contours, hierarchy[0]):
        if node[3] >= 0 and cv2.contourArea(contour) <= maximum_area:
            cv2.drawContours(cleaned, [contour], -1, 255, cv2.FILLED)
    return cleaned


def largest_enclosed_contour(mask: np.ndarray) -> np.ndarray:
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if not contours or hierarchy is None:
        raise RuntimeError("no enclosed contour found in the mapped user boundary")
    enclosed = [contour for contour, node in zip(contours, hierarchy[0]) if node[3] >= 0]
    if not enclosed:
        raise RuntimeError("the mapped user boundary has no enclosed main-fringe outline")
    contour = max(enclosed, key=cv2.contourArea)
    simplified = cv2.approxPolyDP(contour, 0.65, closed=True)
    result = np.zeros_like(mask)
    cv2.drawContours(result, [simplified], -1, 255, 1, cv2.LINE_8)
    return result


def snap_connected_skeleton(skeleton: np.ndarray, candidate_edges: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Snap guide pixels to source edges, then reconnect adjacent guide samples."""
    distances, nearest = distance_transform_edt(candidate_edges == 0, return_indices=True)
    guide_points = np.argwhere(skeleton > 0)
    snapped: dict[tuple[int, int], tuple[int, int]] = {}
    snapped_count = 0
    fallback_count = 0
    for y, x in guide_points:
        key = (int(y), int(x))
        if distances[y, x] <= SNAP_RADIUS_PX:
            snapped[key] = (int(nearest[0, y, x]), int(nearest[1, y, x]))
            snapped_count += 1
        else:
            snapped[key] = key
            fallback_count += 1

    traced = np.zeros_like(skeleton)
    guide_set = set(snapped)
    for point, target in snapped.items():
        ty, tx = target
        traced[ty, tx] = 255
        y, x = point
        for adjacent in ((y + 1, x), (y, x + 1), (y + 1, x + 1), (y + 1, x - 1)):
            if adjacent not in guide_set:
                continue
            ay, ax = snapped[adjacent]
            cv2.line(traced, (tx, ty), (ax, ay), 255, 1, cv2.LINE_8)
    traced = np.where(skeletonize(traced > 0), 255, 0).astype(np.uint8)
    return traced, snapped_count, fallback_count


def snap_ordered_contour(
    guide: np.ndarray,
    general_edges: np.ndarray,
    hair_skin_edges: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, dict]:
    contours, _ = cv2.findContours(guide, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise RuntimeError("no ordered main-fringe contour found")
    contour = max(contours, key=lambda item: cv2.arcLength(item, True))
    ordered = contour[:, 0, :].astype(np.int32)
    general_distance, general_nearest = distance_transform_edt(general_edges == 0, return_indices=True)
    skin_distance, skin_nearest = distance_transform_edt(hair_skin_edges == 0, return_indices=True)
    snapped: list[tuple[int, int]] = []
    general_count = 0
    hair_skin_count = 0
    fallback_count = 0
    previous_guide: tuple[int, int] | None = None
    previous_snapped: tuple[int, int] | None = None
    for x, y in ordered:
        use_skin = y >= 145
        distances = skin_distance if use_skin else general_distance
        nearest = skin_nearest if use_skin else general_nearest
        radius = 3.0 if use_skin else SNAP_RADIUS_PX
        candidate = (int(nearest[1, y, x]), int(nearest[0, y, x]))
        continuous = True
        if previous_guide is not None and previous_snapped is not None:
            predicted = (
                previous_snapped[0] + int(x) - previous_guide[0],
                previous_snapped[1] + int(y) - previous_guide[1],
            )
            continuous = float(np.hypot(candidate[0] - predicted[0], candidate[1] - predicted[1])) <= 2.5
        if distances[y, x] <= radius and continuous:
            snapped.append(candidate)
            if use_skin:
                hair_skin_count += 1
            else:
                general_count += 1
        else:
            snapped.append((int(x), int(y)))
            fallback_count += 1
        previous_guide = (int(x), int(y))
        previous_snapped = snapped[-1]
    points = np.asarray(snapped, dtype=np.int32)
    traced = np.zeros_like(guide)
    cv2.polylines(traced, [points.reshape(-1, 1, 2)], True, 255, 1, cv2.LINE_8)
    traced = np.where(skeletonize(traced > 0), 255, 0).astype(np.uint8)
    return traced, points, {
        "ordered_point_count": len(points),
        "general_edge_snap_count": general_count,
        "hair_skin_edge_snap_count": hair_skin_count,
        "guide_fallback_count": fallback_count,
        "hair_skin_snap_radius_px": 3.0,
        "maximum_step_prediction_error_px": 2.5,
    }


def build_envelope_contour(
    guide: np.ndarray,
    general_edges: np.ndarray,
    hair_skin_edges: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, dict]:
    guide_ys, guide_xs = np.where(guide > 0)
    x_min, x_max = int(guide_xs.min()), int(guide_xs.max())
    general_distance, general_nearest = distance_transform_edt(general_edges == 0, return_indices=True)
    skin_distance, skin_nearest = distance_transform_edt(hair_skin_edges == 0, return_indices=True)
    xs: list[int] = []
    top_values: list[float] = []
    bottom_values: list[float] = []
    top_snap_count = 0
    bottom_snap_count = 0
    for x in range(x_min, x_max + 1):
        column = np.flatnonzero(guide[:, x] > 0)
        if column.size == 0:
            continue
        top_y = int(column.min())
        bottom_y = int(column.max())
        if general_distance[top_y, x] <= SNAP_RADIUS_PX:
            top_candidate_x = int(general_nearest[1, top_y, x])
            top_candidate_y = int(general_nearest[0, top_y, x])
            if abs(top_candidate_x - x) <= 3:
                top_y = top_candidate_y
                top_snap_count += 1
        skin_rows = np.flatnonzero(hair_skin_edges[:, x] > 0)
        if skin_rows.size:
            bottom_y = int(skin_rows[0])
            bottom_snap_count += 1
        xs.append(x)
        top_values.append(float(top_y))
        bottom_values.append(float(bottom_y))

    x_array = np.asarray(xs, dtype=np.float64)
    top_array = median_filter(np.asarray(top_values, dtype=np.float64), size=5, mode="nearest")
    bottom_array = median_filter(np.asarray(bottom_values, dtype=np.float64), size=3, mode="nearest")
    top_spline = UnivariateSpline(x_array, top_array, k=3, s=len(x_array) * 0.55)
    top_array = top_spline(x_array)
    top_points = np.round(np.column_stack((x_array, top_array))).astype(np.int32)
    bottom_points = np.round(np.column_stack((x_array[::-1], bottom_array[::-1]))).astype(np.int32)
    points = np.vstack((top_points, bottom_points))
    traced = np.zeros_like(guide)
    cv2.polylines(traced, [points.reshape(-1, 1, 2)], True, 255, 1, cv2.LINE_8)
    traced = np.where(skeletonize(traced > 0), 255, 0).astype(np.uint8)
    return traced, points, {
        "x_range": [x_min, x_max],
        "envelope_column_count": len(xs),
        "top_general_edge_snap_count": top_snap_count,
        "bottom_hair_skin_edge_snap_count": bottom_snap_count,
        "top_smoothing": "median5_then_cubic_spline",
        "bottom_smoothing": "median3_preserving_bang_corners",
    }


def render_ordered_contour(points: np.ndarray, shape: tuple[int, int]) -> tuple[np.ndarray, dict]:
    height, width = shape
    simplified = cv2.approxPolyDP(points.astype(np.float32).reshape(-1, 1, 2), PATH_SIMPLIFY_EPSILON_PX, closed=True)
    canvas = np.zeros((height * SUPERSAMPLE, width * SUPERSAMPLE), dtype=np.uint8)
    high_res = np.round(simplified * SUPERSAMPLE).astype(np.int32)
    cv2.polylines(canvas, [high_res], True, 255, SUPERSAMPLE, cv2.LINE_AA)
    alpha = cv2.resize(canvas, (width, height), interpolation=cv2.INTER_AREA)
    alpha[alpha < 8] = 0
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    component_count = cv2.connectedComponents(np.where(alpha >= 8, 255, 0).astype(np.uint8), connectivity=8)[0] - 1
    return alpha, {
        "path_count": 1,
        "ordered_point_count": len(points),
        "simplified_path_point_count": len(simplified),
        "simplify_epsilon_px": PATH_SIMPLIFY_EPSILON_PX,
        "supersample": SUPERSAMPLE,
        "final_render_component_count": int(component_count),
    }


def graph_neighbours(point: tuple[int, int], pixels: set[tuple[int, int]]) -> list[tuple[int, int]]:
    """Use diagonal links only when no orthogonal link already spans that corner."""
    y, x = point
    result: list[tuple[int, int]] = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            adjacent = (y + dy, x + dx)
            if adjacent not in pixels:
                continue
            if abs(dx) == 1 and abs(dy) == 1 and ((y, x + dx) in pixels or (y + dy, x) in pixels):
                continue
            result.append(adjacent)
    return result


def extract_graph_paths(mask: np.ndarray) -> list[tuple[list[tuple[int, int]], bool]]:
    pixels = set(map(tuple, np.argwhere(mask > 0)))
    adjacency = {point: graph_neighbours(point, pixels) for point in pixels}
    visited: set[frozenset[tuple[int, int]]] = set()
    paths: list[tuple[list[tuple[int, int]], bool]] = []

    def walk(start: tuple[int, int], first: tuple[int, int]) -> tuple[list[tuple[int, int]], bool]:
        path = [start, first]
        previous, current = start, first
        visited.add(frozenset((start, first)))
        while len(adjacency[current]) == 2:
            candidates = [point for point in adjacency[current] if point != previous]
            if not candidates:
                break
            following = candidates[0]
            edge = frozenset((current, following))
            if edge in visited:
                return path, following == start
            visited.add(edge)
            path.append(following)
            previous, current = current, following
        return path, current == start

    key_points = [point for point, adjacent in adjacency.items() if len(adjacent) != 2]
    for start in key_points:
        for adjacent in adjacency[start]:
            edge = frozenset((start, adjacent))
            if edge not in visited:
                paths.append(walk(start, adjacent))

    for start, adjacent_points in adjacency.items():
        for adjacent in adjacent_points:
            edge = frozenset((start, adjacent))
            if edge not in visited:
                paths.append(walk(start, adjacent))
    return paths


def render_smooth_paths(mask: np.ndarray, detail_mask: np.ndarray | None = None) -> tuple[np.ndarray, dict]:
    height, width = mask.shape
    working = mask.copy()
    cap_x: list[int] = []
    cap_y: list[int] = []
    for x in range(350, min(521, width)):
        candidates = np.flatnonzero(working[80:min(191, height), x] > 0)
        if candidates.size:
            cap_x.append(x)
            cap_y.append(int(candidates.min() + 80))
    cap_points_high_res: np.ndarray | None = None
    if len(cap_x) >= 20:
        cap_source = np.array(list(zip(cap_x, cap_y)), dtype=np.int32)
        cap_removal = np.zeros_like(working)
        cv2.polylines(cap_removal, [cap_source.reshape(-1, 1, 2)], False, 255, 5, cv2.LINE_8)
        working[cap_removal > 0] = 0
        spline = UnivariateSpline(np.asarray(cap_x, dtype=np.float64), np.asarray(cap_y, dtype=np.float64), k=3, s=len(cap_x) * 0.55)
        smooth_x = np.arange(cap_x[0], cap_x[-1] + 0.25, 0.25)
        smooth_y = spline(smooth_x)
        cap_points_high_res = np.round(np.column_stack((smooth_x, smooth_y)) * SUPERSAMPLE).astype(np.int32).reshape(-1, 1, 2)

    if detail_mask is not None:
        working[175:295, 310:385] = 0
        working[detail_mask > 0] = 255

    paths = extract_graph_paths(working)
    canvas = np.zeros((height * SUPERSAMPLE, width * SUPERSAMPLE), dtype=np.uint8)
    original_points = 0
    simplified_points = 0
    rendered_paths = 0
    for path, closed in paths:
        if len(path) < 2:
            continue
        points = np.array([(x, y) for y, x in path], dtype=np.float32).reshape(-1, 1, 2)
        simplified = cv2.approxPolyDP(points, PATH_SIMPLIFY_EPSILON_PX, closed=closed)
        if len(simplified) < 2:
            continue
        high_res = np.round(simplified * SUPERSAMPLE).astype(np.int32)
        cv2.polylines(canvas, [high_res], closed, 255, SUPERSAMPLE, cv2.LINE_AA)
        original_points += len(points)
        simplified_points += len(simplified)
        rendered_paths += 1
    if cap_points_high_res is not None:
        cv2.polylines(canvas, [cap_points_high_res], False, 255, SUPERSAMPLE, cv2.LINE_AA)
    alpha = cv2.resize(canvas, (width, height), interpolation=cv2.INTER_AREA)
    alpha[alpha < 8] = 0
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    support = np.where(alpha >= 8, 255, 0).astype(np.uint8)
    support_count, support_labels, support_stats, _ = cv2.connectedComponentsWithStats(support, connectivity=8)
    support_ys, support_xs = np.where(support > 0)
    if support_count <= 1 or support_ys.size == 0:
        raise RuntimeError("smooth outline has no rendered support")
    root_distances = np.hypot(support_xs.astype(np.float32) - 441, support_ys.astype(np.float32) - 94)
    root_index = int(np.argmin(root_distances))
    root_label = int(support_labels[support_ys[root_index], support_xs[root_index]])
    alpha[support_labels != root_label] = 0
    final_support_count = cv2.connectedComponents(np.where(alpha >= 8, 255, 0).astype(np.uint8), connectivity=8)[0] - 1
    return alpha, {
        "path_count": rendered_paths,
        "original_path_point_count": original_points,
        "simplified_path_point_count": simplified_points,
        "simplify_epsilon_px": PATH_SIMPLIFY_EPSILON_PX,
        "supersample": SUPERSAMPLE,
        "cap_curve": "single cubic smoothing spline with fixed sampled endpoints" if cap_points_high_res is not None else "not detected",
        "render_connectivity_close_kernel_px": 3,
        "discarded_render_components": max(0, support_count - 2),
        "final_render_component_count": int(final_support_count),
    }


def colour_overlay(source: np.ndarray, alpha_mask: np.ndarray, colour: tuple[int, int, int]) -> np.ndarray:
    colour_image = np.full_like(source, colour)
    alpha = alpha_mask[..., None].astype(np.float32) / 255.0
    return np.round(source * (1.0 - alpha) + colour_image * alpha).astype(np.uint8)


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
    header = np.full((40, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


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
    mapped = cv2.morphologyEx(mapped, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    guide = largest_enclosed_contour(mapped)
    guide, guide_components = remove_short_components(guide, MIN_COMPONENT_PX)
    cv2.imwrite(str(MAPPED_MASK_OUTPUT), mapped)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    canny = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 28, 82, L2gradient=True)
    local_dark_fraction = cv2.boxFilter((gray <= 115).astype(np.float32), cv2.CV_32F, (7, 7), normalize=True)
    candidate_edges = canny.copy()
    candidate_edges[local_dark_fraction < 0.24] = 0
    search_band = cv2.dilate(guide, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    candidate_edges = cv2.bitwise_and(candidate_edges, search_band)

    blue, green, red = cv2.split(source)
    skin = ((gray >= 140) & (red.astype(np.int16) - blue.astype(np.int16) >= 20) & (red.astype(np.int16) - green.astype(np.int16) >= 10)).astype(np.float32)
    skin_binary = np.where(skin > 0, 255, 0).astype(np.uint8)
    skin_binary = cv2.morphologyEx(skin_binary, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    hair_skin_edges = np.zeros_like(canny)
    for x in range(skin_binary.shape[1]):
        skin_rows = np.flatnonzero(skin_binary[135:226, x] > 0)
        if skin_rows.size:
            boundary_y = max(0, int(skin_rows.min()) + 135 - 1)
            hair_skin_edges[boundary_y, x] = 255
    lower_guide_band = cv2.dilate(guide, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    hair_skin_edges = cv2.bitwise_and(hair_skin_edges, lower_guide_band)
    cv2.imwrite(str(HAIR_SKIN_EDGE_OUTPUT), hair_skin_edges)

    detail_band = cv2.dilate(mapped, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    raw_detail = cv2.bitwise_and(canny, detail_band)
    head_dark = np.where(gray <= 150, 255, 0).astype(np.uint8)
    head_dark = cv2.morphologyEx(head_dark, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    component_count, component_labels, _, _ = cv2.connectedComponentsWithStats(head_dark, connectivity=8)
    crown_label = int(component_labels[100, 430])
    if crown_label == 0 or crown_label >= component_count:
        raise RuntimeError("crown seed did not resolve to the connected hair mass")
    hair_mass = np.where(component_labels == crown_label, 255, 0).astype(np.uint8)
    hair_mass_boundary = cv2.morphologyEx(hair_mass, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    hair_mass_boundary = cv2.dilate(hair_mass_boundary, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    detail_mask = np.zeros_like(canny)
    left_roi = np.zeros_like(canny)
    left_roi[175:295, 310:385] = 255
    forehead_roi = np.zeros_like(canny)
    forehead_roi[145:216, 350:495] = 255
    left_edges = cv2.bitwise_and(raw_detail, left_roi)
    left_edges[local_dark_fraction < 0.24] = 0
    left_edges, left_component_sizes = keep_left_flyaway_components(left_edges)
    forehead_edges = cv2.bitwise_and(raw_detail, forehead_roi)
    forehead_edges = cv2.bitwise_and(forehead_edges, hair_mass_boundary)
    forehead_edges, forehead_component_sizes = keep_forehead_skin_gap_components(forehead_edges)
    detail_mask = cv2.bitwise_or(left_edges, forehead_edges)
    detail_mask, detail_component_sizes = remove_short_components(detail_mask, 14)
    cv2.imwrite(str(DETAIL_MASK_OUTPUT), detail_mask)

    traced, ordered_points, snap_metrics = build_envelope_contour(guide, candidate_edges, hair_skin_edges)
    component_sizes = [int(np.count_nonzero(traced))]
    ys_root, xs_root = np.where(traced > 0)
    root_distance = float(np.min(np.hypot(xs_root.astype(np.float32) - 441, ys_root.astype(np.float32) - 94)))
    cv2.imwrite(str(EDGE_MASK_OUTPUT), traced)
    smooth_alpha, path_metrics = render_ordered_contour(ordered_points, traced.shape)
    cv2.imwrite(str(SMOOTH_ALPHA_OUTPUT), smooth_alpha)

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[:, :, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.round(smooth_alpha.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(OVERLAY_OUTPUT), overlay)

    x0, y0, x1, y1 = CROP
    source_crop = source[y0:y1, x0:x1]
    mapped_crop = mapped[y0:y1, x0:x1]
    traced_crop = smooth_alpha[y0:y1, x0:x1]
    mapped_panel = source_crop.copy()
    red = np.full_like(source_crop, (32, 40, 255))
    alpha = (mapped_crop[..., None].astype(np.float32) / 255.0) * 0.58
    mapped_panel = np.round(mapped_panel * (1.0 - alpha) + red * alpha).astype(np.uint8)
    edge_panel = colour_overlay(source_crop, traced_crop, (235, 190, 76))
    left = labelled_panel(mapped_panel, "USER BOUNDARY MAPPED TO SOURCE")
    right = labelled_panel(edge_panel, "CONNECTED SOURCE-SNAPPED OUTLINE")
    separator = np.full((left.shape[0], 8, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(MAPPED_REVIEW_OUTPUT), left)
    cv2.imwrite(str(REVIEW_OUTPUT), np.hstack([left, separator, right]))

    ys, xs = np.where(mapped > 0)
    report = {
        "version": "varsity_bob_front_hair_boundary_v3_connected_source_outline",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "reference": "workspace/source_character/varsity_bob/user_front_hair_boundary_reference_v3.png",
        "mapped_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_mapped_mask.png",
        "mapped_review": "outputs/generated/varsity_bob/front_hair_boundary_v3_mapped_review.png",
        "edge_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_mask.png",
        "smooth_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v3_smooth_alpha.png",
        "detail_edge_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_detail_edge_mask.png",
        "hair_skin_edge_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_hair_skin_edge_mask.png",
        "overlay": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_overlay.png",
        "review": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png",
        "reference_to_source_affine": affine.tolist(),
        "affine_fit": fit,
        "mapped_bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "guide_component_sizes_px": guide_components,
        "snap_radius_px": SNAP_RADIUS_PX,
        "guide_extraction": "largest enclosed main-fringe contour rooted at the reviewed parting; independent marker branches excluded",
        "maximum_marker_loop_area_px": MAX_MARKER_LOOP_AREA_PX,
        "minimum_terminal_branch_px": MIN_TERMINAL_BRANCH_PX,
        "minimum_component_px": MIN_COMPONENT_PX,
        "ordered_snapping": snap_metrics,
        "kept_component_count": len(component_sizes),
        "kept_outline_pixel_count": int(np.count_nonzero(traced)),
        "largest_components_px": component_sizes[:20],
        "path_rendering": path_metrics,
        "detail_edge_component_count": len(detail_component_sizes),
        "detail_edge_component_sizes_px": detail_component_sizes,
        "left_flyaway_component_sizes_px": left_component_sizes,
        "forehead_hair_skin_component_sizes_px": forehead_component_sizes,
        "detail_candidates_rendered": False,
        "active_root": [441, 94],
        "active_root_distance_px": round(root_distance, 3),
        "face_feature_exclusion": "brows and eyes remain outside the selected enclosed main-fringe contour",
        "classification": "parting_connected_smooth_outline_only_independent_edges_and_face_features_not_rendered",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (MAPPED_MASK_OUTPUT, MAPPED_REVIEW_OUTPUT, EDGE_MASK_OUTPUT, DETAIL_MASK_OUTPUT, HAIR_SKIN_EDGE_OUTPUT, SMOOTH_ALPHA_OUTPUT, OVERLAY_OUTPUT, REVIEW_OUTPUT, REPORT_OUTPUT):
        print(path)


if __name__ == "__main__":
    main()
