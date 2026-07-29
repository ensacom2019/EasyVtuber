from __future__ import annotations

import json
import shutil
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageOps
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

from chisa_model_rules import (
    CANVAS,
    FACE_RIG_BOXES,
    FACE_RIG_SUBPIXEL_OFFSETS,
    FACE_VISEME_BOXES,
    FACE_RIG_VERSION,
    FACE_TEST_MOTION_KEYS,
    HEAD_TEST_MOTION_KEYS,
    IDLE_MOTION_KEYS,
    LEGACY_FACE_SOURCE_LAYERS,
    LAYER_Z,
    PACKAGE_LAYERS,
    PLACEMENT_LAYER_Z,
    REQUIRED_LAYERS,
    RIG_RULES_VERSION,
    face_rig_spec_payload,
    hierarchy_markdown_lines,
    parameter_plan as active_parameter_plan,
    rig_rules_payload,
    validate_rules,
)
from face_rig_parts import build_detailed_face_layers, save_contact_sheet
from generate_chisa_cubism_artmesh_guides import main as generate_artmesh_guides
from generate_chisa_cubism_parameter_guides import main as generate_parameter_guides
from generate_chisa_motion_previews import main as generate_motion_previews
from generate_chisa_rig_preview import main as generate_rig_preview
from generate_chisa_face_position_comparison import main as generate_face_position_comparison
from build_chisa_anime25d_preview import main as generate_anime25d_preview


ROOT = Path(__file__).resolve().parents[1]
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
USER_LOCK_PATH = GPT_DIR / "USER_LOCKED_PLACEMENT.json"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
OUT_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
FULL_DIR = OUT_DIR / "layers_full_canvas"
CROP_DIR = OUT_DIR / "layers_cropped"
PREVIEW_DIR = OUT_DIR / "previews"
MOTION_DIR = OUT_DIR / "motions"
PSD_PATH = OUT_DIR / "chisa_cubism_import.psd"
LAYER_ORDER_CSV = OUT_DIR / "cubism_layer_order.csv"
RIG_RULES_JSON = OUT_DIR / "rig_rules.json"
RIG_RULES_MD = OUT_DIR / "RIG_RULES.md"
FACE_RIG_SPEC_JSON = OUT_DIR / "face_rig_spec.json"
FACE_RIG_CONTACT_SHEET = PREVIEW_DIR / "chisa_detailed_face_parts_contact_sheet.png"
GENERATED_FACE_DIR = ROOT / "outputs" / "generated" / "chisa" / "face_rig_generated"
GENERATED_FACE_MANIFEST = GENERATED_FACE_DIR / "generated_face_source_manifest.json"
GENERATED_HAIR_MANIFEST = ROOT / "outputs" / "generated" / "chisa" / "hair_transition_generated" / "generated_front_hair_manifest.json"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def apply_user_locks(placement: dict) -> dict:
    if not USER_LOCK_PATH.exists():
        return placement
    lock = read_json(USER_LOCK_PATH)
    rejected = set(lock.get("rules", {}).get("rejected_active_layers", []))
    locked_layers = lock.get("locked_layers", {})
    placement_names = {layer["name"] for layer in placement["layers"]}
    allowed_lock_fields = {"left", "top", "scale", "anchor_source"}
    unknown_lock_layers = set(locked_layers) - placement_names
    if unknown_lock_layers:
        raise ValueError(f"Lock file references unknown active layers: {sorted(unknown_lock_layers)}")
    layers = []
    for layer in placement["layers"]:
        if layer["name"] in rejected:
            continue
        if layer["name"] in locked_layers:
            layer_lock = locked_layers[layer["name"]]
            unknown_fields = set(layer_lock) - allowed_lock_fields
            if unknown_fields:
                raise ValueError(f"{layer['name']} lock has unsupported fields: {sorted(unknown_fields)}")
            transform = {key: layer_lock[key] for key in ("left", "top", "scale") if key in layer_lock}
            layer = {**layer, **transform, "anchor_source": layer_lock.get("anchor_source")}
        layers.append(layer)
    return {
        **placement,
        "version": f"{placement['version']}+{lock['version']}",
        "user_locked_placement": str(USER_LOCK_PATH.relative_to(ROOT)).replace("\\", "/"),
        "layers": layers,
    }


