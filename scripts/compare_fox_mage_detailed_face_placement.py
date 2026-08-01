"""Audit detailed face-part placement against source feature anchors."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
SOURCE_IMAGE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
SOURCE_GUIDE = OUT / "step_01_face_analysis.json"
MANIFEST = OUT / "candidate_part_manifest.json"
ASSEMBLY = OUT / "step_03_assembled_candidate.png"
PREVIEW = OUT / "step_03d_detailed_face_placement.png"
REPORT = OUT / "step_03d_detailed_face_placement.json"


def box_from_points(points: list[list[float]], pad_x: int = 0, pad_y: int = 0) -> list[int]:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return [round(min(xs) - pad_x), round(min(ys) - pad_y), round(max(xs) + pad_x), round(max(ys) + pad_y)]


def union(boxes: list[list[int]]) -> list[int]:
    return [min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes)]


def center(box: list[int]) -> list[float]:
    return [round((box[0] + box[2]) / 2, 2), round((box[1] + box[3]) / 2, 2)]


def draw_box(draw: ImageDraw.ImageDraw, box: list[int], color: str, width: int = 1) -> None:
    draw.rectangle(tuple(box), outline=color, width=width)


def main() -> None:
    source = Image.open(SOURCE_IMAGE).convert("RGBA")
    assembly = Image.open(ASSEMBLY).convert("RGBA")
    guide = json.loads(SOURCE_GUIDE.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_id = {part["id"]: part for part in manifest["placements"]}

    def placed(part_id: str) -> list[int]:
        part = by_id[part_id]
        x, y = part["placed_top_left"]
        w, h = part["placed_size"]
        return [x, y, x + w, y + h]

    left_eye = guide["features"]["viewer_left"]
    right_eye = guide["features"]["viewer_right"]
    brow = guide["brow_landmarks"]
    desired = {
        "brow_left": box_from_points(brow[:3], 1, 2),
        "brow_right": box_from_points(brow[3:], 1, 2),
        "eye_core_left": [round(left_eye["bbox"][0]), round(left_eye["bbox"][1]), round(left_eye["bbox"][2]), round(left_eye["bbox"][3])],
        "eye_core_right": [round(right_eye["bbox"][0]), round(right_eye["bbox"][1]), round(right_eye["bbox"][2]), round(right_eye["bbox"][3])],
        "eye_top_left": [round(left_eye["bbox"][0] - 3), round(left_eye["bbox"][1] - 6), round(left_eye["bbox"][2] + 3), round(left_eye["bbox"][1] + 4)],
        "eye_top_right": [round(right_eye["bbox"][0] - 3), round(right_eye["bbox"][1] - 6), round(right_eye["bbox"][2] + 3), round(right_eye["bbox"][1] + 4)],
        "eye_bottom_left": [round(left_eye["bbox"][0] + 1), round(left_eye["bbox"][3] - 4), round(left_eye["bbox"][2] - 1), round(left_eye["bbox"][3] + 4)],
        "eye_bottom_right": [round(right_eye["bbox"][0] + 1), round(right_eye["bbox"][3] - 4), round(right_eye["bbox"][2] - 1), round(right_eye["bbox"][3] + 4)],
        "nose": [round(guide["nose_landmark"][0] - 3), round(guide["nose_landmark"][1] - 8), round(guide["nose_landmark"][0] + 3), round(guide["nose_landmark"][1] + 9)],
        "mouth": box_from_points(guide["mouth_landmarks"], 3, 3),
    }
    actual = {
        "brow_left": placed("face_brow_viewer_left"),
        "brow_right": placed("face_brow_viewer_right"),
        "eye_core_left": placed("face_eye_core_viewer_left"),
        "eye_core_right": placed("face_eye_core_viewer_right"),
        "eye_top_left": placed("face_eye_lid_top_viewer_left"),
        "eye_top_right": placed("face_eye_lid_top_viewer_right"),
        "eye_bottom_left": placed("face_eye_lid_bottom_viewer_left"),
        "eye_bottom_right": placed("face_eye_lid_bottom_viewer_right"),
        "nose": union([placed("face_nose_line"), placed("face_nose_highlight")]),
        "mouth": union([placed("face_mouth_upper"), placed("face_mouth_lower")]),
    }
    errors = {name: [round(actual[name][0] - desired[name][0], 2), round(actual[name][1] - desired[name][1], 2), round(actual[name][2] - desired[name][2], 2), round(actual[name][3] - desired[name][3], 2)] for name in desired}
    centers = {name: {"desired": center(desired[name]), "actual": center(actual[name]), "delta": [round(center(actual[name])[0] - center(desired[name])[0], 2), round(center(actual[name])[1] - center(desired[name])[1], 2)]} for name in desired}

    crop = (365, 240, 522, 343)
    x0, y0, x1, y1 = crop
    left = source.crop(crop)
    right = Image.new("RGBA", left.size, "#f8f5f0")
    right.alpha_composite(assembly.crop(crop))
    left_draw, right_draw = ImageDraw.Draw(left), ImageDraw.Draw(right)
    for name, box in desired.items():
        local = [box[0] - x0, box[1] - y0, box[2] - x0, box[3] - y0]
        draw_box(left_draw, local, "#38d7d4", 1)
        draw_box(right_draw, local, "#38d7d4", 1)
    for box in actual.values():
        local = [box[0] - x0, box[1] - y0, box[2] - x0, box[3] - y0]
        draw_box(right_draw, local, "#ff4fb1", 1)
    scale = 4
    left = left.resize((left.width * scale, left.height * scale), Image.Resampling.NEAREST)
    right = right.resize(left.size, Image.Resampling.NEAREST)
    board = Image.new("RGBA", (left.width * 2, left.height + 40), "#161b22")
    board.alpha_composite(left, (0, 40))
    board.alpha_composite(right, (left.width, 40))
    draw = ImageDraw.Draw(board)
    draw.text((10, 12), "SOURCE GUIDE (cyan)", fill="#e8edf2")
    draw.text((left.width + 10, 12), "ASSEMBLED PART BOUNDS (cyan guide / magenta actual)", fill="#e8edf2")
    board.save(PREVIEW)
    REPORT.write_text(json.dumps({
        "version": "fox_mage_detailed_face_placement_v1",
        "desired_boxes": desired,
        "actual_boxes": actual,
        "box_edge_deltas": errors,
        "center_deltas_px": centers,
        "preview": PREVIEW.relative_to(ROOT).as_posix(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"preview": str(PREVIEW), "center_deltas_px": centers}, ensure_ascii=False))


if __name__ == "__main__":
    main()
