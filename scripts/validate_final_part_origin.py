"""Reject source-extracted artwork from a final Live2D part manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED = {
    "material_origin": "reference_guided_new_generation",
    "source_pixel_reuse": False,
    "source_extraction_used_for_final_art": False,
    "occluded_region_policy": "newly_drawn_or_generated",
    "review_state": "approved",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON final-part manifest")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    parts = manifest.get("parts")
    errors: list[str] = []
    if not isinstance(parts, list) or not parts:
        errors.append("manifest must contain a non-empty parts array")
        parts = []

    if manifest.get("accepted_final_live2d_parts") is not True:
        errors.append("accepted_final_live2d_parts must be true")

    for index, part in enumerate(parts):
        identifier = part.get("id", f"parts[{index}]")
        for field, expected in REQUIRED.items():
            if part.get(field) != expected:
                errors.append(f"{identifier}: {field} must be {expected!r}, got {part.get(field)!r}")

    result = {"ok": not errors, "manifest": str(args.manifest), "errors": errors}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
