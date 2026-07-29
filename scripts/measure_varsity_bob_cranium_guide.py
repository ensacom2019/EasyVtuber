"""Estimate the hidden cranium from the locked cheek and jaw contour."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "head_cranium_measurement_v4.json"

# Right cheek endpoint to left cheek endpoint, traversing the inferred scalp.
# The curve is intentionally asymmetric to preserve the reviewed face roll.
HIDDEN_CRANIUM = [
    [495.662, 214.222], [501, 190], [505, 188], [507, 173], [507, 158],
    [504, 143], [499, 129], [492, 116], [482, 104], [470, 95],
    [456, 88], [440, 84], [423, 82], [407, 84], [392, 89],
    [379, 97], [368, 107], [359, 120], [353, 135], [350, 151],
    [351, 168], [354, 185], [358, 202], [362.113, 229.629],
]


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    face = guide["groups"]["head_face_base"]["visible_face_contour"]
    if HIDDEN_CRANIUM[0] != face[-1] or HIDDEN_CRANIUM[-1] != face[0]:
        raise RuntimeError("Hidden cranium must attach to the locked face endpoints")
    full_boundary = [*face, *HIDDEN_CRANIUM[1:]]
    xs = [point[0] for point in full_boundary]
    ys = [point[1] for point in full_boundary]
    bbox = [min(xs), min(ys), max(xs), max(ys)]
    payload = {
        "version": "varsity_bob_head_cranium_measurement_v4_corrected_source_parting_reference",
        "source": guide["source"],
        "method": "locked cheek/jaw endpoints plus source-reviewed temple and ear spacing, extended to the visible parting vicinity and rotated with the measured face roll; the hair silhouette remains excluded",
        "classification": "hidden_anatomical_estimate_not_visible_hair_silhouette",
        "hidden_cranium_contour": HIDDEN_CRANIUM,
        "full_head_boundary": full_boundary,
        "bbox": bbox,
        "dimensions": {"width": bbox[2] - bbox[0], "height": bbox[3] - bbox[1]},
        "cranium_top": [423, 82],
        "visible_parting_reference": [441, 94],
        "cranium_roll_degrees": float(guide["face_frame"]["roll_degrees"]),
        "head_pivot_candidate": [430, 198],
        "confidence": 0.8,
        "previous_candidate": "head_cranium_measurement_v2 rejected by user as too large",
        "review_status": "candidate_pending_visual_overlay_review",
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
