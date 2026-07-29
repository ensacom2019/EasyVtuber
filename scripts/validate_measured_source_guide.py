"""Reject incomplete source guides before art generation or rigging begins."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_GROUPS = (
    "head_face_base",
    "face_features",
    "hair_back",
    "hair_front",
    "hair_side_left",
    "hair_side_right",
    "body_upper",
    "body_lower",
    "accessories",
)
REQUIRED_REVIEWS = ("full_overlay", "face_overlay", "upper_body_overlay", "lower_body_overlay")


def require(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("guide", type=Path)
    parser.add_argument("--allow-pending", action="store_true")
    args = parser.parse_args()

    guide = json.loads(args.guide.read_text(encoding="utf-8"))
    errors: list[str] = []

    require(guide.get("source"), "missing immutable source path", errors)
    require(len(guide.get("canvas", [])) == 2, "missing canvas dimensions", errors)

    face_frame = guide.get("face_frame", {})
    baselines = face_frame.get("source_baselines", {})
    require("roll_degrees" in face_frame, "missing measured face roll", errors)
    for name in ("eyes", "brows", "mouth"):
        require(len(baselines.get(name, [])) == 2, f"missing {name} source baseline", errors)
    require(len(face_frame.get("face_axis", [])) >= 2, "missing face axis", errors)

    groups = guide.get("groups", {})
    for name in REQUIRED_GROUPS:
        require(name in groups, f"missing semantic group: {name}", errors)

    review = guide.get("review", {})
    for name in REQUIRED_REVIEWS:
        require(bool(review.get(name)), f"missing review overlay: {name}", errors)
    require(review.get("status") == "approved" or args.allow_pending, "guide review is not approved", errors)

    acceptance = guide.get("acceptance", {})
    require(
        acceptance.get("artwork_generation") == "approved" or args.allow_pending,
        "artwork generation is blocked until guide acceptance",
        errors,
    )

    if errors:
        print("SOURCE GUIDE REJECTED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("SOURCE GUIDE ACCEPTED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