def normalize_placement(placement: dict) -> dict:
    if tuple(placement.get("canvas", [])) != CANVAS:
        raise ValueError(f"Placement canvas must be {list(CANVAS)}.")
    names = [layer.get("name") for layer in placement.get("layers", [])]
    if len(names) != len(set(names)):
        raise ValueError("Placement layer names must be unique.")
    missing = sorted(set(REQUIRED_LAYERS) - set(names))
    extra = sorted(set(names) - set(REQUIRED_LAYERS))
    if missing or extra:
        raise ValueError(f"Placement layers differ from active rules; missing={missing}, extra={extra}")

    normalized_layers = []
    for layer in placement["layers"]:
        for field in ("file", "left", "top", "scale", "source_bbox"):
            if field not in layer:
                raise ValueError(f"{layer['name']} is missing placement field {field}.")
        if float(layer["scale"]) <= 0:
            raise ValueError(f"{layer['name']} scale must be positive.")
        source_path = GPT_DIR / layer["file"]
        if not source_path.exists():
            raise FileNotFoundError(f"Missing source layer for {layer['name']}: {source_path}")
        normalized_layers.append({**layer, "z": PLACEMENT_LAYER_Z[layer["name"]]})
    return {**placement, "layers": normalized_layers}


def bbox_from_alpha(image: Image.Image) -> list[int]:
    alpha = np.array(image.getchannel("A"))
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def sanitize_transparent_rgb(image: Image.Image, threshold: int = 8) -> Image.Image:
    rgba = np.asarray(image.convert("RGBA")).copy()
    rgba[rgba[..., 3] <= threshold] = 0
    return Image.fromarray(rgba, "RGBA")


