"""Build a visible front-hair ownership mask flowing forward from the parting."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v7.json"
MASK_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_visible_coverage_mask_v1.png"
OVERLAY_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_visible_coverage_overlay_v1.png"
REVIEW_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_visible_coverage_review_v1.png"
REPORT_OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "front_hair_visible_coverage_report_v1.json"
CROP = (330, 80, 510, 225)


def points(values: list[list[float]]) -> np.ndarray:
    return np.array([[round(x), round(y)] for x, y in values], dtype=np.int32)


def checkerboard(height: int, width: int, tile: int = 10) -> np.ndarray:
    yy, xx = np.indices((height, width))
    cells = (xx // tile + yy // tile) % 2
    board = np.where(cells[..., None] == 0, 214, 174).astype(np.uint8)
    return np.repeat(board, 3, axis=2)


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    front = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["hair_front"]
    height, width = source.shape[:2]

    lower_boundary = [point for section in front["bang_tip_sections"] for point in section]
    ownership_polygon = (
        front["front_side_seam_left"]
        + lower_boundary[1:]
        + list(reversed(front["front_side_seam_right"][:-1]))
    )
    ownership = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(ownership, [points(ownership_polygon)], 255, cv2.LINE_AA)

    rgb = cv2.cvtColor(source, cv2.COLOR_BGR2RGB).astype(np.int16)
    red, green, blue = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    skin = (red > 155) & ((red - blue) > 25) & ((red - green) > 8)
    candidate = ((ownership > 0) & ~skin).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(candidate, connectivity=8)
    root_x, root_y = front["parting_root"]
    root_label = int(labels[root_y, root_x])
    if root_label == 0:
        nearby = labels[root_y - 3 : root_y + 4, root_x - 3 : root_x + 4]
        nonzero = nearby[nearby > 0]
        if nonzero.size == 0:
            raise RuntimeError("parting root does not touch the front-hair candidate")
        root_label = int(np.bincount(nonzero).argmax())
    alpha = np.where(labels == root_label, 255, 0).astype(np.uint8)
    alpha[ownership == 0] = 0
    cv2.imwrite(str(MASK_OUTPUT), alpha)
    preview_overlay = np.zeros((height, width, 4), dtype=np.uint8)
    preview_overlay[:, :, :3] = (220, 190, 48)
    preview_overlay[:, :, 3] = np.round(alpha.astype(np.float32) * 0.38).astype(np.uint8)
    cv2.imwrite(str(OVERLAY_OUTPUT), preview_overlay)

    x0, y0, x1, y1 = CROP
    source_crop = source[y0:y1, x0:x1]
    mask_crop = alpha[y0:y1, x0:x1]
    tint = np.full_like(source_crop, (230, 178, 52))
    mix = (mask_crop[..., None].astype(np.float32) / 255.0) * 0.42
    overlay = (source_crop * (1.0 - mix) + tint * mix).astype(np.uint8)
    seams = overlay.copy()
    for seam in (front["front_side_seam_left"], front["front_side_seam_right"]):
        local = points(seam) - np.array([x0, y0])
        cv2.polylines(seams, [local], False, (80, 235, 255), 1, cv2.LINE_AA)
    board = checkerboard(y1 - y0, x1 - x0)
    solid = np.full_like(board, (52, 178, 230))
    alpha_mix = mask_crop[..., None].astype(np.float32) / 255.0
    mask_review = (solid * alpha_mix + board * (1.0 - alpha_mix)).astype(np.uint8)

    panels = []
    for panel, title in ((seams, "SOURCE OWNERSHIP"), (mask_review, "VISIBLE FRONT-HAIR MASK")):
        enlarged = cv2.resize(panel, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
        header = np.full((34, enlarged.shape[1], 3), 24, dtype=np.uint8)
        cv2.putText(header, title, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (232, 232, 232), 1, cv2.LINE_AA)
        panels.append(np.vstack([header, enlarged]))
    separator = np.full((panels[0].shape[0], 6, 3), 24, dtype=np.uint8)
    cv2.imwrite(str(REVIEW_OUTPUT), np.hstack([panels[0], separator, panels[1]]))

    samples = {
        "hair": [[441, 94], [410, 145], [430, 165], [470, 160]],
        "skin_gaps": [[454, 170], [420, 205], [480, 190]],
        "non_front": [[330, 180], [515, 180], [390, 225]],
    }
    report = {
        "version": "varsity_bob_front_hair_visible_coverage_v1",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "measurement": "outputs/generated/varsity_bob/hair_layer_measurement_v7.json",
        "mask": "outputs/generated/varsity_bob/front_hair_visible_coverage_mask_v1.png",
        "preview_overlay": "outputs/generated/varsity_bob/front_hair_visible_coverage_overlay_v1.png",
        "review": "outputs/generated/varsity_bob/front_hair_visible_coverage_review_v1.png",
        "classification": "visible_geometry_mask_not_final_painted_part",
        "component_count": int(count - 1),
        "selected_component_area": int(stats[root_label, cv2.CC_STAT_AREA]),
        "samples": {
            kind: [{"point": point, "alpha": int(alpha[point[1], point[0]])} for point in values]
            for kind, values in samples.items()
        },
        "review_status": "candidate_pending_visual_review",
    }
    REPORT_OUTPUT.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(MASK_OUTPUT)
    print(OVERLAY_OUTPUT)
    print(REVIEW_OUTPUT)
    print(REPORT_OUTPUT)


if __name__ == "__main__":
    main()
