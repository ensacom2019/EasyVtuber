"""Package aligned full-canvas RGBA parts; never redraw, move, or overwrite."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

SLOTS = {
    "back hair", "back hair fixed", "bottomwear", "neck", "topwear",
    "handwear", "earwear", "ears", "face", "facedetail", "headwear",
    "mouth_close", "mouth_open", "nose", "eyewhite", "eyebrow", "irides",
    "eyelash", "eye_close", "side hair", "front hair", "ahoge",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def package(manifest_path, output_path):
    manifest_path = Path(manifest_path).resolve()
    output_path = Path(output_path).resolve()
    report_path = output_path.with_suffix(".report.json")
    if output_path.suffix.lower() != ".psd":
        raise ValueError("Output must be a .psd path")
    if output_path.exists() or report_path.exists():
        raise FileExistsError("Output or report already exists; use a new versioned path")
    spec = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if not isinstance(spec, dict):
        raise ValueError("Manifest must be an object")
    size = spec.get("canvas")
    if not isinstance(size, list) or len(size) != 2 or any(type(n) is not int or not 1 <= n <= 8192 for n in size):
        raise ValueError("canvas must contain two integer dimensions in 1..8192")
    items = spec.get("layers")
    if not isinstance(items, list) or not items:
        raise ValueError("layers must be a nonempty back-to-front list")
    checked, names = [], set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Every layer must be an object")
        name, relative = item.get("name"), item.get("file")
        if not isinstance(name, str) or re.sub(r"_\d+$", "", name) not in SLOTS or name in names:
            raise ValueError(f"Unsupported or duplicate layer name: {name!r}")
        if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
            raise ValueError(f"Expected relative PNG path for {name}")
        path = (manifest_path.parent / relative).resolve()
        if not path.is_relative_to(manifest_path.parent) or path.suffix.lower() != ".png":
            raise ValueError(f"PNG must stay inside the manifest folder: {relative}")
        visible = item.get("visible", True)
        if type(visible) is not bool:
            raise ValueError(f"visible must be boolean: {name}")
        with Image.open(path) as image:
            if image.format != "PNG" or image.mode != "RGBA" or image.size != tuple(size):
                raise ValueError(f"Expected RGBA PNG at canvas size {size}: {relative}")
            bbox = image.getchannel("A").getbbox()
            if bbox is None:
                raise ValueError(f"Empty alpha: {relative}")
        names.add(name)
        checked.append({"name": name, "file": relative, "visible": visible,
                        "alpha_bbox": list(bbox), "sha256": sha256(path)})
    psd = PSDImage.new("RGBA", tuple(size), (0, 0, 0, 0))
    for item in checked:
        with Image.open(manifest_path.parent / item["file"]) as image:
            psd.append(PixelLayer.frompil(image, psd, item["name"], top=0, left=0))
        psd[-1].visible = item["visible"]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="easyvtuber-psd-", dir=output_path.parent) as temporary:
        staged = Path(temporary) / "model.psd"
        psd.save(staged)
        if staged.stat().st_size >= 100 * 1024 * 1024:
            raise ValueError("PSD is at least 100 MiB; reduce package size before publishing")
        result = PSDImage.open(staged)
        if result.size != tuple(size) or [layer.name for layer in result] != [item["name"] for item in checked]:
            raise ValueError("PSD round-trip dimensions/order mismatch")
        report = {"validation": "mechanical_only_not_art_approval", "canvas": size,
                  "layers": checked, "psd_sha256": sha256(staged)}
        # Exclusive creation also prevents overwriting if another writer races us.
        with output_path.open("xb") as destination, staged.open("rb") as source:
            shutil.copyfileobj(source, destination)
        with report_path.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, ensure_ascii=False, indent=2)
            destination.write("\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        report = package(args.manifest, args.output)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Package failed: {error}\n")
    print(json.dumps({"output": str(args.output), "layers": len(report["layers"]),
                      "sha256": report["psd_sha256"]}))
