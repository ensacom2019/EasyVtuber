"""Record the source-inked eyebrow curves without promoting hair landmarks."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "workspace/source_character/varsity_bob/varsity_bob_source_v1.png"
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "brow_anchor_measurement_v3.json"

# The eyebrow is the dark stroke above the right eye. The previous v2 candidate
# was the upper-lid/eyelash curve and is intentionally rejected.
RIGHT_BROW = [[438.537, 199.331], [446, 196], [455, 193], [464.832, 190.306], [474, 190], [483, 191], [491.693, 191.547]]


def main() -> None:
    payload = {
        "version": "varsity_bob_brow_anchor_measurement_v3_source_inked_right_brow",
        "source": SOURCE,
        "method": "source-line review cross-checked against the detector's eyebrow landmarks; the near-eye upper-lid/eyelash curve is explicitly rejected",
        "rejected_upper_lid_eyelash_candidate": [[452, 205], [456, 204], [462, 202], [468, 201], [471, 201], [476, 202], [480, 202], [486, 202], [490, 203], [494, 204]],
        "recommended_right_brow": RIGHT_BROW,
        "review_status": "candidate_pending_visual_overlay_review",
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
