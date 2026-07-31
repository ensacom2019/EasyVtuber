"""Assemble newly generated fox-mage candidate parts for review only.

The script never extracts source pixels. It crops transparent padding from
newly generated candidate assets, places them by the reviewed stage-2 contract,
and writes contact/comparison previews plus a placement manifest.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
ALPHA = OUT / "step_02_candidates/alpha"


PART_SPECS = [
    ("tail", "025_tail.png", (536, 902, 868, 1438), 25),
    # The body carries the neck. Its visible neck begins at y=373 at the
    # previous placement, while the locked jaw ends at y=361, so lift it 11 px
    # to create a small hidden overlap rather than a transparent seam.
    ("body_full_attached_neck", "020_body_full_attached_neck.png", (93, 291, 796, 1734), 30),
    ("hair_back", "010_hair_back_v6.png", (221, 106, 667, 491), 40),
    # Face scale and position are derived from the source eye span (76 px)
    # and chin anchor (y=361), not from the generated part's outer bounds.
    ("ear_viewer_left", "015_016_ears_pair_atlas.png", (295, 48, 439, 226), 35, "left"),
    ("ear_viewer_right", "015_016_ears_pair_atlas.png", (450, 48, 594, 226), 36, "right"),
    ("head_face_base", "030_head_face_base_no_ears_v11.png", (309, 136, 579, 406), 50),
    ("hair_crown", "075_hair_crown_v13.png", (286, 88, 603, 299), 85),
    ("hair_front_fringe", "080_hair_front_fringe_v6.png", (330, 104, 560, 286), 90),
]

PART_RIG_METADATA = {
    "ear_viewer_left": {
        "parent_deformer": "Head",
        "pivot_policy": "independent_ear_root_viewer_left",
        "contains_non_human_ear": True,
    },
    "ear_viewer_right": {
        "parent_deformer": "Head",
        "pivot_policy": "independent_ear_root_viewer_right",
        "contains_non_human_ear": True,
    },
    "head_face_base": {
        "parent_deformer": "Head",
        "pivot_policy": "reviewed_head_center",
        "contains_non_human_ear": False,
    },
}


def crop_visible(path: Path, half: str | None = None) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    if half == "left":
        image = image.crop((0, 0, image.width // 2, image.height))
    elif half == "right":
        image = image.crop((image.width // 2, 0, image.width, image.height))
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError(f"No visible pixels in {path}")
    return image.crop(bbox)


def fit_to_box(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[Image.Image, tuple[int, int]]:
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    scale = min(width / image.width, height / image.height)
    resized = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
    x = x0 + (width - resized.width) // 2
    y = y0 + (height - resized.height) // 2
    return resized, (x, y)


def contact_sheet(parts: list[tuple[str, Image.Image]]) -> Image.Image:
    cell_w, cell_h = 240, 270
    columns = 4
    rows = (len(parts) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * cell_w, rows * cell_h + 42), "#161b22")
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 13), "STEP 02 / GENERATED CANDIDATE PARTS - SOURCE PIXELS NOT USED", fill="#e8edf2")
    for index, (part_id, image) in enumerate(parts):
        x = (index % columns) * cell_w
        y = 42 + (index // columns) * cell_h
        preview = image.copy()
        preview.thumbnail((cell_w - 24, cell_h - 48), Image.Resampling.LANCZOS)
        checker = Image.new("RGBA", (cell_w - 12, cell_h - 30), "#252c35")
        sheet.alpha_composite(checker, (x + 6, y + 22))
        sheet.alpha_composite(preview, (x + (cell_w - preview.width) // 2, y + 32 + (cell_h - 62 - preview.height) // 2))
        draw.text((x + 10, y + 5), part_id, fill="#d8e0e7")
    return sheet


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    source = Image.open(SOURCE).convert("RGBA")
    canvas = Image.new("RGBA", source.size, (0, 0, 0, 0))
    placements = []
    contact_parts = []

    for spec in sorted(PART_SPECS, key=lambda item: item[3]):
        part_id, filename, target, z_order, *optional_half = spec
        part = crop_visible(ALPHA / filename, optional_half[0] if optional_half else None)
        contact_parts.append((part_id, part))
        placed, xy = fit_to_box(part, target)
        canvas.alpha_composite(placed, xy)
        placements.append({
            "id": part_id,
            "file": (ALPHA / filename).relative_to(ROOT).as_posix(),
            "source_references": [
                "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png",
                "outputs/generated/fox_mage/source/fox_mage_setting_sheet.png",
            ],
            "material_origin": "reference_guided_new_generation",
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
            "occluded_region_policy": "newly_drawn_or_generated",
            "target_box": list(target),
            "placed_top_left": list(xy),
            "placed_size": [placed.width, placed.height],
            "z_order": z_order,
            "review_state": "candidate_review",
            **PART_RIG_METADATA.get(part_id, {
                "parent_deformer": "Head" if part_id.startswith("hair_") else "Body",
                "pivot_policy": "reviewed_part_anchor",
                "contains_non_human_ear": False,
            }),
        })

    canvas.save(OUT / "step_03_assembled_candidate.png")
    contact_sheet(contact_parts).save(OUT / "step_02_candidate_review.png")

    scale = 0.42
    left = source.resize((round(source.width * scale), round(source.height * scale)), Image.Resampling.LANCZOS)
    right = canvas.resize(left.size, Image.Resampling.LANCZOS)
    comparison = Image.new("RGBA", (left.width * 2, left.height + 34), "#161b22")
    comparison.alpha_composite(left, (0, 34))
    comparison.alpha_composite(right, (left.width, 34))
    draw = ImageDraw.Draw(comparison)
    draw.text((12, 10), "SOURCE REFERENCE", fill="#f1f4f6")
    draw.text((left.width + 12, 10), "STEP 03 / GENERATED PART ASSEMBLY", fill="#f1f4f6")
    comparison.save(OUT / "step_03_source_comparison.png")

    manifest = {
        "version": "fox_mage_reference_first_v1",
        "character": "fox_mage",
        "assembly_status": "pending_stage_03_validation",
        "accepted_final_live2d_parts": False,
        "reason": "Geometry, provenance, and visible-continuity validation must pass before promotion.",
        "rejected_candidate_sets": [
            "independent_hair_v1: side locks became long and merged with head mass",
            "independent_hair_v2: side slots still contained head-scale hair mass",
            "hair_atlas_v3: coherent palette but front/side ownership and head-scale match still fail",
            "body_v7_v8_v11: neck continuity improved but the generated outfit drifted from the locked source silhouette",
            "head_face_v9: fringe occluded the facial features and produced invalid multi-face detection",
        ],
        "placements": placements,
        "previews": {
            "stage_02_candidate_review": (OUT / "step_02_candidate_review.png").relative_to(ROOT).as_posix(),
            "stage_03_assembled_candidate": (OUT / "step_03_assembled_candidate.png").relative_to(ROOT).as_posix(),
            "stage_03_source_comparison": (OUT / "step_03_source_comparison.png").relative_to(ROOT).as_posix(),
        },
    }
    (OUT / "candidate_part_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    preview_dir = ROOT / "outputs/live2d/fox_mage_reference_first_v1_preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    html = """<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><title>Fox Mage Reference-First Preview</title><style>body{margin:0;background:#10151b;color:#e9eef2;font:15px system-ui;padding:20px}h1{margin:0 0 6px}p{color:#aab7c2}.status{color:#f0c674}main{display:grid;gap:20px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}section{background:#171d24;padding:12px;border:1px solid #2c3742}img{width:100%;height:auto;background:#252c35;display:block}small{color:#83d6c8}</style><h1>Fox Mage: Reference-First Assembly</h1><p class=\"status\">Stage 3 requires geometry, provenance, and visible-continuity validation before promotion.</p><main><section><h2>1. Face Analysis</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_01_face_analysis.png\"></section><section><h2>2. Part Contract</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02_part_contract.png\"></section><section><h2>2. Generated Candidates</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02_candidate_review.png\"></section><section><h2>3. Source Comparison</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_03_source_comparison.png\"></section></main>"""
    (preview_dir / "index.html").write_text(html, encoding="utf-8")
    print(json.dumps({"assembly": str(OUT / "step_03_assembled_candidate.png"), "comparison": str(OUT / "step_03_source_comparison.png"), "preview": str(preview_dir / "index.html")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
