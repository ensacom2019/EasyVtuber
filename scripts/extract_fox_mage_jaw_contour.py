"""Extract a review-only cheek and jaw contour from the fox-mage source.

Face landmarks restrict the search corridor.  The resulting path follows the
source skin boundary and is never used as final artwork or as a source crop.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
ANALYSIS = ROOT / "outputs/generated/fox_mage/reference_first_v1/step_01_face_analysis.json"
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
PREVIEW = OUT / "step_01b_source_jaw_contour.png"
REPORT = OUT / "step_01b_source_jaw_contour.json"


def smooth(values: list[int], radius: int = 3) -> list[int]:
    result = []
    for index in range(len(values)):
        start = max(0, index - radius)
        end = min(len(values), index + radius + 1)
        result.append(int(round(float(np.median(values[start:end])))))
    return result


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    analysis = json.loads(ANALYSIS.read_text(encoding="utf-8"))
    jaw = np.asarray(analysis["jaw_landmarks"], dtype=float)
    left_start, chin, right_start = jaw[0], jaw[2], jaw[4]
    x0 = int(left_start[0] - 22)
    x1 = int(right_start[0] + 22)
    y0 = int(min(left_start[1], right_start[1]) - 8)
    y1 = int(chin[1] + 2)

    b, g, r = (channel.astype(np.int16) for channel in cv2.split(source))
    # Use only the bright face base as the seed.  The darker brown/red range
    # also occurs in hair shadows and cannot be allowed to extend a cheek line.
    skin = (
        (r > 220) & (g > 175) & (b > 145)
        & (r > g + 8) & (r < g + 92)
        & (g >= b - 4) & (g < b + 72)
    ).astype(np.uint8)
    corridor = np.zeros_like(skin)
    corridor[y0:y1 + 1, x0:x1 + 1] = 1
    skin *= corridor
    skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    rows = list(range(int(round(left_start[1])), int(round(chin[1])) + 1, 2))
    left_expected = np.interp(
        rows,
        [left_start[1], jaw[1, 1], chin[1]],
        [left_start[0], jaw[1, 0], chin[0]],
    )
    right_expected = np.interp(
        rows,
        [right_start[1], jaw[3, 1], chin[1]],
        [right_start[0], jaw[3, 0], chin[0]],
    )
    left_raw: list[int] = []
    right_raw: list[int] = []
    for y, expected_left, expected_right in zip(rows, left_expected, right_expected):
        row = skin[y]
        # Find a skin seed near each detector-guided cheek boundary, then
        # expand only within its contiguous face-skin run.  Global row minima
        # are rejected because they often belong to neck or hair-adjacent skin.
        left_candidates = np.where(row[max(x0, int(expected_left) - 18):min(x1 + 1, int(expected_left) + 36)] > 0)[0]
        right_candidates = np.where(row[max(x0, int(expected_right) - 36):min(x1 + 1, int(expected_right) + 18)] > 0)[0]
        if len(left_candidates):
            seed = max(x0, int(expected_left) - 18) + int(left_candidates[0])
            while seed > x0 and row[seed - 1] > 0:
                seed -= 1
            left_raw.append(seed)
        else:
            left_raw.append(left_raw[-1] if left_raw else int(round(expected_left)))
        if len(right_candidates):
            seed = max(x0, int(expected_right) - 36) + int(right_candidates[-1])
            while seed < x1 and row[seed + 1] > 0:
                seed += 1
            right_raw.append(seed)
        else:
            right_raw.append(right_raw[-1] if right_raw else int(round(expected_right)))
    gray = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    # The skin boundary lands a few pixels inside the face.  Snap outward to
    # the strongest adjacent dark-to-light ink transition, not to a distant
    # hair shadow or neck shadow.
    left_ink: list[int] = []
    right_ink: list[int] = []
    for y, left_seed, right_seed in zip(rows, left_raw, right_raw):
        left_start = max(x0, left_seed - 16)
        left_end = min(x1 - 1, left_seed + 4)
        left_gradients = [int(gray[y, x + 1]) - int(gray[y, x]) for x in range(left_start, left_end)]
        left_ink.append(left_start + int(np.argmax(left_gradients)) if left_gradients else left_seed)
        right_start = max(x0, right_seed - 4)
        right_end = min(x1 - 1, right_seed + 16)
        right_gradients = [int(gray[y, x]) - int(gray[y, x + 1]) for x in range(right_start, right_end)]
        right_ink.append(right_start + int(np.argmax(right_gradients)) + 1 if right_gradients else right_seed)
    left = smooth(left_ink)
    right = smooth(right_ink)

    left_path = [[x, y] for x, y in zip(left, rows)]
    right_path = [[x, y] for x, y in zip(right, rows)]
    crop = source[y0 - 20:y1 + 20, x0 - 20:x1 + 20].copy()
    offset = np.array([x0 - 20, y0 - 20])
    for path in (left_path, right_path):
        points = np.asarray(path, dtype=np.int32) - offset
        cv2.polylines(crop, [points], False, (220, 218, 41), 2, cv2.LINE_AA)
    landmark_path = np.round(jaw - offset).astype(np.int32)
    cv2.polylines(crop, [landmark_path], False, (255, 164, 67), 1, cv2.LINE_AA)
    for point in landmark_path:
        cv2.circle(crop, tuple(point), 3, (255, 164, 67), -1, cv2.LINE_AA)
    enlarged = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    header = np.full((42, enlarged.shape[1], 3), 25, dtype=np.uint8)
    cv2.putText(header, "SOURCE CHEEK / JAW CONTOUR: skin boundary (cyan) | detector search points (orange)", (10, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (230, 235, 240), 1, cv2.LINE_AA)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(PREVIEW), np.vstack((header, enlarged)))
    REPORT.write_text(json.dumps({
        "version": "fox_mage_source_jaw_contour_v1",
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "role": "analysis_anchor_only_not_final_art",
        "skin_boundary_left": left_path,
        "skin_boundary_right": right_path,
        "detector_jaw_search_points": jaw.round(3).tolist(),
        "chin_anchor": [round(float(chin[0]), 3), round(float(chin[1]), 3)],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"preview": str(PREVIEW), "report": str(REPORT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
