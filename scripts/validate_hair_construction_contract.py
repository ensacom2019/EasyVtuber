"""Block promotion when a hair assembly omits a required structural mass."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
CONTRACT_PATH = OUT / "hair_construction_contract.json"
ASSEMBLY_PATH = OUT / "candidate_part_manifest.json"


def main() -> int:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    assembly = json.loads(ASSEMBLY_PATH.read_text(encoding="utf-8"))
    layers = contract["layers"]
    placed_ids = {part["id"] for part in assembly["placements"]}

    back_core = [layer for layer in layers if layer["role"] == "back_core"]
    front_bang = [layer for layer in layers if layer["role"] == "front_bang"]
    required_layers = [layer for layer in layers if layer["required"]]
    checks = {
        "one_required_back_core": len(back_core) == 1 and back_core[0]["required"],
        "back_core_is_placed": bool(back_core) and back_core[0]["id"] in placed_ids,
        "back_core_is_behind_head": bool(back_core) and back_core[0]["depth"] == "back",
        "front_bang_is_declared": len(front_bang) == 1 and front_bang[0]["required"],
        "all_required_roots_are_recorded": all(len(layer["root_anchor"]) == 2 for layer in required_layers),
        "front_bang_is_review_ready": bool(front_bang) and front_bang[0]["review_state"] == "approved",
    }
    report = {
        "version": "hair_construction_contract_v1",
        "promotion_allowed": all(checks.values()),
        "checks": checks,
        "block_reason": (
            "Front-bang layer is not approved; no final Live2D promotion is allowed."
            if not checks["front_bang_is_review_ready"]
            else None
        ),
    }
    destination = OUT / "hair_construction_validation.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["promotion_allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
