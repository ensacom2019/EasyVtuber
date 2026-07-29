from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

from chisa_model_rules import EYE_SIDES, MOUTH_LAYERS, eye_layer


ROOT = Path(__file__).resolve().parents[1]
CUBISM_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
MANIFEST_PATH = CUBISM_DIR / "cubism_layer_manifest.json"
RUNTIME_DIR = ROOT / "tools" / "anime25d_runtime"
OUT_DIR = ROOT / "outputs" / "live2d" / "chisa_anime25d_preview"
PSD_PATH = OUT_DIR / "sample.psd"
ADAPTER_MANIFEST_PATH = OUT_DIR / "anime25d_adapter_manifest.json"
README_PATH = OUT_DIR / "README_CHISA_ANIME25D_PREVIEW.md"
PARTS_DIR = OUT_DIR / "parts_full_canvas"
PREVIEW_DIR = OUT_DIR / "previews"
VALIDATION_PATH = OUT_DIR / "anime25d_validation_report.json"
REPORT_PATH = OUT_DIR / "ANIME25D_VALIDATION_REPORT.md"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_layer_images(manifest: dict) -> dict[str, Image.Image]:
    images: dict[str, Image.Image] = {}
    for layer in manifest["layers"]:
        path = CUBISM_DIR / layer["full_canvas_png"]
        images[layer["name"]] = Image.open(path).convert("RGBA")
    return images


def alpha_bbox(image: Image.Image) -> list[int] | None:
    bbox = image.getchannel("A").getbbox()
    if not bbox:
        return None
    return [int(v) for v in bbox]


def alpha_pixels(image: Image.Image) -> int:
    return int(np.count_nonzero(np.array(image.getchannel("A")) > 8))


def merge_layers(images: dict[str, Image.Image], names: list[str], size: tuple[int, int]) -> Image.Image:
    merged = Image.new("RGBA", size, (0, 0, 0, 0))
    for name in names:
        image = images.get(name)
        if image:
            merged.alpha_composite(image)
    return merged


def image_from_mask(source: Image.Image, mask: np.ndarray, fill: tuple[int, int, int] | None = None) -> Image.Image:
    arr = np.array(source)
    out = np.zeros_like(arr)
    if fill is None:
        out[:, :, :3] = arr[:, :, :3]
    else:
        out[:, :, 0] = fill[0]
        out[:, :, 1] = fill[1]
        out[:, :, 2] = fill[2]
    out[:, :, 3] = np.where(mask, arr[:, :, 3], 0).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def anime25d_face_guide(images: dict[str, Image.Image]) -> dict[str, list[int]]:
    face_bbox = alpha_bbox(images["head_face_base"])
    if not face_bbox:
        raise ValueError("head_face_base bbox is required for Anime2.5D face placement")

    def required_bbox(name: str) -> list[int]:
        bbox = alpha_bbox(images[name])
        if not bbox:
            raise ValueError(f"{name} bbox is required for Anime2.5D face placement")
        return bbox

    def required_union(names: list[str], label: str) -> list[int]:
        boxes = [alpha_bbox(images[name]) for name in names if name in images]
        boxes = [box for box in boxes if box]
        if not boxes:
            raise ValueError(f"{label} bbox is required for Anime2.5D face placement")
        return [
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        ]

    return {
        "face": face_bbox,
        "eye_left": required_union([eye_layer("viewer_left", "sclera"), eye_layer("viewer_left", "upper_lash"), eye_layer("viewer_left", "lower_lash")], "viewer-left eye"),
        "eye_right": required_union([eye_layer("viewer_right", "sclera"), eye_layer("viewer_right", "upper_lash"), eye_layer("viewer_right", "lower_lash")], "viewer-right eye"),
        "brow_left": required_bbox("face_brow_viewer_left"),
        "brow_right": required_bbox("face_brow_viewer_right"),
        "nose": required_bbox("face_nose"),
        "mouth": required_union(list(MOUTH_LAYERS), "mouth"),
    }


