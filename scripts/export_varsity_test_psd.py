"""Package archived v2.66 full-canvas parts without repositioning or redrawing.

Usage: python scripts/export_varsity_test_psd.py SOURCE_RIG_DIRECTORY OUTPUT.psd
Requires Pillow and psd-tools. Source artwork is not included in this script.
"""
import argparse
import json
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer


def export(source: Path, output: Path):
    manifest = json.loads((source / "rig_manifest.json").read_text(encoding="utf-8"))
    if manifest["version"] != "varsity_bob_rig_generated_v2_66_eye_up_4px_mouth_down_1px":
        raise ValueError("Expected archived v2.66 source; review other versions before publishing")
    size = tuple(manifest["canvas"])
    # Original whole-eye composites preserve the archived neutral appearance.
    # There is deliberately no irides layer: gaze controls are disabled in the UI.
    mapping = [
        ("back hair", ["010_hair_back_core"]),
        ("topwear", ["020_body_full"]),
        ("face", ["060_head_face_clean"]),
        ("side hair_1", ["050_hair_side_left"]),
        ("side hair_2", ["051_hair_side_right"]),
        ("eyewhite", ["eye_left_composite", "eye_right_composite"]),
        ("eyebrow", ["brow_left", "brow_right"]),
        ("nose", ["nose"]),
        ("mouth_close", ["mouth_closed"]),
        ("mouth_open", ["../phonemes/mouth_A"]),
        ("front hair_1", ["079_hair_crown_connector"]),
        ("front hair", ["080_hair_front"]),
    ]
    psd = PSDImage.new("RGBA", size, (0, 0, 0, 0))
    for name, ids in mapping:
        image = Image.new("RGBA", size)
        for part_id in ids:
            part = Image.open(source / "full_canvas" / (part_id + ".png")).convert("RGBA")
            if part.size != size:
                raise ValueError(f"Canvas mismatch: {part_id}: {part.size} != {size}")
            image.alpha_composite(part)
        if image.getbbox() is None:
            raise ValueError(f"Empty part: {name}")
        layer = PixelLayer.frompil(image, psd, name, top=0, left=0)
        psd.append(layer)
        layer.visible = name != "mouth_open"
    output.parent.mkdir(parents=True, exist_ok=True)
    psd.save(output)
    print(json.dumps({"output": str(output), "canvas": size, "layers": len(psd)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.source, args.output)
