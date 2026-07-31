"""Compare the source cheek/jaw guide against the generated head-base alpha.

This is a geometry gate only.  It never reuses source pixels as a part: the
source contour describes where the independently generated head-base silhouette
must sit in the assembled canvas.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
GUIDE = OUT / "step_01b_source_jaw_contour.json"
MANIFEST = OUT / "candidate_part_manifest.json"
SOURCE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
PREVIEW = OUT / "step_03b_head_jaw_alignment.png"
REPORT = OUT / "step_03b_head_jaw_alignment.json"


def placed_head_alpha(manifest: dict[str, object]) -> np.ndarray:
    part = next(item for item in manifest["placements"] if item["id"] == "head_face_base")
    asset = ROOT / part["file"]
    with Image.open(asset) as image:
        alpha = image.convert("RGBA").getchannel("A")
        visible = alpha.getbbox()
        if visible is None:
            raise RuntimeError(f"Head asset has no visible alpha: {asset}")
        alpha = alpha.crop(visible)
        target = part["target_box"]
        target_w, target_h = target[2] - target[0], target[3] - target[1]
        scale = min(target_w / alpha.width, target_h / alpha.height)
        size = (round(alpha.width * scale), round(alpha.height * scale))
        alpha = alpha.resize(size, Image.Resampling.LANCZOS)
    canvas = np.zeros((1774, 887), dtype=np.uint8)
    left = target[0] + (target_w - size[0]) // 2
    top = target[1] + (target_h - size[1]) // 2
    canvas[top:top + size[1], left:left + size[0]] = np.asarray(alpha)
    return canvas


def side_edges(alpha: np.ndarray, rows: list[int], center_x: float) -> tuple[list[list[int]], list[list[int]]]:
    left, right = [], []
    for y in rows:
        visible = np.where(alpha[y] > 24)[0]
        if not len(visible):
            raise RuntimeError(f"No head-base alpha at jaw guide row {y}")
        # There is one contiguous generated face region at these rows.  Choose
        # the visible run that contains the locked facial centre.
        groups = np.split(visible, np.where(np.diff(visible) > 1)[0] + 1)
        group = min(groups, key=lambda xs: abs(float(xs.mean()) - center_x))
        left.append([int(group[0]), y])
        right.append([int(group[-1]), y])
    return left, right


def main() -> None:
    guide = json.loads(GUIDE.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    source_left = guide["skin_boundary_left"]
    source_right = guide["skin_boundary_right"]
    rows = [point[1] for point in source_left]
    alpha = placed_head_alpha(manifest)
    candidate_left, candidate_right = side_edges(alpha, rows, guide["chin_anchor"][0])

    left_error = [abs(a[0] - b[0]) for a, b in zip(source_left, candidate_left)]
    right_error = [abs(a[0] - b[0]) for a, b in zip(source_right, candidate_right)]
    all_error = left_error + right_error

    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    crop_x0, crop_x1, crop_y0, crop_y1 = 350, 540, 260, 382
    source_crop = image[crop_y0:crop_y1, crop_x0:crop_x1].copy()
    candidate_crop = source_crop.copy()
    candidate_crop[:] = (35, 35, 35)
    candidate_crop[alpha[crop_y0:crop_y1, crop_x0:crop_x1] > 24] = (110, 110, 110)

    def draw_path(canvas: np.ndarray, paths: list[list[list[int]]], color: tuple[int, int, int]) -> None:
        for path in paths:
            points = np.asarray(path, dtype=np.int32) - [crop_x0, crop_y0]
            cv2.polylines(canvas, [points], False, color, 1, cv2.LINE_AA)

    draw_path(source_crop, [source_left, source_right], (220, 218, 41))
    draw_path(candidate_crop, [source_left, source_right], (220, 218, 41))
    draw_path(candidate_crop, [candidate_left, candidate_right], (193, 71, 255))
    panel = np.hstack((source_crop, candidate_crop))
    enlarged = cv2.resize(panel, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    header = np.full((46, enlarged.shape[1], 3), 25, dtype=np.uint8)
    mean_error = float(np.mean(all_error))
    text = f"SOURCE JAW (cyan) vs GENERATED HEAD ALPHA (magenta) | mean edge error {mean_error:.2f}px"
    cv2.putText(header, text, (10, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (230, 235, 240), 1, cv2.LINE_AA)
    cv2.imwrite(str(PREVIEW), np.vstack((header, enlarged)))
    REPORT.write_text(json.dumps({
        "version": "fox_mage_head_jaw_alignment_v1",
        "role": "source_geometry_validation_only_not_artwork",
        "mean_edge_error_px": round(mean_error, 3),
        "max_edge_error_px": int(max(all_error)),
        "left_mean_error_px": round(float(np.mean(left_error)), 3),
        "right_mean_error_px": round(float(np.mean(right_error)), 3),
        "source_contour": {"left": source_left, "right": source_right},
        "generated_head_alpha_contour": {"left": candidate_left, "right": candidate_right},
        "acceptance": {
            "maximum_mean_edge_error_px": 5.0,
            "passed": mean_error <= 5.0 and max(all_error) <= 12,
        },
        "preview": PREVIEW.relative_to(ROOT).as_posix(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"preview": str(PREVIEW), "mean_edge_error_px": round(mean_error, 3), "max_edge_error_px": int(max(all_error))}))


if __name__ == "__main__":
    main()
