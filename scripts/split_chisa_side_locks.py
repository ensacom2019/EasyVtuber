from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
ALPHA_DIR = GPT_DIR / "alpha"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"

SOURCE_ALPHA = ALPHA_DIR / "gpt_hair_side_open_top_locks_pair_candidate_05_alpha.png"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def connected_components(mask: np.ndarray, min_pixels: int = 50) -> list[dict]:
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    comps: list[dict] = []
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
            xs = np.array([p[0] for p in pts])
            ys = np.array([p[1] for p in pts])
            comp_mask = np.zeros_like(mask, dtype=bool)
            comp_mask[ys, xs] = True
            comps.append(
                {
                    "pixels": int(len(pts)),
                    "bbox": [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)],
                    "mask": comp_mask,
                    "cx": float(xs.mean()),
                }
            )
    return sorted(comps, key=lambda item: item["cx"])


def bbox_from_alpha(alpha: np.ndarray) -> list[int]:
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0:
        return [0, 0, 0, 0]
    return [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)]


def save_component(source: Image.Image, mask: np.ndarray, filename: str) -> list[int]:
    rgba = np.array(source)
    rgba[:, :, 3] = np.where(mask, rgba[:, :, 3], 0).astype(np.uint8)
    out = ALPHA_DIR / filename
    Image.fromarray(rgba, "RGBA").save(out)
    return bbox_from_alpha(rgba[:, :, 3])


def update_placement(left_bbox: list[int], right_bbox: list[int]) -> dict:
    data = read_json(PLACEMENT_PATH)
    layers = data["layers"]
    pair_index = next(i for i, layer in enumerate(layers) if layer["name"] == "hair_side_open_top_locks_pair")
    pair = layers[pair_index]
    split_layers = [
        {
            "name": "hair_side_viewer_left_open_top",
            "file": "alpha/gpt_hair_side_viewer_left_open_top_candidate_05_alpha.png",
            "z": pair["z"],
            "left": pair["left"],
            "top": pair["top"],
            "scale": pair["scale"],
            "source_bbox": left_bbox,
        },
        {
            "name": "hair_side_viewer_right_open_top",
            "file": "alpha/gpt_hair_side_viewer_right_open_top_candidate_05_alpha.png",
            "z": pair["z"],
            "left": pair["left"],
            "top": pair["top"],
            "scale": pair["scale"],
            "source_bbox": right_bbox,
        },
    ]
    data["layers"] = layers[:pair_index] + split_layers + layers[pair_index + 1 :]
    data["version"] = "chisa_gpt_parts_layout_v5_face_split_side_open_top_split_lr"
    write_json(PLACEMENT_PATH, data)
    return data


def main() -> None:
    source = Image.open(SOURCE_ALPHA).convert("RGBA")
    alpha = np.array(source.getchannel("A"))
    comps = connected_components(alpha > 8)
    if len(comps) < 2:
        raise RuntimeError("Expected at least two side-lock components.")
    left = comps[0]
    right = comps[-1]
    left_bbox = save_component(source, left["mask"], "gpt_hair_side_viewer_left_open_top_candidate_05_alpha.png")
    right_bbox = save_component(source, right["mask"], "gpt_hair_side_viewer_right_open_top_candidate_05_alpha.png")
    data = update_placement(left_bbox, right_bbox)
    print(
        json.dumps(
            {
                "version": data["version"],
                "left_bbox": left_bbox,
                "right_bbox": right_bbox,
                "layers": [layer["name"] for layer in data["layers"]],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
