"""Split generated detailed face atlases into rig-ready cells.

Each input is newly generated, against the fox-mage guide. This script only
isolates cells from those generated atlases; it never reads source-art pixels.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
ALPHA = OUT / "step_02_candidates/alpha"

SPECS = (
    ("face_eye_core_viewer_left_v1", "050_eye_core_atlas_v1.png", (80, 430, 380, 650)),
    ("face_eye_core_viewer_right_v1", "050_eye_core_atlas_v1.png", (500, 430, 800, 650)),
    ("face_eye_lid_top_viewer_left_v1", "051_eye_border_atlas_v1.png", (30, 280, 540, 540)),
    ("face_eye_lid_top_viewer_right_v1", "051_eye_border_atlas_v1.png", (710, 280, 1220, 540)),
    ("face_eye_lid_bottom_viewer_left_v1", "051_eye_border_atlas_v1.png", (90, 780, 520, 930)),
    ("face_eye_lid_bottom_viewer_right_v1", "051_eye_border_atlas_v1.png", (740, 780, 1170, 930)),
    ("face_brow_viewer_left_v3", "052_face_detail_atlas_v3.png", (120, 330, 420, 460)),
    ("face_brow_viewer_right_v3", "052_face_detail_atlas_v3.png", (600, 330, 900, 460)),
    ("face_nose_line_v1", "052_face_detail_atlas_v3.png", (250, 730, 330, 850)),
    ("face_nose_highlight_v1", "052_face_detail_atlas_v3.png", (690, 720, 780, 850)),
    ("face_mouth_upper_v1", "052_face_detail_atlas_v3.png", (150, 1110, 420, 1220)),
    ("face_mouth_lower_v1", "052_face_detail_atlas_v3.png", (620, 1110, 850, 1220)),
)
PADDING = 5


def isolate(atlas_name: str, window: tuple[int, int, int, int]) -> Image.Image:
    image = Image.open(ALPHA / atlas_name).convert("RGBA")
    cell = image.crop(window)
    bbox = cell.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError(f"No generated pixels in {atlas_name} at {window}")
    x0, y0, x1, y1 = bbox
    return cell.crop((max(0, x0 - PADDING), max(0, y0 - PADDING), min(cell.width, x1 + PADDING), min(cell.height, y1 + PADDING)))


def write_contact_sheet(parts: list[tuple[str, Image.Image]]) -> None:
    cell_w, cell_h, columns = 250, 190, 3
    rows = (len(parts) + columns - 1) // columns
    sheet = Image.new("RGBA", (cell_w * columns, 42 + rows * cell_h), "#161b22")
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 12), "STEP 02C / DETAILED GENERATED FACE RIG PARTS - NOT SOURCE CROPS", fill="#e8edf2")
    for index, (name, image) in enumerate(parts):
        x = (index % columns) * cell_w
        y = 42 + (index // columns) * cell_h
        preview = image.copy()
        preview.thumbnail((cell_w - 20, cell_h - 50), Image.Resampling.LANCZOS)
        sheet.alpha_composite(Image.new("RGBA", (cell_w - 12, cell_h - 24), "#27313b"), (x + 6, y + 20))
        sheet.alpha_composite(preview, (x + (cell_w - preview.width) // 2, y + 27 + (cell_h - 57 - preview.height) // 2))
        draw.text((x + 8, y + 4), name.removesuffix("_v1").removesuffix("_v3"), fill="#d8e0e7")
    sheet.save(OUT / "step_02c_detailed_face_parts.png")


def main() -> None:
    parts: list[tuple[str, Image.Image]] = []
    manifest = []
    for name, atlas, window in SPECS:
        image = isolate(atlas, window)
        destination = ALPHA / f"{name}.png"
        image.save(destination)
        parts.append((name, image))
        manifest.append({
            "id": name.removesuffix("_v1").removesuffix("_v3"),
            "file": destination.relative_to(ROOT).as_posix(),
            "generated_atlas": (ALPHA / atlas).relative_to(ROOT).as_posix(),
            "cell_window": list(window),
            "material_origin": "generated_feature_atlas_cell_isolation",
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
        })
    write_contact_sheet(parts)
    (OUT / "detailed_face_generated_atlas_manifest.json").write_text(json.dumps({
        "version": "fox_mage_detailed_face_atlases_v1",
        "role": "new_generation_split_into_rig_ready_face_parts",
        "source_pixel_reuse": False,
        "parts": manifest,
        "preview": (OUT / "step_02c_detailed_face_parts.png").relative_to(ROOT).as_posix(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"parts": len(parts), "preview": str(OUT / "step_02c_detailed_face_parts.png")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