def checker(size: tuple[int, int]) -> Image.Image:
    w, h = size
    tile = 32
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            bg[y, x] = (238, 238, 238) if ((x // tile) + (y // tile)) % 2 == 0 else (210, 210, 210)
    return Image.fromarray(bg, "RGB").convert("RGBA")


def placed_layer(layer: dict) -> Image.Image:
    src = sanitize_transparent_rgb(Image.open(GPT_DIR / layer["file"]).convert("RGBA"))
    scale = float(layer["scale"])
    size = (max(1, round(src.width * scale)), max(1, round(src.height * scale)))
    resized = src.resize(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    canvas.alpha_composite(resized, (round(layer["left"]), round(layer["top"])))
    return sanitize_transparent_rgb(canvas)


def place_generated_cell(
    path: Path,
    box: list[int],
    offset: list[float] | tuple[float, float] = (0.0, 0.0),
    *,
    stretch: bool = False,
) -> Image.Image:
    source = sanitize_transparent_rgb(Image.open(path).convert("RGBA"))
    alpha_bbox = source.getchannel("A").getbbox()
    if not alpha_bbox:
        raise ValueError(f"Generated face cell has no visible pixels: {path}")
    source = source.crop(alpha_bbox)
    target_size = (max(1, box[2] - box[0]), max(1, box[3] - box[1]))
    fitted = (
        source.resize(target_size, Image.Resampling.LANCZOS)
        if stretch
        else ImageOps.contain(source, target_size, Image.Resampling.LANCZOS)
    )
    canvas = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    left = round((box[0] + box[2] - fitted.width) / 2)
    top = round((box[1] + box[3] - fitted.height) / 2)
    offset_x, offset_y = (float(offset[0]), float(offset[1]))
    if offset_x == 0 and offset_y == 0:
        canvas.alpha_composite(fitted, (left, top))
    else:
        pad = 2
        expanded = Image.new("RGBA", (fitted.width + pad * 2, fitted.height + pad * 2), (0, 0, 0, 0))
        expanded.alpha_composite(fitted, (pad, pad))
        shifted = expanded.transform(
            expanded.size,
            Image.Transform.AFFINE,
            (1, 0, -offset_x, 0, 1, -offset_y),
            resample=Image.Resampling.BICUBIC,
        )
        canvas.alpha_composite(shifted, (left - pad, top - pad))
    return sanitize_transparent_rgb(canvas)


def load_generated_face_sources() -> dict | None:
    if not GENERATED_FACE_MANIFEST.exists():
        return None
    manifest = read_json(GENERATED_FACE_MANIFEST)
    if not manifest.get("active") or not manifest.get("validation", {}).get("ok"):
        return None

    cells = {item["name"]: ROOT / item["file"] for item in manifest.get("cells", [])}
    required = {
        "eye_neutral_viewer_left",
        "eye_neutral_viewer_right",
        "eye_closed_viewer_left",
        "eye_closed_viewer_right",
        "eye_smile_viewer_left",
        "eye_smile_viewer_right",
        "mouth_closed",
        "mouth_A",
        "mouth_I",
        "mouth_U",
        "mouth_E",
        "mouth_O",
    }
    missing = sorted(name for name in required if name not in cells or not cells[name].exists())
    if missing:
        raise FileNotFoundError(f"Generated face manifest is active but cells are missing: {missing}")

    source_layers = {
        "face_eye_viewer_left": place_generated_cell(cells["eye_neutral_viewer_left"], FACE_RIG_BOXES["eye_viewer_left"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_left"]),
        "face_eye_viewer_right": place_generated_cell(cells["eye_neutral_viewer_right"], FACE_RIG_BOXES["eye_viewer_right"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_right"]),
        "face_mouth": place_generated_cell(cells["mouth_closed"], FACE_RIG_BOXES["mouth_closed"], FACE_RIG_SUBPIXEL_OFFSETS["mouth_closed"]),
    }
    closed_eye_sources = {
        "viewer_left": place_generated_cell(cells["eye_closed_viewer_left"], FACE_RIG_BOXES["eye_viewer_left"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_left"]),
        "viewer_right": place_generated_cell(cells["eye_closed_viewer_right"], FACE_RIG_BOXES["eye_viewer_right"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_right"]),
    }
    smile_eye_sources = {
        "viewer_left": place_generated_cell(cells["eye_smile_viewer_left"], FACE_RIG_BOXES["eye_viewer_left"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_left"]),
        "viewer_right": place_generated_cell(cells["eye_smile_viewer_right"], FACE_RIG_BOXES["eye_viewer_right"], FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_right"]),
    }
    mouth_open_source = place_generated_cell(
        cells["mouth_A"],
        FACE_RIG_BOXES["mouth_open"],
        FACE_RIG_SUBPIXEL_OFFSETS["mouth_open"],
        stretch=True,
    )
    viseme_sources = {
        parameter_id: place_generated_cell(
            cells[f"mouth_{parameter_id[-1]}"],
            FACE_VISEME_BOXES[parameter_id],
            stretch=True,
        )
        for parameter_id in FACE_VISEME_BOXES
    }

    cell_by_layer = {}
    for side in ("viewer_left", "viewer_right"):
        neutral_cell = f"eye_neutral_{side}"
        prefix = f"face_eye_{side}_"
        for component in ("sclera", "shadow", "iris", "pupil", "highlight", "lower_lash", "upper_lash"):
            cell_by_layer[f"{prefix}{component}"] = neutral_cell
        cell_by_layer[f"{prefix}eyelid"] = f"eye_closed_{side}"
        cell_by_layer[f"{prefix}smile"] = f"eye_smile_{side}"
    for component in ("upper_lip", "lower_lip", "corner_left", "corner_right"):
        cell_by_layer[f"face_mouth_{component}"] = "mouth_closed"
    for component in ("cavity", "teeth", "tongue"):
        cell_by_layer[f"face_mouth_{component}"] = "mouth_A"
    for parameter_id in FACE_VISEME_BOXES:
        cell_by_layer[f"face_mouth_viseme_{parameter_id[-1].lower()}"] = f"mouth_{parameter_id[-1]}"

    return {
        "manifest": manifest,
        "source_layers": source_layers,
        "closed_eye_sources": closed_eye_sources,
        "smile_eye_sources": smile_eye_sources,
        "mouth_open_source": mouth_open_source,
        "viseme_sources": viseme_sources,
        "cell_by_layer": cell_by_layer,
    }


def load_generated_hair_transition() -> dict | None:
    if not GENERATED_HAIR_MANIFEST.exists():
        return None
    manifest = read_json(GENERATED_HAIR_MANIFEST)
    if not manifest.get("active") or not manifest.get("validation", {}).get("ok"):
        return None
    crown_file = manifest.get("crown_candidate_file")
    if not crown_file:
        return None
    crown_path = GPT_DIR / crown_file
    if not crown_path.exists():
        raise FileNotFoundError(f"Generated crown connector is missing: {crown_path}")
    return {"manifest": manifest, "image": Image.open(crown_path).convert("RGBA")}


def crop_to_alpha(image: Image.Image) -> tuple[Image.Image, list[int]]:
    bbox = bbox_from_alpha(image)
    if bbox == [0, 0, 0, 0]:
        return image.copy(), bbox
    return image.crop(tuple(bbox)), bbox


def save_layers(placement: dict) -> tuple[list[dict], dict | None, dict | None]:
    for folder in (FULL_DIR, CROP_DIR, PREVIEW_DIR, MOTION_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    placement_images = {layer["name"]: placed_layer(layer) for layer in placement["layers"]}
    generated_face = load_generated_face_sources()
    generated_hair = load_generated_hair_transition()
    face_source_images = (
        generated_face["source_layers"]
        if generated_face
        else {name: placement_images[name] for name in LEGACY_FACE_SOURCE_LAYERS}
    )
    face_rig_layers = build_detailed_face_layers(
        face_source_images,
        CANVAS,
        FACE_RIG_BOXES,
        closed_eye_sources=generated_face["closed_eye_sources"] if generated_face else None,
        smile_eye_sources=generated_face["smile_eye_sources"] if generated_face else None,
        mouth_open_source=generated_face["mouth_open_source"] if generated_face else None,
        viseme_sources=generated_face["viseme_sources"] if generated_face else None,
    )
    save_contact_sheet(face_rig_layers, FACE_RIG_CONTACT_SHEET)

    entries: list[dict] = []
    for layer in placement["layers"]:
        if layer["name"] in LEGACY_FACE_SOURCE_LAYERS:
            continue
        entries.append(
            {
                "name": layer["name"],
                "z": LAYER_Z[layer["name"]],
                "image": placement_images[layer["name"]],
                "source_file": layer["file"],
                "placement": {
                    "left": layer["left"],
                    "top": layer["top"],
                    "scale": layer["scale"],
                    "source_bbox": layer["source_bbox"],
                },
                "anchor_source": layer.get("anchor_source"),
                "source_layer": layer["name"],
                "role": "source-guided primary layer",
                "generated": False,
                "default_opacity": 1.0,
                "clipping_layer": None,
            }
        )
    if generated_hair:
        crown_image = generated_hair["image"]
        crown_manifest = generated_hair["manifest"]
        crown_bbox = bbox_from_alpha(crown_image)
        entries.append(
            {
                "name": "hair_crown",
                "z": LAYER_Z["hair_crown"],
                "image": crown_image,
                "source_file": crown_manifest["crown_candidate_file"],
                "placement": {"left": 0, "top": 0, "scale": 1, "source_bbox": crown_bbox},
                "anchor_source": "generated_fixed_crown_connector_above_face_base",
                "source_layer": "hair_crown",
                "role": "fixed crown connector between back hair and swaying front bangs",
                "generated": True,
                "default_opacity": 1.0,
                "clipping_layer": None,
            }
        )
    for face_layer in face_rig_layers:
        source_bbox = bbox_from_alpha(face_layer.image)
        generated_source = generated_face is not None
        generated_cell = generated_face["cell_by_layer"].get(face_layer.name) if generated_source else None
        entries.append(
            {
                "name": face_layer.name,
                "z": LAYER_Z[face_layer.name],
                "image": face_layer.image,
                "source_file": (
                    f"generated_face_cell:{generated_cell}"
                    if generated_source
                    else f"semantic_face_rig:{face_layer.source_layer}"
                ),
                "placement": {
                    "left": 0,
                    "top": 0,
                    "scale": 1,
                    "source_bbox": source_bbox,
                },
                "anchor_source": (
                    "reference_guided_new_generation_at_reviewed_face_anchor"
                    if generated_source
                    else "reviewed_source_guide_semantic_face_rig"
                ),
                "source_layer": face_layer.source_layer,
                "role": face_layer.role,
                "generated": True,
                "default_opacity": face_layer.default_opacity,
                "clipping_layer": face_layer.clipping_layer,
                "source_subpixel_offset": (
                    FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_left"]
                    if face_layer.source_layer == "face_eye_viewer_left"
                    else FACE_RIG_SUBPIXEL_OFFSETS["eye_viewer_right"]
                    if face_layer.source_layer == "face_eye_viewer_right"
                    else [0.0, 0.0]
                    if face_layer.name.startswith("face_mouth_viseme_")
                    else FACE_RIG_SUBPIXEL_OFFSETS["mouth_open"]
                    if face_layer.name in {"face_mouth_cavity", "face_mouth_teeth", "face_mouth_tongue"}
                    else FACE_RIG_SUBPIXEL_OFFSETS["mouth_closed"]
                ),
            }
        )

    entry_names = {entry["name"] for entry in entries}
    if entry_names != set(PACKAGE_LAYERS):
        missing = sorted(set(PACKAGE_LAYERS) - entry_names)
        extra = sorted(entry_names - set(PACKAGE_LAYERS))
        raise ValueError(f"Detailed package layer mismatch; missing={missing}, extra={extra}")

    layers = sorted(entries, key=lambda layer: (layer["z"], layer["name"]))
    manifest_layers: list[dict] = []
    composite = Image.new("RGBA", CANVAS, (0, 0, 0, 0))

    for order, layer in enumerate(layers, start=1):
        full = sanitize_transparent_rgb(layer["image"])
        cropped, bbox = crop_to_alpha(full)
        safe_name = f"{order:03d}_{int(layer['z']):03d}_{layer['name']}.png"
        full_path = FULL_DIR / safe_name
        crop_path = CROP_DIR / safe_name
        full.save(full_path)
        cropped.save(crop_path)
        if float(layer["default_opacity"]) > 0:
            if float(layer["default_opacity"]) >= 1:
                composite.alpha_composite(full)
            else:
                faded = full.copy()
                faded.putalpha(faded.getchannel("A").point(lambda value: round(value * float(layer["default_opacity"]))))
                composite.alpha_composite(faded)

        pivot = [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2] if bbox != [0, 0, 0, 0] else [0, 0]
        manifest_layers.append(
            {
                "order": order,
                "name": layer["name"],
                "z": layer["z"],
                "source_file": layer["source_file"],
                "full_canvas_png": str(full_path.relative_to(OUT_DIR)).replace("\\", "/"),
                "cropped_png": str(crop_path.relative_to(OUT_DIR)).replace("\\", "/"),
                "placement": layer["placement"],
                "anchor_source": layer["anchor_source"],
                "source_layer": layer["source_layer"],
                "role": layer["role"],
                "generated": layer["generated"],
                "default_opacity": layer["default_opacity"],
                "clipping_layer": layer["clipping_layer"],
                "clipping_artmesh_id": f"ArtMesh_{layer['clipping_layer']}" if layer["clipping_layer"] else None,
                "placed_bbox": bbox,
                "pivot_canvas": [round(pivot[0], 2), round(pivot[1], 2)],
                "cubism_part_id": f"Part_{layer['name']}",
                "artmesh_id": f"ArtMesh_{layer['name']}",
                "source_subpixel_offset": layer.get("source_subpixel_offset", [0.0, 0.0]),
            }
        )

    transparent_path = PREVIEW_DIR / "chisa_cubism_import_composite_transparent.png"
    checker_path = PREVIEW_DIR / "chisa_cubism_import_composite_checker.png"
    overlay_path = PREVIEW_DIR / "chisa_cubism_import_source_overlay.png"
    diff_path = PREVIEW_DIR / "chisa_cubism_import_source_diff.png"
    composite.save(transparent_path)
    checker_img = checker(CANVAS)
    checker_img.alpha_composite(composite)
    checker_img.save(checker_path)
    source = Image.open(SOURCE_PATH).convert("RGBA")
    Image.blend(source, checker_img, 0.62).save(overlay_path)
    composite_white = Image.new("RGBA", CANVAS, (255, 255, 255, 255))
    composite_white.alpha_composite(composite)
    diff = ImageChops.difference(source.convert("RGB"), composite_white.convert("RGB"))
    ImageOps.autocontrast(diff).save(diff_path)

    return (
        manifest_layers,
        (
            {
                **generated_face["manifest"],
                "package_cell_usage": {
                    cell: sorted(layer for layer, used_cell in generated_face["cell_by_layer"].items() if used_cell == cell)
                    for cell in sorted(set(generated_face["cell_by_layer"].values()))
                },
            }
            if generated_face
            else None
        ),
        generated_hair["manifest"] if generated_hair else None,
    )


def write_layer_order_csv(manifest_layers: list[dict]) -> None:
    with LAYER_ORDER_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["order", "z", "name", "full_canvas_png", "cubism_part_id", "artmesh_id"],
        )
        writer.writeheader()
        for layer in manifest_layers:
            writer.writerow({field: layer[field] for field in writer.fieldnames})


def create_import_psd(manifest_layers: list[dict]) -> Path:
    psd = PSDImage.new("RGBA", CANVAS, (0, 0, 0, 0))
    for layer in manifest_layers:
        image = Image.open(OUT_DIR / layer["full_canvas_png"]).convert("RGBA")
        psd_layer = PixelLayer.frompil(image, psd, layer["name"], top=0, left=0)
        psd_layer.visible = float(layer.get("default_opacity", 1)) > 0
        psd.append(psd_layer)
    psd.save(PSD_PATH)
    return PSD_PATH


def deformer_markdown() -> str:
    hierarchy = "\n".join(hierarchy_markdown_lines())
    return f"""# Chisa Cubism Rigging Plan

## Import Order

Use the PNGs in `layers_full_canvas/` as the source layer stack. The filename prefix is the bottom-to-top order. If making a PSD manually, preserve this order exactly.

## Deformer Hierarchy

{hierarchy}

## Mesh Density

- `body_merged`: medium mesh. Add more vertices at neck, shoulders, sleeve cuffs, skirt hem, knees, ankles, and hands.
- `head_face_base`: low-to-medium mesh. Keep jaw and cheek vertices clean for head angle deformation.
- `face_eye_*_sclera`: hand-built upper/lower lid contour mesh and clipping mask.
- `face_eye_*_iris`, `pupil`, `highlight`: nested under `D_EyeBallL/R` and clipped to the matching sclera.
- `face_eye_*_upper_lash`, `lower_lash`, `eyelid`: manual contour meshes; eyelid is hidden at neutral and shown while closing.
- `face_brow_*`: simple mesh, mainly Y movement and slight Z rotation.
- `face_mouth_cavity`: mouth interior and clipping mask; hidden at neutral.
- `face_mouth_teeth`, `tongue`: clipped to the cavity and keyed only after base open/form works.
- `face_mouth_upper_lip`, `lower_lip`, `corner_*`: manual contour meshes for open/form and vowel blend shapes.
- `hair_back`: medium-to-high mesh with vertical strand lanes. Roots inherit `D_HairCommon`; local sway affects lower tips only.
- `hair_crown`: medium mesh fixed under `D_HairCommon`; do not key differential local sway on the connector.
- `hair_front`: medium mesh. Roots inherit `D_HairCommon`; key only bang tips for small local lag.
- `accessory_hair_ribbon`: medium mesh. Ribbon tails need extra vertices for swing.
- `accessory_necktie`: medium mesh. Bottom tip needs extra vertices for sway.

## First Rig Pass Acceptance

1. Import layer stack without unintended z-order changes.
2. Confirm neck exists only in `body_merged`, not in `head_face_base`.
3. Confirm eyes, brows, nose, and mouth are independently selectable and still match the user-adjusted placement.
4. Build blink and eye-smile using eyelid contours; never squash the complete eye texture.
5. Build `ParamMouthOpenY` and `ParamMouthForm`, lock the default form, then add A/I/U/E/O blend shapes.
6. Add head X/Y/Z, then hair/ribbon/necktie secondary motion.
7. Test `motions/face_rig_test.motion3.json` before the full idle test.
"""


def rig_rules_markdown() -> str:
    hierarchy = "\n".join(hierarchy_markdown_lines())
    layer_rows = "\n".join(f"| `{name}` | {LAYER_Z[name]} |" for name in sorted(LAYER_Z, key=lambda item: (LAYER_Z[item], item)))
    return f"""# Chisa Active Rig Rules

- Rules version: `{RIG_RULES_VERSION}`
- Machine-readable source: `rig_rules.json`

## Active Decisions

1. The original Chisa source and the reviewed manual face guide remain the placement authority. Detector landmarks are diagnostic only.
2. `D_HairCommon` is a child of `D_HeadXYZ` and carries the shared inertial motion for back hair, crown, bangs, and ribbon knot.
3. `D_HairBack`, `D_HairCrown`, `D_HairFront`, and `D_Ribbon` are children of `D_HairCommon`. Only strand or tail tips receive small differential local sway.
4. `D_Head` is under `D_Breath`, so the face and complete hair group follow breathing as one attached head.
5. Front hair renders above brows and eyes. Occlusion is intentional where alpha masks overlap.
6. Full-canvas generated parts default to `left=0`, `top=0`, and `scale=1`. Only an explicit browser manual-alignment override may change that transform.
7. Head roll uses the neck attachment as its pivot, about 3 px above the head-base bottom. Breathing does not add a second rigid head lift.
8. Body, head, shared hair inertia, and local secondary motion are separate transforms. The preview composes them in hierarchy order.
9. Legacy whole-eye and whole-mouth placement layers are source-only. Final Cubism layers use sclera/iris/lash and cavity/lip/teeth/tongue separation.
10. Iris, pupil, highlight, eye shadow, teeth, and tongue use the clipping relationships in `face_rig_spec.json`.
11. A/I/U/E/O are Blend Shape parameters. Their `MouthViseme` weight-limit group must not exceed a combined value of 1.0.

## Deformer Hierarchy

{hierarchy}

## Layer Order

| Layer | Z |
|---|---:|
{layer_rows}
"""


def motion3_idle() -> dict:
    curves = [curve(parameter_id, keys) for parameter_id, keys in IDLE_MOTION_KEYS.items()]
    return {
        "Version": 3,
        "Meta": motion_meta(curves, 4.0, True),
        "Curves": curves,
    }


def motion3_head_test() -> dict:
    curves = [curve(parameter_id, keys) for parameter_id, keys in HEAD_TEST_MOTION_KEYS.items()]
    return {
        "Version": 3,
        "Meta": motion_meta(curves, 6.0, True),
        "Curves": curves,
    }


def motion3_face_test() -> dict:
    curves = [curve(parameter_id, keys) for parameter_id, keys in FACE_TEST_MOTION_KEYS.items()]
    return {
        "Version": 3,
        "Meta": motion_meta(curves, 8.0, True),
        "Curves": curves,
    }


def motion_meta(curves: list[dict], duration: float, loop: bool) -> dict:
    point_count = 0
    segment_count = 0
    for item in curves:
        # Linear motion3 curves are encoded as first point [t, v], then [0, t, v] per following key.
        key_count = 1 + max(0, (len(item["Segments"]) - 2) // 3)
        point_count += key_count
        segment_count += max(0, key_count - 1)
    return {
        "Duration": duration,
        "Fps": 30.0,
        "Loop": loop,
        "AreBeziersRestricted": True,
        "CurveCount": len(curves),
        "TotalSegmentCount": segment_count,
        "TotalPointCount": point_count,
        "UserDataCount": 0,
        "TotalUserDataSize": 0,
    }


def curve(parameter_id: str, keys: list[tuple[float, float]]) -> dict:
    segments: list[float] = []
    for index, (time, value) in enumerate(keys):
        if index == 0:
            segments.extend([time, value])
        else:
            segments.extend([0, time, value])
    return {"Target": "Parameter", "Id": parameter_id, "Segments": segments}


def readme_text() -> str:
    return """# Chisa Cubism Import Package

This folder is the handoff package for Live2D Cubism.

## What Is Included

- `layers_full_canvas/`: transparent 1024x1536 PNG layers, already placed on the source canvas.
- `layers_cropped/`: cropped versions of the same layers for inspection.
- `chisa_cubism_import.psd`: PSD layer stack for direct Cubism import.
- `cubism_layer_manifest.json`: z-order, source file, placement, bbox, pivot, and suggested ArtMesh IDs.
- `artmesh_setup_guide.json`, `cubism_artmesh_boxes.csv`, `ARTMESH_SETUP_GUIDE.md`: ArtMesh box, pivot, deformer, mesh density, and parameter guide.
- `rigging_parameter_plan.json`: first-pass Live2D parameters and target parts.
- `face_rig_spec.json`: eye/mouth component, clipping, deformer, and A/I/U/E/O Blend Shape contract.
- `previews/chisa_detailed_face_parts_contact_sheet.png`: enlarged inspection sheet for every detailed face layer.
- `rig_rules.json`, `RIG_RULES.md`: active hierarchy, z-order, source-guide, and preview-motion rules.
- `parameter_keyform_guide.json`, `cubism_parameter_keyforms.csv`, `PARAMETER_KEYFORM_GUIDE.md`, `FIRST_PASS_RIG_SEQUENCE.md`: first-pass keyform and rigging order guide.
- `chisa_rig_preview.html`: browser preview for approximate layer and motion checks before Cubism.
- `../chisa_anime25d_preview/`: Anime2.5DRig browser runtime plus compatibility PSD for automatic 2.5D motion preview.
- `previews/chisa_idle_blink_sway_preview.gif`, `previews/chisa_head_xy_preview.gif`: approximate motion GIF previews.
- `artmesh_deformer_plan.md`: recommended Deformer hierarchy and mesh notes.
- `motions/`: draft `.motion3.json` test motions for after parameters are created in Cubism.
- `previews/`: composite, source-overlay, and ArtMesh guide previews.
- `previews/chisa_cubism_import_source_diff.png`: foreground-aware review companion showing source/composite pixel differences.

## Cubism Import Notes

Cubism prefers PSD. Start with `chisa_cubism_import.psd`. If it does not import cleanly, recreate the PSD from `layers_full_canvas/` using Krita, Photoshop, or another PSD-capable editor:

1. Create a 1024x1536 transparent document.
2. Import every PNG from `layers_full_canvas/`.
3. Preserve the filename prefix order. Lower prefix numbers are lower layers.
4. Keep each layer at canvas origin, without rescaling.
5. Save as PSD and import into Cubism.

After import, use `ARTMESH_SETUP_GUIDE.md` and `previews/chisa_artmesh_boxes_preview.png` for the first ArtMesh pass.
Then use `PARAMETER_KEYFORM_GUIDE.md` and `FIRST_PASS_RIG_SEQUENCE.md` for the first parameter pass.
Use `chisa_rig_preview.html` for an approximate non-Cubism motion preview.
Use `../chisa_anime25d_preview/index.html` with `sample.psd` for the Anime2.5DRig automatic rigging preview.
Use `previews/chisa_idle_blink_sway_preview.gif` and `previews/chisa_head_xy_preview.gif` for quick offline motion checks.

## Current Caveats

- `body_merged` is intentionally one body part. Body articulation is limited in the first rig pass.
- Detailed eye and mouth source layers are generated and packaged, but their actual ArtMesh vertices, clipping IDs, and keyforms still must be authored in Cubism.
- Procedural hidden-fill art is a rigging-ready first pass. Inspect it at face zoom before accepting it as final illustration quality.
- Candidate 05 side-hair split is intentionally excluded because it did not match the user-adjusted placement.
- The package does not include a `.moc3`; that must be generated from Cubism after ArtMesh and Deformer setup.
"""


def main() -> None:
    rule_errors = validate_rules()
    if rule_errors:
        raise ValueError(f"Invalid active rig rules: {rule_errors}")
    placement = normalize_placement(apply_user_locks(read_json(PLACEMENT_PATH)))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for generated_dir in (FULL_DIR, CROP_DIR, PREVIEW_DIR, MOTION_DIR):
        if generated_dir.exists():
            shutil.rmtree(generated_dir)
    manifest_layers, generated_face_manifest, generated_hair_manifest = save_layers(placement)
    write_layer_order_csv(manifest_layers)
    psd_path = create_import_psd(manifest_layers)
    manifest = {
        "version": "chisa_cubism_import_package_v2_detailed_face",
        "rig_rules_version": RIG_RULES_VERSION,
        "rig_rules": RIG_RULES_JSON.name,
        "face_rig_version": FACE_RIG_VERSION,
        "face_rig_spec": FACE_RIG_SPEC_JSON.name,
        "source_layout_version": placement["version"],
        "canvas": placement["canvas"],
        "source": str(SOURCE_PATH.relative_to(ROOT)).replace("\\", "/"),
        "generation_rule": placement["rule"] + (
            " Reference-guided newly generated eye and mouth art replaces legacy crop sources before detailed Cubism decomposition."
            if generated_face_manifest
            else " Legacy whole-eye and whole-mouth layers are converted into detailed Cubism face parts."
        ),
        "face_art_source": (
            generated_face_manifest["source_type"]
            if generated_face_manifest
            else "legacy_semantic_decomposition_fallback"
        ),
        "generated_face_source_manifest": (
            str(GENERATED_FACE_MANIFEST.relative_to(ROOT)).replace("\\", "/")
            if generated_face_manifest
            else None
        ),
        "generated_face_cell_usage": (
            generated_face_manifest.get("package_cell_usage")
            if generated_face_manifest
            else None
        ),
        "hair_transition_version": generated_hair_manifest.get("version") if generated_hair_manifest else None,
        "hair_transition_manifest": (
            str(GENERATED_HAIR_MANIFEST.relative_to(ROOT)).replace("\\", "/")
            if generated_hair_manifest
            else None
        ),
        "user_locked_placement": placement.get("user_locked_placement"),
        "layers": manifest_layers,
        "previews": {
            "composite_checker": "previews/chisa_cubism_import_composite_checker.png",
            "composite_transparent": "previews/chisa_cubism_import_composite_transparent.png",
            "source_overlay": "previews/chisa_cubism_import_source_overlay.png",
            "source_diff": "previews/chisa_cubism_import_source_diff.png",
            "detailed_face_parts": f"previews/{FACE_RIG_CONTACT_SHEET.name}",
            "face_position_comparison": "previews/chisa_original_face_position_comparison.png",
        },
        "psd": str(psd_path.relative_to(OUT_DIR)).replace("\\", "/"),
    }
    write_json(OUT_DIR / "cubism_layer_manifest.json", manifest)
    write_json(RIG_RULES_JSON, rig_rules_payload())
    write_json(FACE_RIG_SPEC_JSON, face_rig_spec_payload())
    RIG_RULES_MD.write_text(rig_rules_markdown(), encoding="utf-8")
    write_json(OUT_DIR / "rigging_parameter_plan.json", active_parameter_plan())
    (OUT_DIR / "artmesh_deformer_plan.md").write_text(deformer_markdown(), encoding="utf-8")
    (OUT_DIR / "README_CUBISM_IMPORT.md").write_text(readme_text(), encoding="utf-8")
    write_json(MOTION_DIR / "idle_blink_sway.motion3.json", motion3_idle())
    write_json(MOTION_DIR / "head_xy_test.motion3.json", motion3_head_test())
    write_json(MOTION_DIR / "face_rig_test.motion3.json", motion3_face_test())
    write_json(
        MOTION_DIR / "motion_manifest.json",
        {
            "version": "chisa_test_motion_manifest_v1",
            "motions": [
                {"file": "idle_blink_sway.motion3.json", "purpose": "looping idle, blink, breath, and secondary sway"},
                {"file": "head_xy_test.motion3.json", "purpose": "head angle and eye tracking deformation test"},
                {"file": "face_rig_test.motion3.json", "purpose": "detailed blink, gaze, eye-smile, two-axis mouth, and A/I/U/E/O viseme test"},
            ],
            "note": "These motion files become useful after the matching parameter IDs are created in Cubism.",
        },
    )
    generate_artmesh_guides()
    generate_parameter_guides()
    generate_rig_preview()
    generate_motion_previews()
    generate_face_position_comparison()
    generate_anime25d_preview()
    print(json.dumps({"out": str(OUT_DIR), "layers": len(manifest_layers)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
