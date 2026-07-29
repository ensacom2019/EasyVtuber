from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt


def smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def remove_green(source: Path, destination: Path) -> None:
    image = np.array(Image.open(source).convert("RGB"), dtype=np.float32)
    key = np.array([0.0, 255.0, 0.0], dtype=np.float32)
    distance = np.linalg.norm(image - key[None, None, :], axis=2)
    alpha = smoothstep(20.0, 125.0, distance)
    green_dominance = image[:, :, 1] - np.maximum(
        image[:, :, 0],
        image[:, :, 2],
    )
    alpha *= 1.0 - smoothstep(18.0, 90.0, green_dominance)

    rgb = image.copy()
    recovered_green = np.minimum(
        rgb[:, :, 1],
        np.maximum(rgb[:, :, 0], rgb[:, :, 2]),
    )
    rgb[:, :, 1] = recovered_green
    rgba = np.dstack(
        [
            np.clip(rgb, 0, 255).astype(np.uint8),
            np.rint(alpha * 255.0).astype(np.uint8),
        ]
    )
    valid_art = rgba[:, :, 3] > 32
    if np.any(valid_art):
        nearest = distance_transform_edt(
            ~valid_art,
            return_distances=False,
            return_indices=True,
        )
        transparent = rgba[:, :, 3] == 0
        filled_rgb = rgba[:, :, :3][nearest[0], nearest[1]]
        rgba[:, :, :3][transparent] = filled_rgb[transparent]
    destination.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(destination)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    remove_green(args.source, args.destination)


if __name__ == "__main__":
    main()
