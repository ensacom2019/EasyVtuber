from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "outputs" / "generated" / "chisa" / "face_rig_generated" / "chisa_face_rig_atlas_v1_alpha.png"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa" / "face_rig_generated"
CELLS_DIR = OUT_DIR / "cells"
PREVIEW_DIR = OUT_DIR / "previews"
MANIFEST_PATH = OUT_DIR / "generated_face_source_manifest.json"
CONTACT_SHEET = PREVIEW_DIR / "chisa_generated_face_cells_contact_sheet.png"


SLOTS = (
    ("eye_neutral_viewer_left", 0, 0, "neutral viewer-left eye source"),
    ("eye_neutral_viewer_right", 1, 0, "neutral viewer-right eye source"),
    ("eye_closed_viewer_left", 2, 0, "closed viewer-left eyelid source"),
    ("eye_closed_viewer_right", 3, 0, "closed viewer-right eyelid source"),
    ("eye_smile_viewer_left", 0, 1, "smiling viewer-left eyelid guide"),
    ("eye_smile_viewer_right", 1, 1, "smiling viewer-right eyelid guide"),
    ("mouth_closed", 2, 1, "neutral closed mouth source"),
    ("mouth_A", 3, 1, "A viseme source"),
    ("mouth_I", 0, 2, "I viseme guide"),
    ("mouth_U", 1, 2, "U viseme guide"),
    ("mouth_E", 2, 2, "E viseme guide"),
    ("mouth_O", 3, 2, "O viseme guide"),
)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def alpha_stats(image: Image.Image) -> dict:
    alpha = np.array(image.getchannel("A"))
    visible = alpha > 8
    bbox = image.getchannel("A").getbbox()
    return {
        "size": list(image.size),
        "alpha_pixels": int(visible.sum()),
        "alpha_ratio": round(float(visible.mean()), 5),
        "bbox": list(bbox) if bbox else [0, 0, 0, 0],
        "corner_alpha_max": int(max(alpha[0, 0], alpha[0, -1], alpha[-1, 0], alpha[-1, -1])),
    }


def crop_cell(atlas: Image.Image, column: int, row: int) -> Image.Image:
    cell_width = atlas.width / 4
    cell_height = atlas.height / 3
    box = (
        round(column * cell_width),
        round(row * cell_height),
        round((column + 1) * cell_width),
        round((row + 1) * cell_height),
    )
    cell = atlas.crop(box).convert("RGBA")
    alpha_bbox = cell.getchannel("A").getbbox()
    if not alpha_bbox:
        return cell
    padding = max(4, round(min(cell.size) * 0.025))
    left = max(0, alpha_bbox[0] - padding)
    top = max(0, alpha_bbox[1] - padding)
    right = min(cell.width, alpha_bbox[2] + padding)
    bottom = min(cell.height, alpha_bbox[3] + padding)
    return cell.crop((left, top, right, bottom))


def load_font(size: int) -> ImageFont.ImageFont:
    for font_path in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/arial.ttf")):
        if font_path.exists():
            return ImageFont.truetype(str(font_path), size)
    return ImageFont.load_default()


def checker(size: tuple[int, int], tile: int = 16) -> Image.Image:
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], tile):
        for x in range(0, size[0], tile):
            value = 58 if ((x // tile) + (y // tile)) % 2 == 0 else 42
            draw.rectangle((x, y, x + tile, y + tile), fill=(value, value, value, 255))
    return image


def save_contact_sheet(cells: list[dict]) -> None:
    columns = 4
    tile_width = 300
    tile_height = 190
    rows = 3
    sheet = Image.new("RGBA", (columns * tile_width, rows * tile_height), (22, 24, 27, 255))
    draw = ImageDraw.Draw(sheet)
    font = load_font(16)
    small = load_font(12)

    for index, item in enumerate(cells):
        x = (index % columns) * tile_width
        y = (index // columns) * tile_height
        panel = checker((tile_width - 16, 122))
        source = Image.open(ROOT / item["file"]).convert("RGBA")
        fitted = ImageOps.contain(source, (tile_width - 42, 98), Image.Resampling.LANCZOS)
        panel.alpha_composite(fitted, ((panel.width - fitted.width) // 2, (panel.height - fitted.height) // 2))
        sheet.alpha_composite(panel, (x + 8, y + 8))
        draw.text((x + 10, y + 138), item["name"], fill=(242, 244, 246, 255), font=font)
        draw.text((x + 10, y + 162), item["purpose"], fill=(164, 174, 184, 255), font=small)

    CONTACT_SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(CONTACT_SHEET)


def import_atlas(input_path: Path) -> dict:
    if not input_path.exists():
        raise FileNotFoundError(input_path)
    atlas = Image.open(input_path).convert("RGBA")
    if atlas.width < 768 or atlas.height < 576:
        raise ValueError(f"Generated atlas is too small: {atlas.size}")

    if CELLS_DIR.exists():
        shutil.rmtree(CELLS_DIR)
    CELLS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    warnings: list[str] = []
    cells: list[dict] = []
    for name, column, row, purpose in SLOTS:
        cell = crop_cell(atlas, column, row)
        stats = alpha_stats(cell)
        if stats["alpha_pixels"] <= 0:
            errors.append(f"{name} is empty")
        if stats["alpha_ratio"] > 0.65:
            warnings.append(f"{name} covers most of its cell; inspect for leftover background")
        if stats["corner_alpha_max"] > 8:
            warnings.append(f"{name} touches a cropped corner")
        rel = Path("outputs") / "generated" / "chisa" / "face_rig_generated" / "cells" / f"{name}.png"
        path = ROOT / rel
        cell.save(path)
        cells.append(
            {
                "name": name,
                "grid": [column, row],
                "purpose": purpose,
                "file": str(rel).replace("\\", "/"),
                "stats": stats,
            }
        )

    manifest = {
        "version": "chisa_generated_face_source_v1",
        "active": not errors,
        "review_status": "auto_applied_candidate_pending_user_review" if not errors else "rejected_by_structural_validation",
        "source_type": "reference_guided_new_generation_not_legacy_crop",
        "source_atlas": str(input_path.relative_to(ROOT)).replace("\\", "/"),
        "layout": {"columns": 4, "rows": 3, "order": [item[0] for item in SLOTS]},
        "cells": cells,
        "validation": {"ok": not errors, "errors": errors, "warnings": warnings},
        "contact_sheet": str(CONTACT_SHEET.relative_to(ROOT)).replace("\\", "/"),
    }
    write_json(MANIFEST_PATH, manifest)
    save_contact_sheet(cells)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()
    manifest = import_atlas(args.input.resolve())
    print(json.dumps({"ok": manifest["validation"]["ok"], "active": manifest["active"], "manifest": str(MANIFEST_PATH), "cells": len(manifest["cells"]), "warnings": manifest["validation"]["warnings"]}, ensure_ascii=False, indent=2))
    return 0 if manifest["validation"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