def draw_eye_close_fit(canvas: tuple[int, int], guide: dict[str, list[int]], color: tuple[int, int, int]) -> Image.Image:
    image = Image.new("RGBA", canvas, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for key in ["eye_left", "eye_right"]:
        x0, y0, x1, y1 = guide[key]
        pad_x = max(2, round((x1 - x0) * 0.08))
        width = max(2, round((y1 - y0) * 0.18))
        cy = round((y0 + y1) / 2)
        draw.arc(
            [x0 + pad_x, cy - (y1 - y0), x1 - pad_x, cy + (y1 - y0)],
            185,
            355,
            fill=(*color, 235),
            width=width,
        )
    return image


def draw_mouth_fit(canvas: tuple[int, int], guide: dict[str, list[int]], color: tuple[int, int, int]) -> tuple[Image.Image, Image.Image]:
    x0, y0, x1, y1 = guide["mouth"]
    close_img = Image.new("RGBA", canvas, (0, 0, 0, 0))
    open_img = Image.new("RGBA", canvas, (0, 0, 0, 0))
    close_draw = ImageDraw.Draw(close_img)
    open_draw = ImageDraw.Draw(open_img)
    width = max(2, round((y1 - y0) * 0.22))
    close_draw.arc([x0, y0 - (y1 - y0), x1, y1], 20, 160, fill=(*color, 235), width=width)
    open_draw.ellipse([x0, y0, x1, y1], fill=(max(color[0] - 35, 0), max(color[1] - 35, 0), max(color[2] - 35, 0), 235))
    open_draw.arc([x0, y0, x1, y1], 15, 165, fill=(*color, 245), width=1)
    return open_img, close_img


def median_color(image: Image.Image, mask: np.ndarray, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    arr = np.array(image)
    valid = mask & (arr[:, :, 3] > 8)
    if not np.any(valid):
        return fallback
    rgb = arr[:, :, :3][valid]
    return tuple(int(v) for v in np.median(rgb, axis=0))


def write_runtime_files() -> None:
    if not RUNTIME_DIR.exists():
        raise FileNotFoundError(
            f"Missing Anime2.5DRig runtime at {RUNTIME_DIR}. "
            "Populate it from https://github.com/852wa/Anime2.5DRig first."
        )
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in ["index.html", "eye_close.psd", "mouth_close.psd"]:
        shutil.copy2(RUNTIME_DIR / name, OUT_DIR / name)
    for name in ["README.Anime2.5DRig.md", "LICENSE.Anime2.5DRig"]:
        src = RUNTIME_DIR / name
        if src.exists():
            shutil.copy2(src, OUT_DIR / name)
    lib_out = OUT_DIR / "lib"
    if lib_out.exists():
        shutil.rmtree(lib_out)
    shutil.copytree(RUNTIME_DIR / "lib", lib_out)


def reset_generated_dirs() -> None:
    for folder in [PARTS_DIR, PREVIEW_DIR]:
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)


def split_eye_image(source: Image.Image) -> dict[str, Image.Image]:
    arr = np.array(source)
    rgb = arr[:, :, :3].astype(np.int16)
    alpha = arr[:, :, 3] > 8
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    sat = rgb.max(axis=2) - rgb.min(axis=2)

    lash_mask = alpha & (lum < 58)
    iris_mask = alpha & ~lash_mask & ((sat > 48) | ((rgb[:, :, 0] > rgb[:, :, 1] + 18) & (rgb[:, :, 0] > rgb[:, :, 2] + 18))) & (lum < 185)
    white_mask = alpha & ~iris_mask & ~lash_mask
    white_fill = median_color(source, white_mask & (lum > 150), (238, 226, 225))
    return {
        "eyewhite": image_from_mask(source, alpha, white_fill),
        "irides": image_from_mask(source, iris_mask),
        "eyelash": image_from_mask(source, lash_mask),
        "eye_close": image_from_mask(source, lash_mask),
    }


def merge_named_parts(parts: list[Image.Image], canvas: tuple[int, int]) -> Image.Image:
    merged = Image.new("RGBA", canvas, (0, 0, 0, 0))
    for part in parts:
        merged.alpha_composite(part)
    return merged


def extract_eye_layers(images: dict[str, Image.Image], canvas: tuple[int, int], guide: dict[str, list[int]]) -> list[dict]:
    groups = {
        "eyewhite": [eye_layer(side, component) for side in EYE_SIDES for component in ("sclera", "shadow")],
        "irides": [eye_layer(side, component) for side in EYE_SIDES for component in ("iris", "pupil", "highlight")],
        "eyelash": [eye_layer(side, component) for side in EYE_SIDES for component in ("upper_lash", "lower_lash")],
        "eye_close": [eye_layer(side, "eyelid") for side in EYE_SIDES],
    }
    specs = {
        "eyewhite": "detailed sclera and source shading",
        "irides": "separated iris, pupil, and highlight",
        "eyelash": "separated upper and lower lash contours",
        "eye_close": "dedicated closed-eye contours",
    }
    out = []
    for name, source_names in groups.items():
        image = merge_layers(images, source_names, canvas)
        bbox = alpha_bbox(image)
        if bbox:
            out.append(
                {
                    "anime25d_name": name,
                    "source_layers": source_names,
                    "purpose": specs[name],
                    "method": "detailed_cubism_face_rig_adapter",
                    "image": image,
                    "bbox": bbox,
                }
            )
    return out


def extract_mouth_layers(images: dict[str, Image.Image], canvas: tuple[int, int], guide: dict[str, list[int]]) -> list[dict]:
    close_names = [
        "face_mouth_upper_lip",
        "face_mouth_lower_lip",
        "face_mouth_corner_left",
        "face_mouth_corner_right",
    ]
    open_names = ["face_mouth_cavity", "face_mouth_teeth", "face_mouth_tongue", *close_names]
    mouth_close = merge_layers(images, close_names, canvas)
    bbox = alpha_bbox(mouth_close)
    if not bbox:
        return []
    mouth_open = merge_layers(images, open_names, canvas)
    open_bbox = alpha_bbox(mouth_open) or guide["mouth"]
    close_bbox = bbox
    return [
        {
            "anime25d_name": "mouth_open",
            "source_layers": open_names,
            "purpose": "detailed cavity, teeth, tongue, and lip open-mouth expression",
            "method": "detailed_cubism_face_rig_adapter",
            "image": mouth_open,
            "bbox": open_bbox,
        },
        {
            "anime25d_name": "mouth_close",
            "source_layers": close_names,
            "purpose": "reviewed source-position separated closed lips",
            "method": "detailed_cubism_face_rig_adapter",
            "image": mouth_close,
            "bbox": close_bbox,
        },
    ]


def extract_brow_layers(images: dict[str, Image.Image], canvas: tuple[int, int]) -> dict | None:
    parts = []
    for source_name in ["face_brow_viewer_left", "face_brow_viewer_right"]:
        if source_name in images:
            parts.append(images[source_name])
    if not parts:
        return None
    image = merge_named_parts(parts, canvas)
    bbox = alpha_bbox(image)
    if not bbox:
        return None
    return {
        "anime25d_name": "eyebrow",
        "source_layers": ["face_brow_viewer_left", "face_brow_viewer_right"],
        "purpose": "brows preserving reviewed source size and position",
        "method": "source_layer_position_preserved",
        "image": image,
        "bbox": bbox,
    }


def extract_nose_layer(images: dict[str, Image.Image]) -> dict | None:
    if "face_nose" not in images:
        return None
    image = images["face_nose"]
    bbox = alpha_bbox(image)
    if not bbox:
        return None
    return {
        "anime25d_name": "nose",
        "source_layers": ["face_nose"],
        "purpose": "nose preserving reviewed source size and position",
        "method": "source_layer_position_preserved",
        "image": image,
        "bbox": bbox,
    }


def layer_from_sources(
    images: dict[str, Image.Image],
    canvas: tuple[int, int],
    anime25d_name: str,
    source_layers: list[str],
    purpose: str,
    method: str = "source_layer",
) -> dict | None:
    image = merge_layers(images, source_layers, canvas)
    bbox = alpha_bbox(image)
    if not bbox:
        return None
    return {
        "anime25d_name": anime25d_name,
        "source_layers": source_layers,
        "purpose": purpose,
        "method": method,
        "image": image,
        "bbox": bbox,
    }


def create_compat_layers(images: dict[str, Image.Image], canvas: tuple[int, int]) -> list[dict]:
    guide = anime25d_face_guide(images)
    base_mapping = [
        {
            "anime25d_name": "back hair",
            "source_layers": ["hair_back"],
            "purpose": "back hair with Anime2.5DRig strand physics",
        },
        {
            "anime25d_name": "topwear",
            "source_layers": ["body_merged"],
            "purpose": "merged body and neck; Anime2.5DRig handles it as upper body",
        },
        {
            "anime25d_name": "face",
            "source_layers": ["head_face_base"],
            "purpose": "face anchor layer",
        },
        {
            "anime25d_name": "front hair",
            "source_layers": ["hair_front"],
            "purpose": "front hair with Anime2.5DRig strand physics",
        },
        {
            "anime25d_name": "headwear",
            "source_layers": ["accessory_hair_ribbon"],
            "purpose": "hair ribbon follows head motion",
        },
        {
            "anime25d_name": "topwear_1",
            "source_layers": ["accessory_necktie"],
            "purpose": "necktie follows body motion as an extra topwear layer",
        },
    ]
    by_name = {}
    for item in base_mapping:
        layer = layer_from_sources(images, canvas, item["anime25d_name"], item["source_layers"], item["purpose"])
        if layer:
            by_name[layer["anime25d_name"]] = layer
    for layer in extract_eye_layers(images, canvas, guide):
        # Multiple eye_close components share one Anime2.5DRig base name, so merge them into a single full-canvas layer.
        if layer["anime25d_name"] == "eye_close" and "eye_close" in by_name:
            by_name["eye_close"]["image"].alpha_composite(layer["image"])
            by_name["eye_close"]["bbox"] = alpha_bbox(by_name["eye_close"]["image"]) or by_name["eye_close"]["bbox"]
        else:
            by_name[layer["anime25d_name"]] = layer
    brow = extract_brow_layers(images, canvas)
    if brow:
        by_name["eyebrow"] = brow
    nose = extract_nose_layer(images)
    if nose:
        by_name["nose"] = nose
    for layer in extract_mouth_layers(images, canvas, guide):
        by_name[layer["anime25d_name"]] = layer

    order = [
        "back hair",
        "topwear",
        "topwear_1",
        "face",
        "eyewhite",
        "irides",
        "eyelash",
        "eye_close",
        "eyebrow",
        "nose",
        "mouth_open",
        "mouth_close",
        "front hair",
        "headwear",
    ]
    return [by_name[name] for name in order if name in by_name]


def create_psd(layers: list[dict], canvas: tuple[int, int]) -> None:
    psd = PSDImage.new("RGBA", canvas, (0, 0, 0, 0))
    for layer in layers:
        psd_layer = PixelLayer.frompil(layer["image"], psd, layer["anime25d_name"], top=0, left=0)
        psd.append(psd_layer)
    psd.save(PSD_PATH)


def save_part_pngs(layers: list[dict]) -> None:
    for index, layer in enumerate(layers, start=1):
        safe_name = layer["anime25d_name"].replace(" ", "_")
        rel = Path("parts_full_canvas") / f"{index:03d}_{safe_name}.png"
        layer["full_canvas_png"] = str(rel).replace("\\", "/")
        layer["image"].save(OUT_DIR / rel)


def composite_layers(layers: list[dict], canvas: tuple[int, int], neutral: bool = False) -> Image.Image:
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    for layer in layers:
        if neutral and layer["anime25d_name"] in {"eye_close", "mouth_open"}:
            continue
        out.alpha_composite(layer["image"])
    return out


def source_composite(source_manifest: dict) -> Image.Image:
    canvas = tuple(source_manifest["canvas"])
    out = Image.new("RGBA", canvas, (0, 0, 0, 0))
    for layer in source_manifest["layers"]:
        if float(layer.get("default_opacity", 1)) <= 0:
            continue
        out.alpha_composite(Image.open(CUBISM_DIR / layer["full_canvas_png"]).convert("RGBA"))
    return out


def checker(size: tuple[int, int]) -> Image.Image:
    w, h = size
    tile = 24
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            v = 232 if ((x // tile) + (y // tile)) % 2 == 0 else 198
            arr[y, x] = [v, v, v, 255]
    return Image.fromarray(arr, "RGBA")


def composite_on_checker(image: Image.Image) -> Image.Image:
    bg = checker(image.size)
    bg.alpha_composite(image)
    return bg


def foreground_metrics(reference: Image.Image, candidate: Image.Image) -> dict:
    ref = np.array(reference.convert("RGBA")).astype(np.int16)
    cand = np.array(candidate.convert("RGBA")).astype(np.int16)
    ref_fg = ref[:, :, 3] > 8
    cand_fg = cand[:, :, 3] > 8
    union = ref_fg | cand_fg
    inter = ref_fg & cand_fg
    if not np.any(union):
        return {"foreground_mae_similarity": 0, "alpha_iou": 0, "alpha_recall": 0, "foreground_pixels": 0}
    mae = float(np.mean(np.abs(ref[:, :, :3][union] - cand[:, :, :3][union])))
    return {
        "foreground_mae_similarity": round(max(0.0, 1.0 - mae / 255.0), 4),
        "alpha_iou": round(float(np.count_nonzero(inter) / max(1, np.count_nonzero(union))), 4),
        "alpha_recall": round(float(np.count_nonzero(inter) / max(1, np.count_nonzero(ref_fg))), 4),
        "foreground_pixels": int(np.count_nonzero(union)),
    }


def save_comparison_preview(reference: Image.Image, candidate: Image.Image) -> str:
    ref = composite_on_checker(reference)
    cand = composite_on_checker(candidate)
    diff_arr = np.array(Image.new("RGBA", reference.size, (0, 0, 0, 255)))
    r = np.array(reference.convert("RGBA")).astype(np.int16)
    c = np.array(candidate.convert("RGBA")).astype(np.int16)
    d = np.clip(np.abs(r[:, :, :3] - c[:, :, :3]).mean(axis=2) * 2.4, 0, 255).astype(np.uint8)
    diff_arr[:, :, 0] = d
    diff_arr[:, :, 1] = 24
    diff_arr[:, :, 2] = 80
    diff = Image.fromarray(diff_arr, "RGBA")
    scale = 0.32
    panels = [img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS) for img in [ref, cand, diff]]
    w = sum(p.width for p in panels)
    h = max(p.height for p in panels) + 28
    sheet = Image.new("RGBA", (w, h), (18, 18, 20, 255))
    draw = ImageDraw.Draw(sheet)
    x = 0
    for title, panel in zip(["source composite", "anime25d parts", "visual diff"], panels):
        sheet.alpha_composite(panel, (x, 28))
        draw.text((x + 8, 8), title, fill=(235, 235, 235, 255))
        x += panel.width
    path = PREVIEW_DIR / "anime25d_composite_comparison.png"
    sheet.save(path)
    return str(path.relative_to(OUT_DIR)).replace("\\", "/")


def save_contact_sheet(layers: list[dict]) -> str:
    cells = []
    for layer in layers:
        bbox = layer["bbox"]
        crop = layer["image"].crop(tuple(bbox))
        crop = composite_on_checker(crop)
        crop.thumbnail((180, 140), Image.Resampling.LANCZOS)
        cell = Image.new("RGBA", (220, 180), (24, 24, 28, 255))
        draw = ImageDraw.Draw(cell)
        cell.alpha_composite(crop, ((220 - crop.width) // 2, 28 + (120 - crop.height) // 2))
        draw.text((8, 8), layer["anime25d_name"], fill=(245, 245, 245, 255))
        draw.text((8, 154), f"{alpha_pixels(layer['image'])} px", fill=(170, 180, 190, 255))
        cells.append(cell)
    cols = 4
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * 220, rows * 180), (14, 14, 16, 255))
    for i, cell in enumerate(cells):
        sheet.alpha_composite(cell, ((i % cols) * 220, (i // cols) * 180))
    path = PREVIEW_DIR / "anime25d_parts_contact_sheet.png"
    sheet.save(path)
    return str(path.relative_to(OUT_DIR)).replace("\\", "/")


def write_validation_outputs(source_manifest: dict, layers: list[dict], canvas: tuple[int, int]) -> None:
    reference = source_composite(source_manifest)
    candidate = composite_layers(layers, canvas, neutral=True)
    candidate_path = PREVIEW_DIR / "anime25d_composite_transparent.png"
    checker_path = PREVIEW_DIR / "anime25d_composite_checker.png"
    candidate.save(candidate_path)
    composite_on_checker(candidate).save(checker_path)
    comparison = save_comparison_preview(reference, candidate)
    contact_sheet = save_contact_sheet(layers)
    required = [
        "back hair",
        "topwear",
        "face",
        "front hair",
        "eyebrow",
        "eyewhite",
        "irides",
        "eyelash",
        "eye_close",
        "nose",
        "mouth_open",
        "mouth_close",
    ]
    present = {layer["anime25d_name"] for layer in layers}
    report = {
        "version": "chisa_anime25d_validation_v2_source_position_preserved",
        "required_parts": required,
        "present_parts": [name for name in required if name in present],
        "missing_parts": [name for name in required if name not in present],
        "metrics": foreground_metrics(reference, candidate),
        "previews": {
            "parts_contact_sheet": contact_sheet,
            "composite_transparent": str(candidate_path.relative_to(OUT_DIR)).replace("\\", "/"),
            "composite_checker": str(checker_path.relative_to(OUT_DIR)).replace("\\", "/"),
            "composite_comparison": comparison,
        },
        "layers": [
            {
                "anime25d_name": layer["anime25d_name"],
                "source_layers": layer["source_layers"],
                "method": layer.get("method", "source_layer"),
                "bbox": layer["bbox"],
                "alpha_pixels": alpha_pixels(layer["image"]),
                "full_canvas_png": layer.get("full_canvas_png"),
                "purpose": layer["purpose"],
            }
            for layer in layers
        ],
        "notes": [
            "Face feature size and position are preserved from the reviewed Cubism package.",
            "Only synthetic eye-close and mouth-open expression guides are drawn inside the reviewed feature boxes.",
        ],
    }
    write_json(VALIDATION_PATH, report)
    REPORT_PATH.write_text(validation_markdown(report), encoding="utf-8")


def validation_markdown(report: dict) -> str:
    missing = ", ".join(report["missing_parts"]) if report["missing_parts"] else "none"
    lines = [
        "# Anime2.5DRig Validation Report",
        "",
        f"- Present required parts: {len(report['present_parts'])}/{len(report['required_parts'])}",
        f"- Missing required parts: {missing}",
        f"- Foreground MAE similarity: {report['metrics']['foreground_mae_similarity']}",
        f"- Alpha IoU: {report['metrics']['alpha_iou']}",
        f"- Alpha recall: {report['metrics']['alpha_recall']}",
        "",
        "## Previews",
        "",
    ]
    for key, value in report["previews"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Layers", ""])
    for layer in report["layers"]:
        lines.append(
            f"- `{layer['anime25d_name']}` from {', '.join(layer['source_layers'])}: "
            f"{layer['method']}, bbox={layer['bbox']}, alpha={layer['alpha_pixels']}"
        )
    lines.extend(["", "## Notes", ""])
    for note in report["notes"]:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def write_adapter_manifest(source_manifest: dict, layers: list[dict]) -> None:
    write_json(
        ADAPTER_MANIFEST_PATH,
        {
            "version": "chisa_anime25d_adapter_v2_source_position_preserved",
            "runtime_source": "https://github.com/852wa/Anime2.5DRig",
            "output": {
                "folder": str(OUT_DIR.relative_to(ROOT)).replace("\\", "/"),
                "html": "index.html",
                "psd": "sample.psd",
            },
            "source_manifest": str(MANIFEST_PATH.relative_to(ROOT)).replace("\\", "/"),
            "canvas": source_manifest["canvas"],
            "limitations": [
                "This is an Anime2.5DRig browser preview, not a Cubism .moc3 export.",
                "Face feature layers preserve reviewed source size and position; runtime compatibility does not override placement.",
                "The current Chisa eye layer is separated into eyewhite, irides, eyelash, and eye_close with deterministic color masks.",
            ],
            "validation": {
                "json": str(VALIDATION_PATH.relative_to(OUT_DIR)).replace("\\", "/"),
                "markdown": str(REPORT_PATH.relative_to(OUT_DIR)).replace("\\", "/"),
            },
            "layers": [
                {
                    "anime25d_name": layer["anime25d_name"],
                    "source_layers": layer["source_layers"],
                    "purpose": layer["purpose"],
                    "method": layer.get("method", "source_layer"),
                    "bbox": layer["bbox"],
                    "alpha_pixels": alpha_pixels(layer["image"]),
                    "full_canvas_png": layer.get("full_canvas_png"),
                }
                for layer in layers
            ],
        },
    )


def readme_text() -> str:
    return """# Chisa Anime2.5DRig Preview

This folder adapts the current Chisa Cubism import package to the Anime2.5DRig browser runtime.

## How To Run

From this folder:

```bash
python -m http.server 8025 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8025/` and click `sample.psd 불러오기`.

## Included Files

- `index.html`: Anime2.5DRig browser runtime.
- `sample.psd`: generated compatibility PSD from `outputs/live2d/chisa_cubism_import/layers_full_canvas`.
- `anime25d_adapter_manifest.json`: mapping from Chisa layer names to Anime2.5DRig layer names.
- `parts_full_canvas/`: extracted full-canvas Anime2.5DRig target parts.
- `previews/anime25d_parts_contact_sheet.png`: contact sheet for extracted parts.
- `previews/anime25d_composite_comparison.png`: source/composite/diff comparison.
- `anime25d_validation_report.json`, `ANIME25D_VALIDATION_REPORT.md`: required-part and foreground validation output.
- `eye_close.psd`, `mouth_close.psd`: Anime2.5DRig generic close-diff sources.
- `lib/`: Anime2.5DRig runtime scripts.

## Important Limits

This is a fast browser motion preview. It does not export Cubism `.moc3`, `.model3.json`, ArtMeshes, deformers, or physics JSON.

The current Chisa face features preserve the reviewed Cubism package size and position. Only the missing closed-eye and open-mouth expression states are synthesized inside those reviewed boxes.
"""


def main() -> None:
    manifest = read_json(MANIFEST_PATH)
    canvas = tuple(manifest["canvas"])
    images = load_layer_images(manifest)
    write_runtime_files()
    reset_generated_dirs()
    layers = create_compat_layers(images, canvas)
    save_part_pngs(layers)
    create_psd(layers, canvas)
    write_adapter_manifest(manifest, layers)
    write_validation_outputs(manifest, layers, canvas)
    README_PATH.write_text(readme_text(), encoding="utf-8")
    print(
        json.dumps(
            {
                "out": str(OUT_DIR),
                "html": str(OUT_DIR / "index.html"),
                "psd": str(PSD_PATH),
                "layers": len(layers),
                "validation": str(VALIDATION_PATH),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
