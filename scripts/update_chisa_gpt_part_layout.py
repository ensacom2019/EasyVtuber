from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PARTS_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
ALPHA_DIR = PARTS_DIR / "alpha"
PREVIEW_DIR = PARTS_DIR / "previews"
PLACEMENT_PATH = PARTS_DIR / "chisa_layer_placement.json"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"


@dataclass(frozen=True)
class Component:
    pixels: int
    bbox: tuple[int, int, int, int]
    mask: np.ndarray


def bbox_from_alpha(alpha: np.ndarray, threshold: int = 8) -> list[int]:
    ys, xs = np.where(alpha > threshold)
    if len(xs) == 0:
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def connected_components(mask: np.ndarray, min_pixels: int = 30) -> list[Component]:
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    comps: list[Component] = []
    for yy in range(h):
        starts = np.where(mask[yy] & ~seen[yy])[0]
        for x0 in starts:
            if seen[yy, x0] or not mask[yy, x0]:
                continue
            queue = [(int(x0), int(yy))]
            seen[yy, x0] = True
            pts: list[tuple[int, int]] = []
            for x, y in queue:
                pts.append((x, y))
                for nx in (x - 1, x, x + 1):
                    for ny in (y - 1, y, y + 1):
                        if nx < 0 or ny < 0 or nx >= w or ny >= h:
                            continue
                        if seen[ny, nx] or not mask[ny, nx]:
                            continue
                        seen[ny, nx] = True
                        queue.append((nx, ny))
            if len(pts) < min_pixels:
                continue
            xs = [pt[0] for pt in pts]
            ys = [pt[1] for pt in pts]
            comp_mask = np.zeros_like(mask, dtype=bool)
            comp_mask[ys, xs] = True
            comps.append(
                Component(
                    pixels=len(pts),
                    bbox=(min(xs), min(ys), max(xs) + 1, max(ys) + 1),
                    mask=comp_mask,
                )
            )
    return comps


def save_masked_part(source: Image.Image, mask: np.ndarray, out: Path) -> list[int]:
    rgba = np.array(source)
    rgba[:, :, 3] = np.where(mask, rgba[:, :, 3], 0).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(out)
    return bbox_from_alpha(rgba[:, :, 3])


def split_face_features() -> dict[str, dict]:
    source_path = ALPHA_DIR / "gpt_face_features_candidate_03_alpha.png"
    source = Image.open(source_path).convert("RGBA")
    alpha = np.array(source.getchannel("A"))
    comps = connected_components(alpha > 16)

    eyes = sorted([c for c in comps if c.pixels > 10_000], key=lambda c: c.bbox[0])
    brows = sorted([c for c in comps if 1_000 < c.pixels < 3_000 and c.bbox[1] < 520], key=lambda c: c.bbox[0])
    nose_candidates = [c for c in comps if c.bbox[1] > 650 and c.bbox[1] < 760]
    mouth_candidates = [c for c in comps if c.bbox[1] > 760]

    specs: list[tuple[str, Component]] = []
    if len(brows) >= 2:
        specs.extend(
            [
                ("face_brow_viewer_left", brows[0]),
                ("face_brow_viewer_right", brows[-1]),
            ]
        )
    if len(eyes) >= 2:
        specs.extend(
            [
                ("face_eye_viewer_left", eyes[0]),
                ("face_eye_viewer_right", eyes[-1]),
            ]
        )
    if nose_candidates:
        specs.append(("face_nose", sorted(nose_candidates, key=lambda c: c.pixels, reverse=True)[0]))
    if mouth_candidates:
        specs.append(("face_mouth", sorted(mouth_candidates, key=lambda c: c.pixels, reverse=True)[0]))

    result: dict[str, dict] = {}
    for name, comp in specs:
        out_name = f"gpt_{name}_candidate_03_split_alpha.png"
        bbox = save_masked_part(source, comp.mask, ALPHA_DIR / out_name)
        result[name] = {
            "file": f"alpha/{out_name}",
            "source_bbox": bbox,
            "pixels": comp.pixels,
        }
    return result


def load_placement() -> dict:
    return json.loads(PLACEMENT_PATH.read_text(encoding="utf-8-sig"))


def write_placement(data: dict) -> None:
    PLACEMENT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def replace_face_layer(data: dict, face_parts: dict[str, dict]) -> dict:
    layers = data["layers"]
    old = next((layer for layer in layers if layer["name"] == "face_features"), None)
    if old is None:
        return data
    old_index = layers.index(old)
    new_layers = []
    z_values = {
        "face_brow_viewer_left": 52,
        "face_brow_viewer_right": 52,
        "face_eye_viewer_left": 53,
        "face_eye_viewer_right": 53,
        "face_nose": 54,
        "face_mouth": 55,
    }
    order = [
        "face_brow_viewer_left",
        "face_brow_viewer_right",
        "face_eye_viewer_left",
        "face_eye_viewer_right",
        "face_nose",
        "face_mouth",
    ]
    for name in order:
        if name not in face_parts:
            continue
        new_layers.append(
            {
                "name": name,
                "file": face_parts[name]["file"],
                "z": z_values[name],
                "left": old["left"],
                "top": old["top"],
                "scale": old["scale"],
                "source_bbox": face_parts[name]["source_bbox"],
            }
        )
    data["layers"] = layers[:old_index] + new_layers + layers[old_index + 1 :]
    data["version"] = "chisa_gpt_parts_layout_v2_face_split"
    return data


def render_layer(canvas: Image.Image, layer: dict) -> None:
    img = Image.open(PARTS_DIR / layer["file"]).convert("RGBA")
    scale = float(layer["scale"])
    size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
    scaled = img.resize(size, Image.Resampling.LANCZOS)
    canvas.alpha_composite(scaled, (round(layer["left"]), round(layer["top"])))


def checker(size: tuple[int, int]) -> Image.Image:
    w, h = size
    tile = 32
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            bg[y, x] = (238, 238, 238) if ((x // tile) + (y // tile)) % 2 == 0 else (210, 210, 210)
    return Image.fromarray(bg, "RGB").convert("RGBA")


def render_previews(data: dict, stem: str) -> dict[str, str]:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    canvas_size = tuple(data["canvas"])
    ordered = sorted(data["layers"], key=lambda layer: layer["z"])

    transparent = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    for layer in ordered:
        render_layer(transparent, layer)

    preview = checker(canvas_size)
    preview.alpha_composite(transparent)
    preview_path = PREVIEW_DIR / f"{stem}_composite_preview.png"
    transparent_path = PREVIEW_DIR / f"{stem}_composite_transparent.png"
    preview.save(preview_path)
    transparent.save(transparent_path)

    source = Image.open(SOURCE_PATH).convert("RGBA")
    overlay = Image.blend(source, preview.convert("RGBA"), 0.62)
    overlay_path = PREVIEW_DIR / f"{stem}_source_overlay_preview.png"
    overlay.save(overlay_path)
    return {
        "composite": str(preview_path.relative_to(ROOT)).replace("\\", "/"),
        "transparent": str(transparent_path.relative_to(ROOT)).replace("\\", "/"),
        "source_overlay": str(overlay_path.relative_to(ROOT)).replace("\\", "/"),
    }


def main() -> None:
    face_parts = split_face_features()
    data = load_placement()
    data = replace_face_layer(data, face_parts)
    write_placement(data)
    previews = render_previews(data, "chisa_v2_face_split")
    print(json.dumps({"face_parts": face_parts, "previews": previews}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
