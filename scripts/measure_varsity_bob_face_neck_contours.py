"""Measure the visible varsity_bob face and neck contours from source pixels."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
DETECTOR = ROOT / "outputs" / "generated" / "varsity_bob" / "anime_face_detector_raw_v1.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "face_neck_contour_measurement_v5.json"
ROI_X = (340, 525)
NECK_ROWS = (330, 335, 340, 345, 350, 355, 360, 365, 370)

# These points trace only actual cut boundaries. Tonal changes below the jaw
# and clavicle strokes are retained as paint references, never as contours.
FACE_CONTOUR = [
    [362.113, 229.629], [364, 232], [365, 235], [367, 240], [369, 245],
    [371, 250], [374, 255], [376, 260], [379, 265], [382, 270],
    [386, 275], [391, 280], [398, 285], [407, 290], [416, 295], [423, 299],
    [428, 302], [432, 304], [436, 302], [441, 300], [445, 297],
    [450, 294], [454, 291], [459, 287], [463, 284], [468, 279],
    [472, 275], [475, 271], [480.285, 263.796], [483, 257], [484, 250],
    [486, 245], [487, 240], [489, 235], [490, 230], [493, 222],
    [495.662, 214.222],
]
NECK_CONTOUR = [
    [403, 330], [398, 333], [395, 336], [393, 340], [394, 344],
    [394, 348], [394, 352], [395, 356], [396, 360], [400, 364],
    [405, 368], [410, 371], [416, 374], [424, 377], [432, 379],
    [440, 378], [449, 375], [457, 371], [463, 368], [467, 365],
    [470, 361], [472, 357], [473, 353], [473, 349], [474, 345],
    [474, 341], [472, 337], [470, 333], [468, 330],
]
HIDDEN_UNDER_HEAD_OVERLAP = {
    "left": [[406, 300], [405, 303], [405, 306], [404, 309], [403, 312], [402, 315], [401, 318], [402, 321], [402, 324], [403, 327], [403, 330]],
    "right": [[468, 330], [466, 327], [465, 324], [464, 321], [463, 318], [462, 315], [461, 312], [460, 309], [459, 306], [458, 302], [458, 299]],
}
PAINT_DETAIL_REFERENCE = {
    "edge_class": "paint_detail_not_cut_boundary",
    "neck_cast_shadow_lower_edge": [[406, 300], [412, 306], [419, 312], [426, 317], [432, 320], [439, 317], [447, 311], [453, 305], [458, 299]],
    "clavicle_left": [[397, 356], [403, 357], [410, 361], [416, 366], [422, 371]],
    "clavicle_right": [[467, 356], [461, 358], [454, 362], [447, 367], [441, 371]],
}
COLLAR_OCCLUSION = [[400, 364], [405, 368], [410, 371], [416, 374], [424, 377], [432, 379], [440, 378], [449, 375], [457, 371], [463, 368], [467, 365]]


def central_skin_run(mask: np.ndarray, y: int) -> tuple[int, int]:
    x0, x1 = ROI_X
    row = mask[y, x0:x1] > 0
    starts = np.flatnonzero(np.diff(np.r_[False, row, False].astype(np.int8)) == 1) + x0
    ends = np.flatnonzero(np.diff(np.r_[False, row, False].astype(np.int8)) == -1) + x0 - 1
    runs = [(int(start), int(end)) for start, end in zip(starts, ends) if start <= 432 <= end]
    if len(runs) != 1:
        raise RuntimeError(f"Expected one central skin run at y={y}, got {runs}")
    return runs[0]


def main() -> None:
    image = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(SOURCE)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    skin_mask = cv2.inRange(hsv, np.array([5, 35, 140], dtype=np.uint8), np.array([18, 140, 255], dtype=np.uint8))
    samples = [{"y": y, "left": left, "right": right} for y in NECK_ROWS for left, right in [central_skin_run(skin_mask, y)]]
    detector = json.loads(DETECTOR.read_text(encoding="utf-8"))
    raw_jaw = detector["raw_keypoints"][:5]
    payload = {
        "version": "varsity_bob_face_neck_contour_measurement_v5_left_cheek_inked_edge",
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "method": "source inked face and garment boundaries traced first; the viewer-left cheek follows the measured dark-to-skin edge instead of an interpolated skin-tone path; detector and HSV samples are cross-checks only; tonal shadow and clavicle strokes are paint references, never cut boundaries",
        "detector_jaw_anchors": raw_jaw,
        "skin_mask": {"hsv_lower": [5, 35, 140], "hsv_upper": [18, 140, 255], "central_neck_rows": samples},
        "recommended_face_contour": FACE_CONTOUR,
        "recommended_neck_contour": NECK_CONTOUR,
        "recommended_face_attachment": [[406, 300], [458, 299]],
        "recommended_hidden_under_head_overlap": HIDDEN_UNDER_HEAD_OVERLAP,
        "recommended_paint_detail_reference": PAINT_DETAIL_REFERENCE,
        "recommended_collar_occlusion": COLLAR_OCCLUSION,
        "recommended_neck_root": [432, 379],
        "review_status": "candidate_pending_visual_overlay_review",
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
