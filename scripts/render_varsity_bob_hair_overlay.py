"""Render front, side, and back hair guides in separate non-overlapping panels."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "varsity_bob" / "varsity_bob_source_v1.png"
MEASUREMENT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v24.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_panels_v4.png"
CROP = (280, 40, 560, 320)
SCALE = 2


def local(points: list[list[float]], x0: int, y0: int) -> np.ndarray:
    return np.array([[round(x - x0), round(y - y0)] for x, y in points], dtype=np.int32)


def draw_path(image: np.ndarray, points: list[list[float]], x0: int, y0: int, colour: tuple[int, int, int], dashed: bool = False) -> None:
    pts = local(points, x0, y0)
    if dashed:
        for index in range(len(pts) - 1):
            if index % 2 == 0:
                cv2.line(image, tuple(pts[index]), tuple(pts[index + 1]), colour, 1, cv2.LINE_AA)
    else:
        cv2.polylines(image, [pts], False, colour, 1, cv2.LINE_AA)


def panel_header(image: np.ndarray, title: str) -> np.ndarray:
    enlarged = cv2.resize(image, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    header = np.full((32, enlarged.shape[1], 3), 24, dtype=np.uint8)
    cv2.putText(header, title, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (232, 232, 232), 1, cv2.LINE_AA)
    return np.vstack([header, enlarged])


def main() -> None:
    source = cv2.imread(str(SOURCE), cv2.IMREAD_COLOR)
    if source is None:
        raise FileNotFoundError(SOURCE)
    data = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    x0, y0, x1, y1 = CROP
    base = source[y0:y1, x0:x1]

    front_panel = base.copy()
    front = data["hair_front"]
    for path in front["root_rays"]:
        draw_path(front_panel, path, x0, y0, (220, 224, 76))
    for path in front["bang_tip_sections"]:
        draw_path(front_panel, path, x0, y0, (220, 224, 76))
    cv2.circle(front_panel, (front["parting_root"][0] - x0, front["parting_root"][1] - y0), 3, (220, 224, 76), 1, cv2.LINE_AA)

    side_panel = base.copy()
    side_colours = [(82, 225, 235), (96, 230, 156)]
    for colour, key in zip(side_colours, ("hair_side_left", "hair_side_right")):
        side = data[key]
        draw_path(side_panel, side["parting_to_outer"], x0, y0, colour)
        draw_path(side_panel, side["outer_edge"], x0, y0, colour)
        draw_path(side_panel, side["lower_inner_boundary"], x0, y0, colour)
        draw_path(side_panel, side["visible_crown_split"], x0, y0, (232, 232, 232))
        pivot = side["pivot_candidate"]
        cv2.circle(side_panel, (pivot[0] - x0, pivot[1] - y0), 3, colour, 1, cv2.LINE_AA)

    back_panel = base.copy()
    back = data["hair_back"]
    draw_path(back_panel, back["outer_left"], x0, y0, (255, 110, 154))
    draw_path(back_panel, back["outer_right"], x0, y0, (255, 110, 154))
    draw_path(back_panel, back["nape_left"], x0, y0, (255, 110, 154))
    draw_path(back_panel, back["nape_right"], x0, y0, (255, 110, 154))
    for path in back["separate_wisp_candidates"]:
        draw_path(back_panel, path, x0, y0, (255, 196, 68), True)

    panels = [
        panel_header(front_panel, "FRONT: parting, roots, bang tips"),
        panel_header(side_panel, "SIDE: full non-bang mass split at parting"),
        panel_header(back_panel, "BACK: bob mass, nape, wisps"),
    ]
    separator = np.full((panels[0].shape[0], 6, 3), 24, dtype=np.uint8)
    output = np.hstack([panels[0], separator, panels[1], separator, panels[2]])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUTPUT), output)
    print(OUTPUT)


if __name__ == "__main__":
    main()
