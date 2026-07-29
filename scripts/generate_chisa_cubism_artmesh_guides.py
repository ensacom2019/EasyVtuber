from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from chisa_model_rules import ARTMESH_STYLES, LAYER_DEFORMERS, RIG_RULES_VERSION


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
MANIFEST_PATH = PACKAGE_DIR / "cubism_layer_manifest.json"
GUIDE_JSON = PACKAGE_DIR / "artmesh_setup_guide.json"
GUIDE_CSV = PACKAGE_DIR / "cubism_artmesh_boxes.csv"
GUIDE_MD = PACKAGE_DIR / "ARTMESH_SETUP_GUIDE.md"
PREVIEW_PATH = PACKAGE_DIR / "previews" / "chisa_artmesh_boxes_preview.png"


STYLE = {
    name: {
        **style,
        "deformer": LAYER_DEFORMERS[name],
        "parameters": style["direct_parameters"],
    }
    for name, style in ARTMESH_STYLES.items()
}


COLORS = [
    (255, 76, 76),
    (255, 156, 56),
    (250, 214, 72),
    (94, 210, 98),
    (66, 190, 220),
    (86, 138, 255),
    (180, 104, 255),
    (255, 110, 190),
]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def clamp_box(box: list[int], canvas: list[int]) -> list[int]:
    width, height = canvas
    left, top, right, bottom = box
    return [max(0, left), max(0, top), min(width, right), min(height, bottom)]


def expand_box(bbox: list[int], canvas: list[int], padding: int, min_size: list[int] | None = None) -> list[int]:
    left, top, right, bottom = bbox
    cx = (left + right) / 2
    cy = (top + bottom) / 2
    width = (right - left) + padding * 2
    height = (bottom - top) + padding * 2
    if min_size:
        width = max(width, min_size[0])
        height = max(height, min_size[1])
    expanded = [
        round(cx - width / 2),
        round(cy - height / 2),
        round(cx + width / 2),
        round(cy + height / 2),
    ]
    return clamp_box(expanded, canvas)


def guide_items(manifest: dict) -> list[dict]:
    items = []
    for layer in manifest["layers"]:
        style = STYLE.get(
            layer["name"],
            {
                "padding": 12,
                "density": "medium",
                "deformer": "",
                "parameters": [],
                "inherited_parameters": [],
                "notes": "",
            },
        )
        mesh_box = expand_box(layer["placed_bbox"], manifest["canvas"], style["padding"], style.get("min_size"))
        item = {
            "order": layer["order"],
            "name": layer["name"],
            "artmesh_id": layer["artmesh_id"],
            "source_layer": layer["full_canvas_png"],
            "visible_bbox": layer["placed_bbox"],
            "recommended_artmesh_box": mesh_box,
            "pivot_canvas": layer["pivot_canvas"],
            "mesh_density": style["density"],
            "parent_deformer": style["deformer"],
            "first_pass_parameters": style["parameters"],
            "inherited_parameters": style["inherited_parameters"],
            "notes": style["notes"],
        }
        items.append(item)
    return items


def write_csv(items: list[dict]) -> None:
    with GUIDE_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "order",
                "name",
                "artmesh_id",
                "parent_deformer",
                "mesh_density",
                "visible_bbox",
                "recommended_artmesh_box",
                "pivot_canvas",
                "first_pass_parameters",
                "inherited_parameters",
                "notes",
            ],
        )
        writer.writeheader()
        for item in items:
            row = dict(item)
            row["visible_bbox"] = json.dumps(row["visible_bbox"])
            row["recommended_artmesh_box"] = json.dumps(row["recommended_artmesh_box"])
            row["pivot_canvas"] = json.dumps(row["pivot_canvas"])
            row["first_pass_parameters"] = ";".join(row["first_pass_parameters"])
            row["inherited_parameters"] = ";".join(row["inherited_parameters"])
            writer.writerow({field: row[field] for field in writer.fieldnames})


