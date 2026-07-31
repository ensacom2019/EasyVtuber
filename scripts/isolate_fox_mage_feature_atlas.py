"""Isolate riggable face parts from the generated fox-mage feature atlas.

The atlas itself is newly generated reference-guided art.  These crops only
separate atlas cells, not pixels from the character source image.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
ALPHA = OUT / "step_02_candidates/alpha"
ATLAS = ALPHA / "040_face_features_atlas_v2.png"

# Coordinates are atlas-cell search windows, deliberately generous around one
# generated feature.  Final bounds are derived from the alpha channel.
CELL_WINDOWS = {
    "face_brow_viewer_left_v2": (70, 260, 420, 410),
    "face_brow_viewer_right_v2": (610, 260, 970, 410),
    "face_eye_viewer_left_v2": (50, 610, 420, 870),
    "face_eye_viewer_right_v2": (620, 610, 990, 870),
}
V1_DETAIL_PARTS = {
    "face_nose_v1": ALPHA / "face_nose_v1.png",
    "face_mouth_v1": ALPHA / "face_mouth_v1.png",
}
PADDING = 5


def crop_to_visible(image: Image.Image, name: str) -> Image.Image:
    window = CELL_WINDOWS[name]
    cell = image.crop(window)
    visible = cell.getchannel("A").getbbox()
    if visible is None:
        raise RuntimeError(f"No generated feature pixels found in {name} window {window}")
    x0, y0, x1, y1 = visible
    x0, y0 = max(0, x0 - PADDING), max(0, y0 - PADDING)
    x1, y1 = min(cell.width, x1 + PADDING), min(cell.height, y1 + PADDING)
    return cell.crop((x0, y0, x1, y1))


def write_contact_sheet(parts: list[tuple[str, Image.Image]]) -> None:
    cell_w, cell_h, columns = 260, 210, 3
    rows = (len(parts) + columns - 1) // columns
    sheet = Image.new("RGBA", (cell_w * columns, 42 + cell_h * rows), "#161b22")
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 13), "STEP 02B / GENERATED FACE ATLAS CELLS - NOT SOURCE CROPS", fill="#e8edf2")
    for index, (name, part) in enumerate(parts):
        x = (index % columns) * cell_w
        y = 42 + (index // columns) * cell_h
        preview = part.copy()
        preview.thumbnail((cell_w - 24, cell_h - 55), Image.Resampling.LANCZOS)
        sheet.alpha_composite(Image.new("RGBA", (cell_w - 12, cell_h - 25), "#27313b"), (x + 6, y + 20))
        sheet.alpha_composite(preview, (x + (cell_w - preview.width) // 2, y + 28 + (cell_h - 58 - preview.height) // 2))
        draw.text((x + 10, y + 4), name.replace("_v1", ""), fill="#d8e0e7")
    sheet.save(OUT / "step_02b_isolated_face_features.png")


def main() -> None:
    atlas = Image.open(ATLAS).convert("RGBA")
    output_parts: list[tuple[str, Image.Image]] = []
    manifest_parts = []
    for name in CELL_WINDOWS:
        part = crop_to_visible(atlas, name)
        destination = ALPHA / f"{name}.png"
        part.save(destination)
        output_parts.append((name, part))
        manifest_parts.append({
            "id": name.removesuffix("_v2"),
            "file": destination.relative_to(ROOT).as_posix(),
            "material_origin": "generated_feature_atlas_cell_isolation",
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
            "atlas": ATLAS.relative_to(ROOT).as_posix(),
            "cell_window": list(CELL_WINDOWS[name]),
            "visible_size": [part.width, part.height],
        })
    # The first generated atlas produced the more reference-sized nose and
    # mouth.  They remain separate generated cells, not source extraction.
    for name, path in V1_DETAIL_PARTS.items():
        part = Image.open(path).convert("RGBA")
        output_parts.append((name, part))
        manifest_parts.append({
            "id": name.removesuffix("_v1"),
            "file": path.relative_to(ROOT).as_posix(),
            "material_origin": "generated_feature_atlas_cell_isolation",
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
            "atlas": (ALPHA / "040_face_features_atlas_v1.png").relative_to(ROOT).as_posix(),
            "visible_size": [part.width, part.height],
        })
    write_contact_sheet(output_parts)
    (OUT / "face_feature_generated_atlas_manifest.json").write_text(
        json.dumps({
            "version": "fox_mage_generated_face_atlas_v1",
            "role": "newly_generated_feature_atlas_split_into_rig_parts",
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
            "parts": manifest_parts,
            "preview": (OUT / "step_02b_isolated_face_features.png").relative_to(ROOT).as_posix(),
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"parts": len(output_parts), "preview": str(OUT / "step_02b_isolated_face_features.png")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
