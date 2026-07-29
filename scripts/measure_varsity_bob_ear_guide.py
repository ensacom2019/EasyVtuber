"""Record source-reviewed ear placement without treating hair occlusion as anatomy."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "ear_anchor_measurement_v2.json"


EARS = {
    "viewer_left_character_right": {
        "visible_outer": [
            [362.113, 229.629], [358, 231], [355, 236], [355, 243],
            [357, 250], [361, 256], [367, 260], [372, 262], [376, 260],
        ],
        "hidden_upper_outer_estimate": [
            [362.113, 229.629], [356, 227], [353, 221], [354, 215],
            [359, 209], [365, 208], [371, 212], [375, 219], [377, 228],
        ],
        "inner_fold": [[359, 237], [360, 243], [363, 249], [367, 254]],
        "face_attachment": [[362.113, 229.629], [376, 260]],
        "anatomical_bbox_estimate": [353, 208, 377, 262],
        "visible_bbox": [355, 230, 376, 262],
        "pivot_candidate": [365, 235],
        "lobe_detail_reference": [367, 254],
        "occlusion": "upper half remains behind viewer-left side hair",
    },
    "viewer_right_character_left": {
        "visible_outer": [
            [499, 203], [503, 201], [507, 202], [510, 204], [512, 208],
            [513, 214], [513, 220], [512, 225], [511, 230], [509, 235],
            [506, 240], [502, 245], [498, 248], [494, 250], [490, 250],
            [487, 248],
        ],
        "hidden_upper_outer_estimate": [],
        "hidden_root_connection": [[499, 203], [496, 207], [494, 211], [495.662, 214.222]],
        "inner_fold": [[501, 215], [504, 210], [507, 208], [510, 211], [511, 216], [510, 221], [508, 225], [505, 228], [502, 232], [500, 237]],
        "face_attachment": [[495.662, 214.222], [494, 219], [492, 225], [490, 231], [488, 238], [486, 245], [484, 250]],
        "anatomical_bbox_estimate": [484, 201, 513, 250],
        "visible_bbox": [487, 201, 513, 250],
        "pivot_candidate": [500, 225],
        "lobe_detail_reference": [499, 244],
        "occlusion": "top attachment is slightly covered by viewer-right side hair",
    },
}


def main() -> None:
    payload = {
        "version": "varsity_bob_ear_anchor_measurement_v2_viewer_right_pixel_traced_candidate",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "coordinate_origin": "source image upper-left",
        "method": "source-inked visible silhouettes; viewer-right outer edge is sampled from the skin-to-hair boundary row by row, while its face attachment and hidden root connection are stored separately",
        "face_roll_degrees": -5.351,
        "naming": "viewer side first; character side second",
        "ears": EARS,
        "rig_policy": {
            "parent": "head_face_base",
            "recommended_parts": ["ear_viewer_left", "ear_viewer_right"],
            "z_order": "above head_face_base skin, below side and front hair",
            "reason": "separate ear deformers preserve hair occlusion and head-angle depth",
        },
        "review_status": "candidate_pending_visual_overlay_review",
        "previous_candidate": "ear_anchor_measurement_v1 rejected for an oversized viewer-right outline and mixed outer/attachment paths",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