def load_font(size: int) -> ImageFont.ImageFont:
    for font_path in (
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ):
        path = Path(font_path)
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def draw_preview(items: list[dict], manifest: dict) -> None:
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    base_path = PACKAGE_DIR / manifest["previews"]["composite_checker"]
    image = Image.open(base_path).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(18)
    small_font = load_font(14)

    for index, item in enumerate(items):
        color = COLORS[index % len(COLORS)]
        visible = item["visible_bbox"]
        mesh = item["recommended_artmesh_box"]
        pivot = item["pivot_canvas"]
        draw.rectangle(mesh, outline=color + (255,), width=3)
        draw.rectangle(visible, outline=color + (130,), width=1)
        px, py = round(pivot[0]), round(pivot[1])
        draw.line((px - 8, py, px + 8, py), fill=color + (255,), width=2)
        draw.line((px, py - 8, px, py + 8), fill=color + (255,), width=2)

        label = f"{item['order']:02d} {item['name']}"
        tx = mesh[0]
        ty = max(0, mesh[1] - 22)
        text_box = draw.textbbox((tx, ty), label, font=small_font)
        draw.rectangle((text_box[0] - 3, text_box[1] - 2, text_box[2] + 3, text_box[3] + 2), fill=(0, 0, 0, 150))
        draw.text((tx, ty), label, fill=color + (255,), font=small_font)

    legend_x, legend_y = 18, 18
    draw.rectangle((legend_x - 8, legend_y - 8, 468, 124), fill=(0, 0, 0, 150))
    draw.text((legend_x, legend_y), "ArtMesh setup guide", fill=(255, 255, 255, 255), font=font)
    draw.text((legend_x, legend_y + 30), "Thick box: recommended ArtMesh area", fill=(255, 255, 255, 230), font=small_font)
    draw.text((legend_x, legend_y + 52), "Thin box: visible alpha bbox", fill=(255, 255, 255, 230), font=small_font)
    draw.text((legend_x, legend_y + 74), "Cross: pivot from layer manifest", fill=(255, 255, 255, 230), font=small_font)

    Image.alpha_composite(image, overlay).save(PREVIEW_PATH)


def write_markdown(items: list[dict]) -> None:
    lines = [
        "# Chisa ArtMesh Setup Guide",
        "",
        "Use this after importing `chisa_cubism_import.psd` into Cubism. The visible bbox is the actual alpha area; the recommended ArtMesh box is intentionally larger where motion or selection needs room.",
        "",
        f"Preview: `previews/{PREVIEW_PATH.name}`",
        "",
        "Direct parameters are keyed on the listed deformer or ArtMesh. Inherited parameters come from parent deformers and must not be duplicated as whole-layer drift.",
        "",
        "| Order | Layer | ArtMesh | Deformer | Mesh | ArtMesh Box | Direct | Inherited |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for item in items:
        lines.append(
            "| {order} | `{name}` | `{artmesh}` | `{deformer}` | {density} | `{box}` | `{params}` | `{inherited}` |".format(
                order=item["order"],
                name=item["name"],
                artmesh=item["artmesh_id"],
                deformer=item["parent_deformer"],
                density=item["mesh_density"],
                box=item["recommended_artmesh_box"],
                params=", ".join(item["first_pass_parameters"]),
                inherited=", ".join(item["inherited_parameters"]),
            )
        )
    lines.extend(
        [
            "",
            "## Notes",
            "",
        ]
    )
    for item in items:
        lines.append(f"- `{item['name']}`: {item['notes']}")
    GUIDE_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    manifest = read_json(MANIFEST_PATH)
    items = guide_items(manifest)
    guide = {
        "version": "chisa_cubism_artmesh_setup_guide_v2",
        "rig_rules_version": RIG_RULES_VERSION,
        "source_manifest": "cubism_layer_manifest.json",
        "canvas": manifest["canvas"],
        "preview": f"previews/{PREVIEW_PATH.name}",
        "items": items,
    }
    GUIDE_JSON.write_text(json.dumps(guide, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(items)
    write_markdown(items)
    draw_preview(items, manifest)
    print(json.dumps({"items": len(items), "guide": str(GUIDE_JSON), "preview": str(PREVIEW_PATH)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
