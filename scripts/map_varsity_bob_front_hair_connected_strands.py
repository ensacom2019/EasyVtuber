"""Map the user's missing-strand markup and recover source hair seams inside it."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize

from trace_varsity_bob_front_hair_from_boundary_v3 import estimate_affine, prune_short_terminal_branches, red_mask


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
REFERENCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "user_front_hair_connected_strands_reference_v1.png"
OUTER_ALPHA = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_boundary_v3_smooth_alpha.png"
SEMANTIC_GUIDE = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
MAPPED_MASK = OUTPUT_DIR / "front_hair_connected_strands_mapped_mask_v3.png"
SOURCE_EDGE_MASK = OUTPUT_DIR / "front_hair_connected_strands_source_edge_mask_v3.png"
FACE_EDGE_MASK = OUTPUT_DIR / "front_hair_face_facing_edge_mask_v3.png"
HAIR_RETURN_MASK = OUTPUT_DIR / "front_hair_hair_facing_return_mask_v3.png"
STRAND_ALPHA = OUTPUT_DIR / "front_hair_connected_strands_smooth_alpha_v3.png"
COMBINED_ALPHA = OUTPUT_DIR / "front_hair_boundary_v6_paired_strands_alpha.png"
COMBINED_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v6_paired_strands_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_connected_strands_review_v3.png"
REPORT = OUTPUT_DIR / "front_hair_connected_strands_report_v3.json"
CROP = (325, 135, 465, 240)


def remove_small_components(mask: np.ndarray, minimum_area: int) -> tuple[np.ndarray, list[dict]]:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    clean = np.zeros_like(mask)
    kept: list[dict] = []
    for label in range(1, count):
        x, y, width, height, area = map(int, stats[label])
        if area < minimum_area:
            continue
        clean[labels == label] = 255
        kept.append({"bbox": [x, y, x + width - 1, y + height - 1], "area_px": area})
    return clean, kept


def fill_outer_contour(alpha: np.ndarray) -> np.ndarray:
    contours, _ = cv2.findContours(np.where(alpha >= 8, 255, 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise RuntimeError("active front-hair outer contour is missing")
    contour = max(contours, key=lambda item: cv2.arcLength(item, True))
    filled = np.zeros_like(alpha)
    cv2.drawContours(filled, [contour], -1, 255, cv2.FILLED)
    return filled


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_CUBIC)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def render_paths(mask: np.ndarray) -> tuple[np.ndarray, dict]:
    component_count = cv2.connectedComponents(mask, connectivity=8)[0] - 1
    alpha = cv2.GaussianBlur(mask, (3, 3), 0.45)
    alpha[alpha < 8] = 0
    return alpha, {"source_component_count": int(component_count), "render_pass_count": 1, "blur_sigma_px": 0.45}


def build_marker_regions(mapped: np.ndarray) -> list[dict]:
    grouped = cv2.dilate(mapped, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(grouped, connectivity=8)
    regions: list[dict] = []
    for label in range(1, count):
        x, y, width, height, area = map(int, stats[label])
        if area < 20:
            continue
        regions.append({
            "mask": np.where(labels == label, 255, 0).astype(np.uint8),
            "bbox": [x, y, x + width - 1, y + height - 1],
            "area_px": area,
        })
    return regions


def select_source_paths(source_edges: np.ndarray, regions: list[dict], keep_per_region: int) -> tuple[np.ndarray, list[dict]]:
    selected = np.zeros_like(source_edges)
    selections: list[dict] = []
    search_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    core_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    for index, region in enumerate(regions):
        search = cv2.dilate(region["mask"], search_kernel)
        core = cv2.dilate(region["mask"], core_kernel)
        local = cv2.bitwise_and(source_edges, search)
        local = np.where(skeletonize(local > 0), 255, 0).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(local, connectivity=8)
        ranked: list[tuple[float, np.ndarray, dict]] = []
        for label in range(1, count):
            x, y, width, height, area = map(int, stats[label])
            if area < 8 or height < 4:
                continue
            component = np.where(labels == label, 255, 0).astype(np.uint8)
            core_hits = int(np.count_nonzero((component > 0) & (core > 0)))
            if core_hits < 2:
                continue
            horizontal_penalty = max(0, width - 3 * max(height, 1)) * 1.5
            score = area + core_hits * 0.8 + height * 0.35 - horizontal_penalty
            ranked.append((score, component, {
                "source_edge_area_px": area,
                "bbox": [x, y, x + width - 1, y + height - 1],
                "core_hits": core_hits,
            }))
        ranked.sort(key=lambda item: item[0], reverse=True)
        kept = ranked[:keep_per_region]
        for _, component, _ in kept:
            selected[component > 0] = 255
        selections.append({
            "region_index": index,
            "region_bbox": region["bbox"],
            "region_area_px": region["area_px"],
            "candidate_component_count": len(ranked),
            "selected_components": [metadata for _, _, metadata in kept],
        })
    selected = prune_short_terminal_branches(selected, minimum_length=5)
    return selected, selections


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    reference = cv2.imread(str(REFERENCE), cv2.IMREAD_COLOR)
    outer_alpha = cv2.imread(str(OUTER_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or reference is None or outer_alpha is None:
        raise FileNotFoundError("connected-strand mapping input is missing")

    annotation = red_mask(reference)
    affine, fit = estimate_affine(reference, source, annotation)
    mapped = cv2.warpAffine(annotation, affine, (source.shape[1], source.shape[0]), flags=cv2.INTER_NEAREST)
    mapped = cv2.morphologyEx(mapped, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    cv2.imwrite(str(MAPPED_MASK), mapped)
    marker_region_defs = build_marker_regions(mapped)

    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    canny = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 24, 76, L2gradient=True)
    dark_context = cv2.boxFilter((gray <= 125).astype(np.float32), cv2.CV_32F, (7, 7), normalize=True)
    hair_binary = np.where(gray <= 150, 255, 0).astype(np.uint8)
    hair_binary = cv2.morphologyEx(hair_binary, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    component_count, component_labels, _, _ = cv2.connectedComponentsWithStats(hair_binary, connectivity=8)
    crown_label = int(component_labels[100, 430])
    if crown_label == 0 or crown_label >= component_count:
        raise RuntimeError("crown seed did not resolve to the connected hair material")
    hair_material = np.where(component_labels == crown_label, 255, 0).astype(np.uint8)
    hair_material_support = cv2.dilate(hair_material, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    source_candidates = cv2.bitwise_and(canny, hair_material_support)
    source_candidates[dark_context < 0.20] = 0

    guide = json.loads(SEMANTIC_GUIDE.read_text(encoding="utf-8"))
    features = guide["groups"]["face_features"]
    face_exclusion = np.zeros_like(source_candidates)
    render_exclusion = np.zeros_like(source_candidates)
    for name in (
        "brow_left",
        "brow_right",
        "eye_left_upper_lid",
        "eye_left_lower_lid",
        "eye_right_upper_lid",
        "eye_right_lower_lid",
    ):
        points = np.round(np.asarray(features[name], dtype=np.float32)).astype(np.int32)
        thickness = 3 if name.startswith("brow_") else 4
        cv2.polylines(face_exclusion, [points.reshape(-1, 1, 2)], False, 255, thickness, cv2.LINE_8)
        render_thickness = 1 if name.startswith("brow_") else 3
        cv2.polylines(render_exclusion, [points.reshape(-1, 1, 2)], False, 255, render_thickness, cv2.LINE_8)
    source_candidates[face_exclusion > 0] = 0
    blue, green, red = cv2.split(source)
    skin = (
        (gray >= 140)
        & (red.astype(np.int16) - blue.astype(np.int16) >= 20)
        & (red.astype(np.int16) - green.astype(np.int16) >= 10)
    ).astype(np.uint8) * 255
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    skin_support = cv2.dilate(skin, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    hair_core = cv2.erode(hair_material, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))

    face_source_edges = cv2.bitwise_and(source_candidates, skin_support)
    hair_return_edges = cv2.bitwise_and(source_candidates, hair_core)
    hair_return_edges[outer_alpha >= 8] = 0
    face_candidates, face_region_selections = select_source_paths(face_source_edges, marker_region_defs, keep_per_region=1)
    hair_candidates, hair_region_selections = select_source_paths(hair_return_edges, marker_region_defs, keep_per_region=1)
    face_candidates, face_kept = remove_small_components(face_candidates, minimum_area=8)
    hair_candidates, hair_kept = remove_small_components(hair_candidates, minimum_area=8)
    candidates = cv2.bitwise_or(face_candidates, hair_candidates)
    candidates, kept = remove_small_components(candidates, minimum_area=8)
    cv2.imwrite(str(SOURCE_EDGE_MASK), candidates)
    cv2.imwrite(str(FACE_EDGE_MASK), face_candidates)
    cv2.imwrite(str(HAIR_RETURN_MASK), hair_candidates)
    strand_alpha, path_metrics = render_paths(candidates)
    strand_alpha[render_exclusion > 0] = 0
    cv2.imwrite(str(STRAND_ALPHA), strand_alpha)
    combined_alpha = np.maximum(outer_alpha, strand_alpha)
    cv2.imwrite(str(COMBINED_ALPHA), combined_alpha)
    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    outer_visible = outer_alpha >= 8
    face_visible = face_candidates > 0
    hair_visible = hair_candidates > 0
    overlay[outer_visible, :3] = (235, 190, 76)
    overlay[face_visible, :3] = (90, 225, 115)
    overlay[hair_visible, :3] = (55, 205, 245)
    overlay[:, :, 3] = np.round(combined_alpha.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(COMBINED_OVERLAY), overlay)

    x0, y0, x1, y1 = CROP
    mapped_panel = source[y0:y1, x0:x1].copy()
    mapped_colour = np.full_like(mapped_panel, (32, 40, 255))
    mapped_alpha = (mapped[y0:y1, x0:x1, None].astype(np.float32) / 255.0) * 0.62
    mapped_panel = np.round(mapped_panel * (1.0 - mapped_alpha) + mapped_colour * mapped_alpha).astype(np.uint8)
    face_panel = source[y0:y1, x0:x1].copy()
    face_panel[face_candidates[y0:y1, x0:x1] > 0] = (90, 225, 115)
    hair_panel = source[y0:y1, x0:x1].copy()
    hair_panel[hair_candidates[y0:y1, x0:x1] > 0] = (55, 205, 245)
    outer_panel = source[y0:y1, x0:x1].copy()
    outer_panel[outer_alpha[y0:y1, x0:x1] >= 8] = (235, 190, 76)
    outer_panel[face_candidates[y0:y1, x0:x1] > 0] = (90, 225, 115)
    outer_panel[hair_candidates[y0:y1, x0:x1] > 0] = (55, 205, 245)
    panels = [
        labelled_panel(mapped_panel, "APPROXIMATE SEARCH ROIS ONLY"),
        labelled_panel(face_panel, "FACE-FACING HAIR / SKIN EDGES"),
        labelled_panel(hair_panel, "HAIR-FACING RETURN EDGES"),
        labelled_panel(outer_panel, "PAIRED STRAND BOUNDARIES"),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2], separator, panels[3]]))

    marker_regions = []
    covered_regions = 0
    paired_regions = 0
    for region_def in marker_region_defs:
        area = region_def["area_px"]
        region = cv2.dilate(region_def["mask"], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        added = int(np.count_nonzero((region > 0) & (candidates > 0)))
        face_edge_pixels = int(np.count_nonzero((region > 0) & (face_candidates > 0)))
        hair_return_pixels = int(np.count_nonzero((region > 0) & (hair_candidates > 0)))
        recovered = int(np.count_nonzero((region > 0) & (combined_alpha >= 8)))
        marker_regions.append({
            "annotation_area_px": area,
            "added_source_edge_px": added,
            "active_outer_or_strand_edge_px": recovered,
            "face_facing_edge_px": face_edge_pixels,
            "hair_facing_return_edge_px": hair_return_pixels,
            "paired": face_edge_pixels > 0 and hair_return_pixels > 0,
        })
        covered_regions += int(recovered > 0)
        paired_regions += int(face_edge_pixels > 0 and hair_return_pixels > 0)

    payload = {
        "version": "varsity_bob_front_hair_connected_strands_v3_paired_face_and_hair_edges",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "reference": "workspace/source_character/varsity_bob/user_front_hair_connected_strands_reference_v1.png",
        "reference_role": "approximate ROI only; red stroke geometry is never snapped, traced, or rendered",
        "annotation_geometry_pixels_rendered": 0,
        "affine_fit": fit,
        "reference_to_source_affine": affine.tolist(),
        "source_edge_components": kept,
        "face_facing_edge_components": face_kept,
        "hair_facing_return_components": hair_kept,
        "face_region_selections": face_region_selections,
        "hair_return_region_selections": hair_region_selections,
        "path_rendering": path_metrics,
        "path_source": "ranked connected components from the source Canny graph inside each annotation ROI; annotation pixels never define path geometry",
        "marker_region_count": len(marker_regions),
        "marker_regions_with_recovered_edges": covered_regions,
        "marker_regions_with_paired_face_and_hair_edges": paired_regions,
        "marker_region_metrics": marker_regions,
        "all_source_edges_touch_crown_connected_hair_material": bool(np.all(hair_material_support[candidates > 0] > 0)),
        "face_feature_exclusion": "brow centerlines are removed from source candidates, but oblique hair-tip paths may enter the surrounding brow corridor; validation rejects continuous brow-curve copying rather than deleting the entire overlap zone",
        "artifacts": {
            "mapped_mask": "outputs/generated/varsity_bob/front_hair_connected_strands_mapped_mask_v3.png",
            "source_edge_mask": "outputs/generated/varsity_bob/front_hair_connected_strands_source_edge_mask_v3.png",
            "face_edge_mask": "outputs/generated/varsity_bob/front_hair_face_facing_edge_mask_v3.png",
            "hair_return_mask": "outputs/generated/varsity_bob/front_hair_hair_facing_return_mask_v3.png",
            "strand_alpha": "outputs/generated/varsity_bob/front_hair_connected_strands_smooth_alpha_v3.png",
            "combined_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v6_paired_strands_alpha.png",
            "combined_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v6_paired_strands_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_connected_strands_review_v3.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (MAPPED_MASK, SOURCE_EDGE_MASK, FACE_EDGE_MASK, HAIR_RETURN_MASK, STRAND_ALPHA, COMBINED_ALPHA, COMBINED_OVERLAY, REVIEW, REPORT):
        print(path)


if __name__ == "__main__":
    main()
