"""Render a close reference crop for hair generation only.

This file is never imported as a final Live2D part.  It gives the image model
the reviewed ear/parting/fringe geometry at usable scale while final assets
remain newly generated images.
"""

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1/step_00_hair_generation_reference.png"


def main() -> None:
    source = Image.open(SOURCE).convert("RGBA")
    # Includes both ear roots, the full crown and the end of the long temple
    # locks.  This crop is a prompt reference only, never assembly material.
    source.crop((260, 36, 640, 522)).resize((1140, 1458), Image.Resampling.LANCZOS).save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
