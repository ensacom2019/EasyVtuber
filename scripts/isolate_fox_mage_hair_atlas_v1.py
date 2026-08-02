"""Split a generated four-cell hair atlas without touching source artwork."""

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "outputs/generated/fox_mage/reference_first_v1/step_02_candidates/raw"


def main() -> None:
    source = Image.open(RAW / "hair_construction_atlas_v1.png").convert("RGBA")
    # The generated atlas has a 7 px white divider around the 627 px cells.
    # These crops are only cells of newly generated art, never source pixels.
    cells = {
        "010_hair_back_core_v9.png": (0, 0, 622, 622),
        "079_hair_crown_front_atlas_v1.png": (632, 0, 1254, 622),
        "050_hair_side_viewer_left_v8.png": (0, 632, 622, 1254),
        "051_hair_side_viewer_right_v8.png": (632, 632, 1254, 1254),
    }
    for name, box in cells.items():
        source.crop(box).save(RAW / name)
        print(RAW / name)


if __name__ == "__main__":
    main()
