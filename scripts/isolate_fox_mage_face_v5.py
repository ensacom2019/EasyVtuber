"""Split the accepted v5 generated facial atlases into transparent rig parts.

The atlases are new source-guided generation on chroma key, never source crops.
Connected alpha components identify each deliberately isolated atlas cell.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
ALPHA = ROOT / "outputs/generated/fox_mage/reference_first_v1/step_02_candidates/alpha"
PADDING = 4

SPECS = (
    ("054_eye_atlas_v5.png", [
        ("face_eye_core_viewer_left_v5.png", (364, 382, 246, 114)),
        ("face_eye_core_viewer_right_v5.png", (1162, 382, 246, 114)),
    ]),
    ("055_brow_atlas_v5.png", [
        ("face_brow_viewer_left_v5.png", (312, 335, 249, 43)),
        ("face_brow_viewer_right_v5.png", (1216, 335, 248, 43)),
    ]),
    ("056_nose_mouth_atlas_v5.png", [
        ("face_nose_line_v5.png", (441, 740, 5, 13)),
        ("face_mouth_upper_v5.png", (398, 932, 91, 10)),
    ]),
    ("057_nose_mouth_atlas_v6.png", [
        ("face_nose_line_v6.png", (765, 450, 6, 18)),
        ("face_mouth_upper_v6.png", (705, 550, 126, 13)),
    ]),
    # v7 was selected from the high-detail pair for its iris texture and
    # continuous eye/lid silhouette. Brows and nose/mouth keep the smaller
    # reviewed v5/v6 candidates.
    ("058_face_detail_atlas_v7.png", [
        ("face_eye_core_viewer_left_v7.png", (164, 120, 362, 230)),
        ("face_eye_core_viewer_right_v7.png", (1009, 120, 363, 230)),
    ]),
    ("059_mouth_atlas_v8.png", [
        ("face_mouth_upper_v8.png", (699, 494, 133, 26)),
    ]),
    ("060_blush_atlas_v1.png", [
        ("face_blush_viewer_left_v1.png", (320, 373, 192, 115)),
        ("face_blush_viewer_right_v1.png", (1266, 375, 192, 112)),
    ]),
)


def main() -> None:
    for atlas_name, parts in SPECS:
        atlas = Image.open(ALPHA / atlas_name).convert("RGBA")
        for destination_name, (x, y, width, height) in parts:
            box = (
                max(0, x - PADDING),
                max(0, y - PADDING),
                min(atlas.width, x + width + PADDING),
                min(atlas.height, y + height + PADDING),
            )
            atlas.crop(box).save(ALPHA / destination_name)
    print("Wrote reviewed generated facial rig parts")


if __name__ == "__main__":
    main()
