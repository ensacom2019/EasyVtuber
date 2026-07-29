"""Trace clean front-hair ownership lines from the source artwork.

The user's red annotation defines semantic ownership only. Rendered geometry is
rebuilt from source ink, hair/skin transitions, and the reviewed parting root.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import cKDTree
from scipy.signal import savgol_filter
from skimage.graph import route_through_array


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v8.json"
TRACE_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_source_ink_trace_v5.json"
OVERLAY_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_source_ink_overlay_v5.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_source_ink_review_v5.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_source_ink_report_v5.json"
CROP = (308, 76, 524, 300)


MAIN_FRINGE_UPPER_LEFT = [
    [441, 94], [432, 91], [423, 90], [414, 90], [405, 93], [396, 97],
    [387, 103], [379, 111], [372, 121], [366, 133], [361, 146],
    [358, 160], [356, 175], [356, 188], [359, 198],
]

MAIN_FRINGE_LEFT_TIP = [
    [359, 198], [354, 204], [348, 210], [340, 215], [332, 219],
    [325, 223], [320, 226], [328, 227], [337, 224], [345, 221],
    [351, 216], [351, 219],
]

MAIN_FRINGE_UPPER_RIGHT = [
    [441, 94], [449, 98], [458, 104], [467, 112], [475, 122],
    [482, 134], [489, 147], [495, 161], [500, 176], [504, 190],
    [506, 201], [503, 210], [494, 208],
]


# These face-framing locks are traced on the source at the visible dark-ink edge.
# They are intentionally separate from the main fringe so each can be rigged or
# masked independently later without changing front-hair ownership.
LEFT_TEMPLE_LOCK = {
    "ear_front_outer_edge": [
        [351, 219], [344, 225], [338, 233], [335, 242], [335, 253],
        [338, 264], [344, 275], [352, 283], [362, 289], [371, 291],
    ],
    "ear_front_inner_edge": [
        [365, 213], [361, 224], [358, 235], [358, 246], [362, 256],
        [368, 264], [375, 272], [381, 280],
    ],
}

RIGHT_EAR_FRONT_LOCK = {
    "outer_edge": [
        [503, 210], [509, 214], [512, 222], [513, 231], [511, 241],
        [508, 250], [503, 258], [497, 264],
    ],
    "inner_edge": [
        [494, 208], [496, 217], [497, 226], [496, 235], [493, 244],
        [490, 252], [488, 261],
    ],
    "side_hair_merge": [497, 264],
}


def as_points(values: list[list[float]]) -> np.ndarray:
    return np.asarray([[round(x), round(y)] for x, y in values], dtype=np.int32)


def draw_paths(canvas: np.ndarray, paths: list[list[list[float]]], colour: tuple[int, int, int, int], width: int = 2) -> None:
    for path in paths:
        cv2.polylines(canvas, [as_points(path)], False, colour, width, cv2.LINE_AA)


def edge_strength(gray: np.ndarray, paths: list[list[list[float]]]) -> dict[str, float]:
    dx = cv2.Scharr(gray, cv2.CV_32F, 1, 0)
    dy = cv2.Scharr(gray, cv2.CV_32F, 0, 1)
    gradient = cv2.magnitude(dx, dy)
    gradient /= max(float(np.percentile(gradient, 99.5)), 1.0)
    values: list[float] = []
    for path in paths:
        mask = np.zeros(gray.shape, dtype=np.uint8)
        cv2.polylines(mask, [as_points(path)], False, 255, 3, cv2.LINE_AA)
        values.extend(np.clip(gradient[mask > 0], 0.0, 1.0).tolist())
    return {
        "mean": round(float(np.mean(values)), 4),
        "median": round(float(np.median(values)), 4),
        "p25": round(float(np.percentile(values, 25)), 4),
    }


def source_line_cost(gray: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    dx = cv2.Scharr(blurred, cv2.CV_32F, 1, 0)
    dy = cv2.Scharr(blurred, cv2.CV_32F, 0, 1)
    gradient = cv2.magnitude(dx, dy)
    gradient /= max(float(np.percentile(gradient, 99.5)), 1.0)
    darkness = np.clip((105.0 - gray.astype(np.float32)) / 105.0, 0.0, 1.0)
    score = np.clip(0.78 * gradient + 0.22 * darkness, 0.0, 1.0)
    return 1.05 - score


def snap_anchor(cost: np.ndarray, point: list[float], radius: int = 4) -> tuple[int, int]:
    x, y = map(int, map(round, point))
    y0, y1 = max(0, y - radius), min(cost.shape[0], y + radius + 1)
    x0, x1 = max(0, x - radius), min(cost.shape[1], x + radius + 1)
    patch = cost[y0:y1, x0:x1].copy()
    yy, xx = np.indices(patch.shape)
    distance = np.hypot(xx + x0 - x, yy + y0 - y)
    ranked = patch + distance * 0.035
    py, px = np.unravel_index(int(np.argmin(ranked)), ranked.shape)
    return int(px + x0), int(py + y0)


def snap_path_to_source(cost: np.ndarray, path: list[list[float]], corridor: int = 7) -> list[list[int]]:
    anchors = [snap_anchor(cost, point) for point in path]
    routed: list[list[int]] = []
    for (ax, ay), (bx, by) in zip(anchors, anchors[1:]):
        x0, x1 = max(0, min(ax, bx) - corridor), min(cost.shape[1], max(ax, bx) + corridor + 1)
        y0, y1 = max(0, min(ay, by) - corridor), min(cost.shape[0], max(ay, by) + corridor + 1)
        local_cost = cost[y0:y1, x0:x1].copy()
        corridor_mask = np.zeros(local_cost.shape, dtype=np.uint8)
        cv2.line(corridor_mask, (ax - x0, ay - y0), (bx - x0, by - y0), 255, corridor * 2 + 1, cv2.LINE_AA)
        local_cost[corridor_mask == 0] = 50.0
        route, _ = route_through_array(
            local_cost,
            (ay - y0, ax - x0),
            (by - y0, bx - x0),
            fully_connected=True,
            geometric=True,
        )
        segment = [[int(x + x0), int(y + y0)] for y, x in route]
        routed.extend(segment if not routed else segment[1:])
    dense = np.asarray(routed, dtype=np.float32)
    window = min(15, len(dense) if len(dense) % 2 else len(dense) - 1)
    if window >= 5:
        smooth_x = savgol_filter(dense[:, 0], window, 2, mode="interp")
        smooth_y = savgol_filter(dense[:, 1], window, 2, mode="interp")
        dense = np.column_stack([smooth_x, smooth_y])
        dense[0] = routed[0]
        dense[-1] = routed[-1]
    simplified = cv2.approxPolyDP(np.round(dense).astype(np.int32), 0.55, False).reshape(-1, 2)
    return simplified.astype(int).tolist()


def path_shift(seed_paths: list[list[list[float]]], snapped_paths: list[list[list[float]]]) -> dict[str, float]:
    seed = np.concatenate([as_points(path) for path in seed_paths], axis=0).astype(np.float32)
    snapped = np.concatenate([as_points(path) for path in snapped_paths], axis=0).astype(np.float32)
    distances, _ = cKDTree(snapped).query(seed)
    return {
        "mean_px": round(float(np.mean(distances)), 3),
        "median_px": round(float(np.median(distances)), 3),
        "max_px": round(float(np.max(distances)), 3),
    }


def build_ownership_mask(
    shape: tuple[int, int],
    front: dict,
    main_paths: dict[str, list[list[int]]],
    left_paths: dict[str, list[list[int]]],
    right_paths: dict[str, list[list[int]]],
) -> np.ndarray:
    lower_edge = [point for section in front["bang_tip_sections"] for point in section]
    main_polygon = (
        main_paths["upper_left_boundary"]
        + main_paths["left_tip_boundary"][1:]
        + lower_edge[1:]
        + list(reversed(main_paths["upper_right_boundary"][:-1]))
    )
    left_polygon = left_paths["ear_front_outer_edge"] + list(reversed(left_paths["ear_front_inner_edge"]))
    right_polygon = right_paths["outer_edge"] + list(reversed(right_paths["inner_edge"]))
    ownership = np.zeros(shape, dtype=np.uint8)
    for polygon in (main_polygon, left_polygon, right_polygon):
        cv2.fillPoly(ownership, [as_points(polygon)], 255, cv2.LINE_AA)
    return ownership


def trace_dark_masses(source: np.ndarray, ownership: np.ndarray, threshold: int = 45) -> tuple[np.ndarray, list[list[list[int]]]]:
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    dark = np.where((gray <= threshold) & (ownership > 0), 255, 0).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    cleaned = np.zeros_like(dark)
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] >= 12:
            cleaned[labels == label] = 255
    contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    paths: list[list[list[int]]] = []
    for contour in contours:
        if cv2.arcLength(contour, True) < 12:
            continue
        simplified = cv2.approxPolyDP(contour, 0.45, True).reshape(-1, 2)
        if len(simplified) >= 3:
            paths.append(simplified.astype(int).tolist() + [simplified[0].astype(int).tolist()])
    paths.sort(key=lambda path: (-cv2.contourArea(as_points(path)), min(point[1] for point in path), min(point[0] for point in path)))
    return cleaned, paths


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    measurement = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    front = measurement["hair_front"]
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    line_cost = source_line_cost(gray)
    seed_main = {
        "upper_left_boundary": MAIN_FRINGE_UPPER_LEFT,
        "left_tip_boundary": MAIN_FRINGE_LEFT_TIP,
        "upper_right_boundary": MAIN_FRINGE_UPPER_RIGHT,
    }
    seed_left = {key: value for key, value in LEFT_TEMPLE_LOCK.items() if key.endswith("edge")}
    seed_right = {key: value for key, value in RIGHT_EAR_FRONT_LOCK.items() if key.endswith("edge")}
    snapped_main = {key: snap_path_to_source(line_cost, value) for key, value in seed_main.items()}
    snapped_left = {key: snap_path_to_source(line_cost, value) for key, value in seed_left.items()}
    snapped_right = {key: snap_path_to_source(line_cost, value) for key, value in seed_right.items()}

    trace = {
        "version": "varsity_bob_front_hair_source_ink_trace_v5_outer_boundaries_only",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "coarse_ownership_reference": "workspace/source_character/varsity_bob/user_front_hair_reference_v1.png",
        "coarse_reference_policy": "semantic extent only; no red annotation pixels are used as final geometry",
        "parting_root": front["parting_root"],
        "main_fringe": {
            **snapped_main,
            "seed_boundaries": seed_main,
            "hair_skin_edges": front["bang_tip_sections"],
            "trace_basis": "source-edge-cost snapped outer boundaries plus measured hair/skin transitions; internal dark masses remain analysis-only",
        },
        "viewer_left_temple_lock": {
            **snapped_left,
            "seed_boundaries": seed_left,
            "trace_basis": "source-edge-cost snapped dark outer ink around the temple and ear-front strands",
        },
        "viewer_right_ear_front_lock": {
            **snapped_right,
            "side_hair_merge": RIGHT_EAR_FRONT_LOCK["side_hair_merge"],
            "seed_boundaries": seed_right,
            "trace_basis": "source-edge-cost snapped dark ink around the ear-front lock",
        },
        "render_order": "above face features, ears, and side hair",
        "review_status": "source_snapped_outer_boundaries_only_candidate",
    }

    ownership = build_ownership_mask(source.shape[:2], front, snapped_main, snapped_left, snapped_right)
    dark_mask, dark_mass_paths = trace_dark_masses(source, ownership)
    trace["analysis_only"] = {
        "dark_mass_boundaries": dark_mass_paths,
        "dark_mass_extraction": {
            "grayscale_threshold_max": 45,
            "minimum_component_area_px": 12,
            "source_pixel_derived": True,
        },
        "rendered": False,
    }
    TRACE_OUTPUT.write_text(json.dumps(trace, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")

    main_outline_paths = [
        trace["main_fringe"]["upper_left_boundary"],
        trace["main_fringe"]["left_tip_boundary"],
        trace["main_fringe"]["upper_right_boundary"],
        *trace["main_fringe"]["hair_skin_edges"],
    ]
    left_paths = list(snapped_left.values())
    right_paths = list(snapped_right.values())

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    draw_paths(overlay, main_outline_paths, (88, 232, 255, 255), 1)
    draw_paths(overlay, left_paths, (106, 230, 96, 255), 1)
    draw_paths(overlay, right_paths, (106, 230, 96, 255), 1)
    root = tuple(map(int, trace["parting_root"]))
    cv2.drawMarker(overlay, root, (78, 196, 255, 255), cv2.MARKER_CROSS, 9, 2, cv2.LINE_AA)
    cv2.imwrite(str(OVERLAY_OUTPUT), overlay)

    composed = cv2.cvtColor(source, cv2.COLOR_BGR2BGRA)
    alpha = overlay[:, :, 3:4].astype(np.float32) / 255.0
    composed[:, :, :3] = np.round(composed[:, :, :3] * (1.0 - alpha) + overlay[:, :, :3] * alpha).astype(np.uint8)
    x0, y0, x1, y1 = CROP
    crop = cv2.resize(composed[y0:y1, x0:x1, :3], None, fx=3.4, fy=3.4, interpolation=cv2.INTER_CUBIC)
    header = np.full((42, crop.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, "FRONT HAIR - SOURCE-SNAPPED OUTER BOUNDARIES ONLY", (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (232, 232, 232), 1, cv2.LINE_AA)
    cv2.imwrite(str(REVIEW_OUTPUT), np.vstack([header, crop]))

    report = {
        "version": "varsity_bob_front_hair_source_ink_report_v5_outer_boundaries_only",
        "trace": "outputs/generated/varsity_bob/front_hair_source_ink_trace_v5.json",
        "overlay": "outputs/generated/varsity_bob/front_hair_source_ink_overlay_v5.png",
        "review": "outputs/generated/varsity_bob/front_hair_source_ink_review_v5.png",
        "ownership_regions": ["main_fringe", "viewer_left_temple_lock", "viewer_right_ear_front_lock"],
        "edge_strength": {
            "main_fringe_outline": edge_strength(gray, main_outline_paths),
            "viewer_left_temple_lock": edge_strength(gray, left_paths),
            "viewer_right_ear_front_lock": edge_strength(gray, right_paths),
        },
        "annotation_pixels_rendered": False,
        "trace_bbox": [320, 90, 513, 291],
        "coarse_reference_bbox": [325.786, 90.524, 513.995, 290.893],
        "coarse_extent_preserved": True,
        "dark_mass_threshold_gray": 45,
        "dark_mass_pixel_count": int(np.count_nonzero(dark_mask)),
        "dark_mass_boundary_count": len(dark_mass_paths),
        "dark_mass_boundaries_rendered": False,
        "outer_boundaries_only_rendered": True,
        "invented_internal_splines_rendered": False,
        "outer_boundary_snap": {
            "main_fringe": path_shift(list(seed_main.values()), list(snapped_main.values())),
            "viewer_left_temple_lock": path_shift(list(seed_left.values()), list(snapped_left.values())),
            "viewer_right_ear_front_lock": path_shift(list(seed_right.values()), list(snapped_right.values())),
            "cost_basis": "78% source Scharr gradient plus 22% source darkness, constrained to a 7px seed corridor",
        },
        "review_status": "candidate_pending_visual_review",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(TRACE_OUTPUT)
    print(OVERLAY_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
