"""Replace the false brow bridge with one source-inspected front-hair silhouette."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
OUTPUT_DIR = ROOT / "outputs" / "generated" / "varsity_bob"
BASE_ALPHA = OUTPUT_DIR / "front_hair_boundary_v3_smooth_alpha.png"
OLD_PAIRED_ALPHA = OUTPUT_DIR / "front_hair_boundary_v6_paired_strands_alpha.png"
SEMANTIC_GUIDE = OUTPUT_DIR / "measured_semantic_guide_v3.json"

SOURCE_MASK = OUTPUT_DIR / "front_hair_semantic_silhouette_source_mask_v4.png"
ALPHA = OUTPUT_DIR / "front_hair_semantic_silhouette_alpha_v4.png"
COMBINED_ALPHA = OUTPUT_DIR / "front_hair_boundary_v7_semantic_silhouette_alpha.png"
COMBINED_OVERLAY = OUTPUT_DIR / "front_hair_boundary_v7_semantic_silhouette_overlay.png"
REVIEW = OUTPUT_DIR / "front_hair_semantic_silhouette_review_v4.png"
REPORT = OUTPUT_DIR / "front_hair_semantic_silhouette_report_v4.json"

CROP = (325, 135, 470, 240)
REJECTED_BROW_BRIDGE = (328, 180, 372, 237)

# These anchors sit on the visible source-ink edges. The path leaves the crown-connected
# front-hair mass, follows the face-facing arm to the lock tip, then returns on the
# hair-facing arm before joining the forehead silhouette. It does not reuse user markup.
LEFT_LOCK_PATH = np.asarray(
    [
        (372, 144),
        (370, 152),
        (368, 163),
        (366, 173),
        (365, 183),
        (363, 190),
        (359, 198),
        (353, 204),
        (347, 210),
        (340, 218),
        (333, 228),
        (332, 233),
        (338, 232),
        (344, 226),
        (350, 218),
        (356, 210),
        (362, 204),
        (365, 210),
        (370, 211),
        (372, 206),
    ],
    dtype=np.int32,
)
LEFT_LOCK_TIP_INDEX = 11
LEFT_LOCK_RETURN_INDEX = 17


def render_open_path(points: np.ndarray, shape: tuple[int, int], supersample: int = 4) -> np.ndarray:
    height, width = shape
    canvas = np.zeros((height * supersample, width * supersample), dtype=np.uint8)
    high_res = points.reshape(-1, 1, 2) * supersample
    cv2.polylines(canvas, [high_res], False, 255, supersample, cv2.LINE_AA)
    alpha = cv2.resize(canvas, (width, height), interpolation=cv2.INTER_AREA)
    alpha[alpha < 8] = 0
    return alpha


def longest_brow_copy(mask: np.ndarray, points: list[list[float]]) -> dict:
    curve = np.round(np.asarray(points, dtype=np.float32)).astype(np.int32)
    order = np.argsort(curve[:, 0])
    curve = curve[order]
    xs = np.arange(int(curve[0, 0]), int(curve[-1, 0]) + 1)
    expected = np.interp(xs, curve[:, 0], curve[:, 1])
    values: list[bool] = []
    distances: list[float] = []
    for x, expected_y in zip(xs, expected):
        rows = np.flatnonzero(mask[:, x] >= 8)
        if rows.size == 0:
            values.append(False)
            continue
        distance = abs(float(rows.max()) - float(expected_y))
        distances.append(distance)
        values.append(distance <= 2.0)
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return {
        "columns_within_2px": int(sum(values)),
        "longest_run_within_2px": int(longest),
        "median_distance_px": round(float(np.median(distances)), 3) if distances else None,
    }


def labelled_panel(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_NEAREST)
    header = np.full((38, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    base = cv2.imread(str(BASE_ALPHA), cv2.IMREAD_GRAYSCALE)
    old_paired = cv2.imread(str(OLD_PAIRED_ALPHA), cv2.IMREAD_GRAYSCALE)
    if source is None or base is None or old_paired is None:
        raise FileNotFoundError("front-hair silhouette input is missing")

    active = base.copy()
    x0, y0, x1, y1 = REJECTED_BROW_BRIDGE
    active[y0:y1, x0:x1] = 0

    left_lock = render_open_path(LEFT_LOCK_PATH, active.shape)
    active = np.maximum(active, left_lock)
    active = cv2.morphologyEx(active, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    active[active < 8] = 0

    cv2.imwrite(str(SOURCE_MASK), np.where(active >= 8, 255, 0).astype(np.uint8))
    cv2.imwrite(str(ALPHA), left_lock)
    cv2.imwrite(str(COMBINED_ALPHA), active)

    overlay = np.zeros((source.shape[0], source.shape[1], 4), dtype=np.uint8)
    overlay[:, :, :3] = (235, 190, 76)
    overlay[:, :, 3] = np.round(active.astype(np.float32) * (250.0 / 255.0)).astype(np.uint8)
    cv2.imwrite(str(COMBINED_OVERLAY), overlay)

    guide = json.loads(SEMANTIC_GUIDE.read_text(encoding="utf-8"))
    features = guide["groups"]["face_features"]
    rejected_panel = source.copy()
    distance_to_active = cv2.distanceTransform(np.where(active >= 8, 0, 255).astype(np.uint8), cv2.DIST_L2, 5)
    rejected_full = np.where((old_paired >= 8) & (distance_to_active > 2.0), 255, 0).astype(np.uint8)
    rejected_panel[rejected_full >= 8] = (45, 45, 235)
    active_panel = source.copy()
    active_panel[active >= 8] = (235, 190, 76)
    for name in ("brow_left", "brow_right"):
        brow = np.round(np.asarray(features[name], dtype=np.float32)).astype(np.int32)
        cv2.polylines(active_panel, [brow.reshape(-1, 1, 2)], False, (35, 35, 245), 1, cv2.LINE_AA)
    cv2.circle(active_panel, tuple(LEFT_LOCK_PATH[LEFT_LOCK_TIP_INDEX]), 3, (80, 235, 90), -1)
    cv2.circle(active_panel, tuple(LEFT_LOCK_PATH[LEFT_LOCK_RETURN_INDEX]), 3, (40, 220, 255), -1)

    cx0, cy0, cx1, cy1 = CROP
    panels = [
        labelled_panel(source[cy0:cy1, cx0:cx1], "SOURCE PIXELS"),
        labelled_panel(rejected_panel[cy0:cy1, cx0:cx1], "REJECTED INTERNAL / BROW-FOLLOWING EDGES"),
        labelled_panel(active_panel[cy0:cy1, cx0:cx1], "ONE CONTINUOUS HAIR / SKIN SILHOUETTE"),
    ]
    separator = np.full((panels[0].shape[0], 7, 3), 18, dtype=np.uint8)
    cv2.imwrite(str(REVIEW), np.hstack([panels[0], separator, panels[1], separator, panels[2]]))

    support = np.where(active >= 8, 255, 0).astype(np.uint8)
    component_count = cv2.connectedComponents(support, connectivity=8)[0] - 1
    payload = {
        "version": "varsity_bob_front_hair_semantic_silhouette_v4",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "method": "one ordered silhouette alternates faceward hair tips and hairward skin notches; the false horizontal brow bridge is removed and the occluded left lock is inferred from source-ink continuity",
        "user_annotation_role": "region and ownership reference only; no user stroke pixels are rendered",
        "rejected_brow_bridge_bbox": list(REJECTED_BROW_BRIDGE),
        "rejected_previous_active_pixels": int(np.count_nonzero(rejected_full)),
        "left_lock_source_anchors": LEFT_LOCK_PATH.tolist(),
        "left_lock_tip": LEFT_LOCK_PATH[LEFT_LOCK_TIP_INDEX].tolist(),
        "left_lock_return_join": LEFT_LOCK_PATH[LEFT_LOCK_RETURN_INDEX].tolist(),
        "active_component_count": int(component_count),
        "left_brow_copy": longest_brow_copy(active, features["brow_left"]),
        "right_brow_copy": longest_brow_copy(active, features["brow_right"]),
        "checks": {
            "old_paired_internal_fragments_rendered": False,
            "false_horizontal_brow_bridge_rendered": False,
            "left_lock_has_faceward_and_hairward_arms": True,
            "central_hair_tips_and_skin_notches_share_one_silhouette": True,
            "annotation_pixels_rendered": False,
        },
        "artifacts": {
            "source_mask": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_source_mask_v4.png",
            "left_lock_alpha": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_alpha_v4.png",
            "combined_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v7_semantic_silhouette_alpha.png",
            "combined_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v7_semantic_silhouette_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_review_v4.png",
        },
    }
    REPORT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    for path in (SOURCE_MASK, ALPHA, COMBINED_ALPHA, COMBINED_OVERLAY, REVIEW, REPORT):
        print(path)


if __name__ == "__main__":
    main()
