"""Assemble newly generated fox-mage candidate parts for review only.

The script never extracts source pixels. It crops transparent padding from
newly generated candidate assets, places them by the reviewed stage-2 contract,
and writes contact/comparison previews plus a placement manifest.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png"
OUT = ROOT / "outputs/generated/fox_mage/reference_first_v1"
ALPHA = OUT / "step_02_candidates/alpha"

HEAD_ROOT_IDS = {
    "head_face_base",
    "ear_viewer_left",
    "ear_viewer_right",
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    "face_eye_core_viewer_left",
    "face_eye_core_viewer_right",
    "face_mouth_upper",
}
HEAD_ROOT_ORDER = (
    "head_face_base",
    "ear_viewer_left",
    "ear_viewer_right",
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    "face_eye_core_viewer_left",
    "face_eye_core_viewer_right",
    "face_mouth_upper",
)
HEAD_HAIR_ORDER = (
    "hair_back",
    "body_full_attached_neck",
    "ear_viewer_left",
    "ear_viewer_right",
    "head_face_base",
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    "face_eye_core_viewer_left",
    "face_eye_core_viewer_right",
    "face_mouth_upper",
    "hair_side_viewer_left",
    "hair_side_viewer_right",
    "hair_front_fringe",
)
HEAD_ROOT_CONTRACT = {
    "eye_midpoint": [444.023, 286.33],
    "eye_span": 75.862,
    "chin": [443.397, 361.483],
    # The blank generated face is placed from the detailed cheek/jaw trace:
    # raw alpha scale 0.187, origin (348.19, 142.0).  This gives 1.99 px RMS
    # edge error across the reviewed cheek/jaw path before facial parts are
    # added.  It is a geometry placement, not a rectangular face crop.
    "head_face_target_box": [377, 184, 510, 364],
    "ear_root_policy": "separate_non_human_ears_overlap_the_scalp_silhouette",
}

# This data is persisted with the generated-part manifest so later refreshes
# cannot silently revert to bbox stretching, a crown-only rear rim, or outer-
# silhouette side locks.  It is the character-specific application of the
# repository-wide front/back construction contract.
FRONT_BACK_GENERATION_RULES = {
    "view": "front_camera",
    "back_core": {
        "required": True,
        "front_view_filled_mass": True,
        "forbid_face_shaped_alpha_hole": True,
        "forbid_anatomy": ["face", "ear", "neck", "clothing", "features", "front_bang"],
        "shared_parting_anchor": [443, 183],
        "value_relation_to_front": "same_hue_slightly_darker_rear_mass",
        "highlight_relation_to_front": "same_root_to_tip_flow",
    },
    "front_bang": {
        "required": True,
        "shared_parting_anchor": [443, 183],
        "uniform_scale_only": True,
        "outer_inset_px": 8,
        "crown_overlap_lift_px": 16,
        "forbid_anatomy": ["skin", "brow", "lash", "eye", "ear", "neck", "body", "accessory"],
    },
    "side_face_frame": {
        "root_policy": "fringe_underlap_to_temple_to_cheek_to_lower_tip",
        "forbid_outer_silhouette_anchor": True,
        "retain_full_tip": True,
        "form_policy": "independent_tapered_face_frame_panel",
        "root_width_policy": "visible_width_under_fringe_or_at_temple_root",
        "contour_policy": "one_outer_volume_curve_plus_one_inner_skin_curve",
        "tip_policy": "smooth_taper_with_source_guided_free_end_curl",
        "reject_forms": ["straight_vertical_strip", "parallel_line_pair", "rectangular_crop"],
        "symmetric_pair_policy": "one_generated_asset_may_be_mirrored_with_uniform_scale",
    },
    "review_previews": [
        "back_core_isolation",
        "front_side_contact_sheet",
        "source_face_zoom_comparison",
        "front_and_side_hidden_motion_review",
    ],
}

# This is a construction plan, not an assertion that every artwork candidate
# is acceptable.  It makes the required rear mass and the missing fringe
# explicit so assembly cannot silently substitute side locks for back hair.
HAIR_CONSTRUCTION_CONTRACT = {
    "$schema": "schemas/hair_construction_contract.schema.json",
    "archetype": "short_layered_fox_bob",
    "front_back_generation_rules": FRONT_BACK_GENERATION_RULES,
    "layers": [
        {
            "id": "hair_back",
            "role": "back_core",
            "depth": "back",
            "parent": "HeadRoot",
            "root_anchor": [443, 151],
            "ownership": "skull_behind",
            "underlaps": ["head_face_base", "body_full_attached_neck"],
            "required": True,
            "identity_lock": True,
            "review_state": "candidate_review",
        },
        {
            "id": "hair_crown_connector",
            "role": "crown_connector",
            "depth": "front",
            "parent": "HeadRoot",
            "root_anchor": [443, 183],
            "ownership": "forehead_crossing",
            "underlaps": ["hair_front_fringe"],
            "required": False,
            "identity_lock": True,
            "review_state": "integrated_into_front_bang_candidate",
        },
        {
            "id": "hair_front_fringe",
            "role": "front_bang",
            "depth": "frontmost",
            "parent": "HeadRoot",
            "root_anchor": [443, 183],
            "ownership": "forehead_crossing",
            "underlaps": [],
            "required": True,
            "identity_lock": True,
            "review_state": "candidate_review",
        },
        {
            "id": "hair_side_viewer_left",
            "role": "side_face_frame",
            "depth": "front",
            "parent": "HeadRoot",
            "root_anchor": [354, 229],
            "ownership": "fringe_underlap_to_temple_to_cheek_to_lower_tip",
            "underlaps": ["hair_front_fringe", "body_full_attached_neck"],
            "required": True,
            "identity_lock": True,
            "review_state": "candidate_review",
        },
        {
            "id": "hair_side_viewer_right",
            "role": "side_face_frame",
            "depth": "front",
            "parent": "HeadRoot",
            "root_anchor": [533, 229],
            "ownership": "fringe_underlap_to_temple_to_cheek_to_lower_tip",
            "underlaps": ["hair_front_fringe", "body_full_attached_neck"],
            "required": True,
            "identity_lock": True,
            "review_state": "candidate_review",
        },
    ],
    "identity_locks": {
        "parting": "high center part between fox-ear roots with asymmetric wispy fringe",
        "back_silhouette": "compact jaw-to-upper-neck layered bob behind the ears",
        "frontier_to_skin": "individual tapered hair-to-forehead tips; brow and lash exclusion",
        "signature_locks": ["viewer_left fuller temple lock", "viewer_right narrow temple lock"],
    },
}


PART_SPECS = [
    ("tail", "025_tail.png", (536, 902, 868, 1438), 25),
    # The body carries the neck. Its visible neck begins at y=373 at the
    # previous placement, while the locked jaw ends at y=361, so lift it 11 px
    # to create a small hidden overlap rather than a transparent seam.
    # The body includes a wand on the viewer-left, so its visible bounding box
    # is not its anatomical center.  Shift the placement from the reviewed
    # neck center (x=443.5), never from the full-body alpha bounds.
    ("body_full_attached_neck", "020_body_full_attached_neck.png", (51, 291, 754, 1734), 30),
    # The current hair layers are all new generated assets.  The previous
    # whole-head hair candidates stay rejected and are never placed again.
    # Source-followed head-hair geometry.  The back mass must remain visible
    # outside the independently layered fox ears, rather than collapsing into
    # a narrow arch between them.
    # A back core is a filled underpainting.  Head/ear layers mask its center;
    # the asset itself must never use a face-shaped transparent cutout.
    ("hair_back", "010_hair_back_core_v12_front_view.png", (287, 124, 600, 397), 20),
    # Skin base owns face contour plus immutable skin rendering: cheek blush
    # and soft nose-plane shading. Fox ears and movable facial features stay
    # separate.
    ("ear_viewer_left", "015_016_ears_pair_atlas.png", (295, 48, 439, 226), 45, "left"),
    ("ear_viewer_right", "015_016_ears_pair_atlas.png", (450, 48, 594, 226), 46, "right"),
    ("head_face_base", "062_head_face_base_v16.png", (377, 184, 510, 364), 50),
    # These individual assets originate in the newly generated face atlas.
    # Their boxes are measured from the source landmark guide, then placed
    # separately so eye, brow, nose, and mouth can each be rigged.
    # Facial art uses the measured source bounds directly. Unlike hair, these
    # small parts must not keep spare padding by aspect-fit scaling: a two-pixel
    # drift is visible at face zoom and accumulates across the eye stack.
    ("face_brow_viewer_left", "face_brow_viewer_left_v5.png", (376, 251, 427, 261), 61),
    ("face_brow_viewer_right", "face_brow_viewer_right_v5.png", (459, 251, 510, 262), 62),
    # Static open eyes include their upper lids. Blinking lids will be a
    # separate next-stage generation from this same guide, not reused v1 art.
    ("face_eye_core_viewer_left", "face_eye_core_viewer_left_v7.png", (385, 272, 425, 297), 63),
    ("face_eye_core_viewer_right", "face_eye_core_viewer_right_v7.png", (463, 272, 503, 296), 64),
    ("face_mouth_upper", "face_mouth_upper_v8.png", (430, 327, 458, 334), 71),
    # One generated temple lock is mirrored for this symmetric hairstyle. The
    # pair sits behind the foreground fringe, so its roots disappear under
    # that shared crown rather than floating over it.
    # This atlas's top-right cell includes a small crown connector and the
    # forehead-crossing fringe as one newly generated material.  It belongs
    # above face features but below the separate cheek-frame locks.
    # User-selected generated front-hair candidate.  Keep the asset's aspect
    # ratio and place it from the reviewed crown midpoint; never substitute a
    # different generated fringe merely because it is smaller.
    # The selected front art has a 1.173 visible aspect ratio.  Match it to
    # the back core's 313 px crown width and lift the shared parting root so
    # the two masses describe one head instead of two nested wigs.
    # Sideburn roots begin beside the temple/ear line, not at the outside
    # crown. Their lower tips stop at the reference's jaw-to-collar zone.
    # These are sideburn locks: they sit immediately beside the cheek/jaw,
    # not on the outside hair silhouette.
    ("hair_side_viewer_left", "090_hair_side_single_v10.png", (354, 270, 406, 480), 75, "mirror"),
    ("hair_side_viewer_right", "090_hair_side_single_v10.png", (481, 270, 533, 480), 76),
    ("hair_front_fringe", "080_hair_front_user_selected_v19.png", (287, 135, 599, 401), 80),
]

PART_RIG_METADATA = {
    "hair_back": {
        "parent_deformer": "Head",
        "pivot_policy": "crown_center_with_nape_underlap",
        "hair_role": "back_core",
        "depth": "back",
        "source_view": "front_camera_under_head",
        "contains_non_human_ear": False,
    },
    "ear_viewer_left": {
        "parent_deformer": "Head",
        "pivot_policy": "independent_ear_root_viewer_left",
        "contains_non_human_ear": True,
    },
    "ear_viewer_right": {
        "parent_deformer": "Head",
        "pivot_policy": "independent_ear_root_viewer_right",
        "contains_non_human_ear": True,
    },
    "head_face_base": {
        "parent_deformer": "Head",
        "pivot_policy": "reviewed_head_center",
        "contains_non_human_ear": False,
    },
    "face_brow_viewer_left": {
        "parent_deformer": "Head",
        "pivot_policy": "brow_midpoint",
        "contains_non_human_ear": False,
    },
    "face_brow_viewer_right": {
        "parent_deformer": "Head",
        "pivot_policy": "brow_midpoint",
        "contains_non_human_ear": False,
    },
    "face_eye_core_viewer_left": {
        "parent_deformer": "Head",
        "pivot_policy": "eye_core_center",
        "contains_non_human_ear": False,
    },
    "face_eye_core_viewer_right": {
        "parent_deformer": "Head",
        "pivot_policy": "eye_core_center",
        "contains_non_human_ear": False,
    },
    "face_mouth_upper": {
        "parent_deformer": "Head",
        "pivot_policy": "mouth_upper_center",
        "contains_non_human_ear": False,
    },
    "hair_side_viewer_left": {
        "parent_deformer": "Head",
        "pivot_policy": "viewer_left_temple_root",
        "hair_role": "side_face_frame",
        "depth": "front",
        "contains_non_human_ear": False,
        "mirror_source_part": "hair_side_viewer_left",
        "mirrored_from_single_generated_asset": True,
    },
    "hair_side_viewer_right": {
        "parent_deformer": "Head",
        "pivot_policy": "viewer_right_temple_root",
        "hair_role": "side_face_frame",
        "depth": "front",
        "contains_non_human_ear": False,
        "mirror_source_part": "hair_side_viewer_left",
        "mirrored_from_single_generated_asset": False,
    },
    "hair_front_fringe": {
        "parent_deformer": "Head",
        "pivot_policy": "reviewed_crown_parting",
        "hair_role": "front_bang_with_crown_connector",
        "depth": "front",
        "contains_non_human_ear": False,
    },
}

# Hair candidates are never stretched into a target rectangle.  The selected
# fringe takes its *single* scale from the already-placed back-core width.
# Its visible crown begins lower than its transparent asset bounds, so a
# reviewed vertical lift is recorded separately. This keeps the aspect ratio
# intact while the front crown properly overlaps the rear crown silhouette.
UNIFORM_HAIR_PLACEMENT = {
    "hair_front_fringe": {
        "match_outer_bounds_of": "hair_back",
        # Keep a narrow 8 px back-hair rim at each outer edge. The same
        # scale applies to width and height, never a vertical-only squeeze.
        "outer_inset_px": 8,
        # Measured after the uniform inset: the front crown begins at this
        # lift and leaves a roughly 8 px rear-crown reveal between the ears.
        "crown_overlap_lift_px": 16,
    },
}

# Face details retain their source-followed centers when resized.  The eyes
# need a small, symmetric enlargement; never enlarge one eye independently.
PART_UNIFORM_SCALE = {
    "face_eye_core_viewer_left": 1.12,
    "face_eye_core_viewer_right": 1.12,
}

# The skin base has its own jaw-derived alignment. Symmetric generated side
# locks are positioned by their shared target boxes and mirrored in-process.
PART_POSITION_OFFSETS = {
    # The source jaw trace is one pixel to the viewer-right of the generated
    # skin-base contour through the cheek-to-chin run. Moving only the skin
    # silhouette fixes that contour without shrinking the face away from the
    # separately locked eye centers or the neck center anchor.
    # Its alpha chin tip was y=363 while the source chin anchor is y=361.5.
    # Lift the skin base by two pixels; facial feature centers remain locked
    # to their independently measured source landmarks.
    "head_face_base": (1, -2),
}
def crop_visible(path: Path, half: str | None = None) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    if half == "left":
        image = image.crop((0, 0, image.width // 2, image.height))
    elif half == "right":
        image = image.crop((image.width // 2, 0, image.width, image.height))
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError(f"No visible pixels in {path}")
    return image.crop(bbox)


def fit_to_box(
    image: Image.Image,
    box: tuple[int, int, int, int],
    *,
    exact_bounds: bool = False,
) -> tuple[Image.Image, tuple[int, int]]:
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if exact_bounds:
        return image.resize((width, height), Image.Resampling.LANCZOS), (x0, y0)
    scale = min(width / image.width, height / image.height)
    resized = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
    x = x0 + (width - resized.width) // 2
    y = y0 + (height - resized.height) // 2
    return resized, (x, y)


def contact_sheet(parts: list[tuple[str, Image.Image]]) -> Image.Image:
    cell_w, cell_h = 240, 270
    columns = 4
    rows = (len(parts) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * cell_w, rows * cell_h + 42), "#161b22")
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 13), "STEP 02 / GENERATED CANDIDATE PARTS - SOURCE PIXELS NOT USED", fill="#e8edf2")
    for index, (part_id, image) in enumerate(parts):
        x = (index % columns) * cell_w
        y = 42 + (index // columns) * cell_h
        preview = image.copy()
        preview.thumbnail((cell_w - 24, cell_h - 48), Image.Resampling.LANCZOS)
        checker = Image.new("RGBA", (cell_w - 12, cell_h - 30), "#252c35")
        sheet.alpha_composite(checker, (x + 6, y + 22))
        sheet.alpha_composite(preview, (x + (cell_w - preview.width) // 2, y + 32 + (cell_h - 62 - preview.height) // 2))
        draw.text((x + 10, y + 5), part_id, fill="#d8e0e7")
    return sheet


def write_active_face_parts_preview(placed_parts: dict[str, tuple[Image.Image, tuple[int, int]]]) -> None:
    """Make the active face art and version selection visible at a glance."""
    active = (
        ("SKIN + BLUSH / v16", "head_face_base"),
        ("BROW L / v5", "face_brow_viewer_left"),
        ("BROW R / v5", "face_brow_viewer_right"),
        ("EYE L / v7", "face_eye_core_viewer_left"),
        ("EYE R / v7", "face_eye_core_viewer_right"),
        ("MOUTH / v8", "face_mouth_upper"),
    )
    cell_w, cell_h = 180, 220
    sheet = Image.new("RGBA", (cell_w * len(active), cell_h + 46), "#161b22")
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 13), "ACTIVE FACE SET / skin base v16 has baked blush + nose shade; brows v5, high-detail eyes v7, shaded mouth v8", fill="#e8edf2")
    for index, (label, part_id) in enumerate(active):
        image, _ = placed_parts[part_id]
        x = index * cell_w
        sheet.alpha_composite(Image.new("RGBA", (cell_w - 12, cell_h - 26), "#27313b"), (x + 6, 40))
        scale = min((cell_w - 30) / image.width, (cell_h - 68) / image.height)
        preview = image.resize(
            (max(1, round(image.width * scale)), max(1, round(image.height * scale))),
            Image.Resampling.NEAREST,
        )
        sheet.alpha_composite(preview, (x + (cell_w - preview.width) // 2, 66 + (cell_h - 92 - preview.height) // 2))
        draw.text((x + 10, 47), label, fill="#d8e0e7")
    sheet.save(OUT / "step_02d_active_face_parts_v7.png")


def write_head_root_preview(source: Image.Image, placed_parts: dict[str, tuple[Image.Image, tuple[int, int]]]) -> None:
    """Show the locked face/ear root before any hair is promoted."""
    crop = (260, 40, 640, 510)
    x0, y0, x1, y1 = crop
    reference = source.crop(crop)
    candidate = Image.new("RGBA", source.size, (0, 0, 0, 0))
    for part_id in HEAD_ROOT_ORDER:
        image, xy = placed_parts[part_id]
        candidate.alpha_composite(image, xy)
    candidate_crop = candidate.crop(crop)
    candidate_background = Image.new("RGBA", candidate_crop.size, "#f8f5f0")
    candidate_background.alpha_composite(candidate_crop)
    scale = 2
    left = reference.resize((reference.width * scale, reference.height * scale), Image.Resampling.LANCZOS)
    right = candidate_background.resize(left.size, Image.Resampling.LANCZOS)
    board = Image.new("RGBA", (left.width * 2, left.height + 40), "#161b22")
    board.alpha_composite(left, (0, 40))
    board.alpha_composite(right, (left.width, 40))
    draw = ImageDraw.Draw(board)
    draw.text((12, 12), "SOURCE / HEAD ROOT REFERENCE", fill="#f1f4f6")
    draw.text((left.width + 12, 12), "HEAD + EARS + SEPARATE FACE PARTS / HAIR OMITTED", fill="#f1f4f6")
    for offset_x in (0, left.width):
        eye_x = round((HEAD_ROOT_CONTRACT["eye_midpoint"][0] - x0) * scale) + offset_x
        eye_y = round((HEAD_ROOT_CONTRACT["eye_midpoint"][1] - y0) * scale) + 40
        chin_x = round((HEAD_ROOT_CONTRACT["chin"][0] - x0) * scale) + offset_x
        chin_y = round((HEAD_ROOT_CONTRACT["chin"][1] - y0) * scale) + 40
        draw.line((eye_x - 78, eye_y, eye_x + 78, eye_y), fill="#38d7d4", width=2)
        draw.ellipse((chin_x - 4, chin_y - 4, chin_x + 4, chin_y + 4), fill="#ffcf5a")
    board.save(OUT / "step_03a_head_root_alignment.png")
    (OUT / "head_root_contract.json").write_text(
        json.dumps(HEAD_ROOT_CONTRACT, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def write_head_hair_preview(source: Image.Image, placed_parts: dict[str, tuple[Image.Image, tuple[int, int]]]) -> None:
    """Show all current head and hair candidates in their actual z-order."""
    crop = (260, 40, 640, 510)
    x0, y0, x1, y1 = crop
    reference = source.crop(crop)
    candidate = Image.new("RGBA", source.size, (0, 0, 0, 0))
    for part_id in HEAD_HAIR_ORDER:
        image, xy = placed_parts[part_id]
        candidate.alpha_composite(image, xy)
    candidate_crop = candidate.crop(crop)
    candidate_background = Image.new("RGBA", candidate_crop.size, "#f8f5f0")
    candidate_background.alpha_composite(candidate_crop)
    scale = 2
    left = reference.resize((reference.width * scale, reference.height * scale), Image.Resampling.LANCZOS)
    right = candidate_background.resize(left.size, Image.Resampling.LANCZOS)
    board = Image.new("RGBA", (left.width * 2, left.height + 40), "#161b22")
    board.alpha_composite(left, (0, 40))
    board.alpha_composite(right, (left.width, 40))
    draw = ImageDraw.Draw(board)
    draw.text((12, 12), "SOURCE / HEAD + HAIR REFERENCE", fill="#f1f4f6")
    draw.text((left.width + 12, 12), "HEAD + STRUCTURED BACK / FRONT / SIDE HAIR / REVIEW CANDIDATE", fill="#f0c674")
    board.save(OUT / "step_03c_head_hair_assembly.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    source = Image.open(SOURCE).convert("RGBA")
    canvas = Image.new("RGBA", source.size, (0, 0, 0, 0))
    placements = []
    contact_parts = []
    placed_parts: dict[str, tuple[Image.Image, tuple[int, int]]] = {}

    for spec in sorted(PART_SPECS, key=lambda item: item[3]):
        part_id, filename, target, z_order, *optional_half = spec
        variant = optional_half[0] if optional_half else None
        part = crop_visible(ALPHA / filename, variant if variant in {"left", "right"} else None)
        if variant == "mirror":
            part = ImageOps.mirror(part)
        contact_parts.append((part_id, part))
        # The reviewed head/cheek contour is a locked full-face contract. It
        # must use its measured bounds just like small facial overlays; aspect
        # fitting the source atlas would shrink the jaw and detach it from the
        # neck axis.
        uniform = UNIFORM_HAIR_PLACEMENT.get(part_id)
        applied_uniform_scale = None
        crown_overlap_lift = 0
        if uniform:
            match_id = uniform["match_outer_bounds_of"]
            matched_image, matched_xy = placed_parts[match_id]
            outer_inset = uniform.get("outer_inset_px", 0)
            target_width = matched_image.width - outer_inset * 2
            scale = target_width / part.width
            applied_uniform_scale = scale
            placed = part.resize(
                (round(part.width * scale), round(part.height * scale)),
                Image.Resampling.LANCZOS,
            )
            # One scale only. The front asset has a lower visible crown than
            # its alpha bounds, so lift the whole unwarped layer by the
            # reviewed amount to cover the rear crown between the ear roots.
            crown_overlap_lift = uniform.get("crown_overlap_lift_px", 0)
            xy = (
                matched_xy[0] + outer_inset,
                matched_xy[1] - crown_overlap_lift,
            )
        else:
            placed, xy = fit_to_box(
                part,
                target,
                exact_bounds=part_id.startswith("face_") or part_id == "head_face_base",
            )
        part_uniform_scale = PART_UNIFORM_SCALE.get(part_id, 1.0)
        if part_uniform_scale != 1.0:
            width = round(placed.width * part_uniform_scale)
            height = round(placed.height * part_uniform_scale)
            # Preserve the landmark-derived part center as the visible size
            # changes, so an enlarged eye does not drift toward the nose.
            xy = (
                xy[0] - (width - placed.width) // 2,
                xy[1] - (height - placed.height) // 2,
            )
            placed = placed.resize((width, height), Image.Resampling.LANCZOS)
        position_offset = PART_POSITION_OFFSETS.get(part_id, (0, 0))
        xy = (xy[0] + position_offset[0], xy[1] + position_offset[1])
        canvas.alpha_composite(placed, xy)
        placed_parts[part_id] = (placed, xy)
        placements.append({
            "id": part_id,
            "file": (ALPHA / filename).relative_to(ROOT).as_posix(),
            "source_references": [
                "outputs/generated/fox_mage/source/fox_mage_base_a_pose_front.png",
                "outputs/generated/fox_mage/source/fox_mage_setting_sheet.png",
            ],
            "material_origin": (
                "generated_feature_atlas_cell_isolation"
                if part_id.startswith("face_")
                else "reference_guided_new_generation"
            ),
            "source_pixel_reuse": False,
            "source_extraction_used_for_final_art": False,
            "occluded_region_policy": "newly_drawn_or_generated",
            "target_box": list(target),
            "placed_top_left": list(xy),
            "placed_size": [placed.width, placed.height],
            "uniform_scale": applied_uniform_scale,
            "part_uniform_scale": part_uniform_scale,
            "outer_inset_px": uniform.get("outer_inset_px", 0) if uniform else 0,
            "crown_overlap_lift_px": crown_overlap_lift,
            "position_offset_px": list(position_offset),
            "z_order": z_order,
            "review_state": "candidate_review",
            **PART_RIG_METADATA.get(part_id, {
                "parent_deformer": "Head" if part_id.startswith("hair_") else "Body",
                "pivot_policy": "reviewed_part_anchor",
                "contains_non_human_ear": False,
            }),
        })

    canvas.save(OUT / "step_03_assembled_candidate.png")
    contact_sheet(contact_parts).save(OUT / "step_02_candidate_review.png")
    write_active_face_parts_preview(placed_parts)
    write_head_root_preview(source, placed_parts)
    write_head_hair_preview(source, placed_parts)

    scale = 0.42
    left = source.resize((round(source.width * scale), round(source.height * scale)), Image.Resampling.LANCZOS)
    right = canvas.resize(left.size, Image.Resampling.LANCZOS)
    comparison = Image.new("RGBA", (left.width * 2, left.height + 34), "#161b22")
    comparison.alpha_composite(left, (0, 34))
    comparison.alpha_composite(right, (left.width, 34))
    draw = ImageDraw.Draw(comparison)
    draw.text((12, 10), "SOURCE REFERENCE", fill="#f1f4f6")
    draw.text((left.width + 12, 10), "STEP 03 / GENERATED PART ASSEMBLY", fill="#f1f4f6")
    comparison.save(OUT / "step_03_source_comparison.png")

    manifest = {
        "version": "fox_mage_reference_first_v1",
        "character": "fox_mage",
        "head_root_status": "locked_before_hair_assembly",
        "assembly_status": "active_preview_hair_back_v12_front_user_selected_v19_symmetric_side_v10_pending_stage_03_validation",
        "active_hair_set": {
            "hair_back": "010_hair_back_core_v12_front_view.png",
            "hair_front_fringe": "080_hair_front_user_selected_v19.png",
            "hair_side_pair": "090_hair_side_single_v10.png (viewer-right mirrored from the same generated asset)",
        },
        "front_back_generation_rules": FRONT_BACK_GENERATION_RULES,
        "accepted_final_live2d_parts": False,
        "reason": "Geometry, provenance, and visible-continuity validation must pass before promotion.",
        "rejected_candidate_sets": [
            "independent_hair_v1: side locks became long and merged with head mass",
            "independent_hair_v2: side slots still contained head-scale hair mass",
            "hair_atlas_v3: coherent palette but front/side ownership and head-scale match still fail",
            "body_v7_v8_v11: neck continuity improved but the generated outfit drifted from the locked source silhouette",
            "head_face_v9: fringe occluded the facial features and produced invalid multi-face detection",
        ],
        "hair_construction_contract": HAIR_CONSTRUCTION_CONTRACT,
        "placements": placements,
        "previews": {
            "head_root_alignment": (OUT / "step_03a_head_root_alignment.png").relative_to(ROOT).as_posix(),
            "head_hair_assembly": (OUT / "step_03c_head_hair_assembly.png").relative_to(ROOT).as_posix(),
            "isolated_face_features": (OUT / "step_02b_isolated_face_features.png").relative_to(ROOT).as_posix(),
            "detailed_face_parts": (OUT / "step_02c_detailed_face_parts.png").relative_to(ROOT).as_posix(),
            "active_face_parts": (OUT / "step_02d_active_face_parts_v7.png").relative_to(ROOT).as_posix(),
            "detailed_face_placement": (OUT / "step_03d_detailed_face_placement.png").relative_to(ROOT).as_posix(),
            "stage_02_candidate_review": (OUT / "step_02_candidate_review.png").relative_to(ROOT).as_posix(),
            "stage_03_assembled_candidate": (OUT / "step_03_assembled_candidate.png").relative_to(ROOT).as_posix(),
            "stage_03_source_comparison": (OUT / "step_03_source_comparison.png").relative_to(ROOT).as_posix(),
        },
    }
    (OUT / "candidate_part_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "hair_construction_contract.json").write_text(
        json.dumps(HAIR_CONSTRUCTION_CONTRACT, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    preview_dir = ROOT / "outputs/live2d/fox_mage_reference_first_v1_preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    cache = "?hair-set=v12-front-user-v19-inner-sideburn-v31-eye-scale-v23-chin-height-v27"
    html = """<!doctype html><html lang=\"en\"><meta charset=\"utf-8\"><title>Fox Mage Reference-First Preview</title><style>body{margin:0;background:#10151b;color:#e9eef2;font:15px system-ui;padding:20px}h1{margin:0 0 6px}p{color:#aab7c2}.status{color:#f0c674}main{display:grid;gap:20px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}section{background:#171d24;padding:12px;border:1px solid #2c3742}img{width:100%;height:auto;background:#252c35;display:block}small{color:#83d6c8}</style><h1>Fox Mage: Reference-First Assembly</h1><p class=\"status\">Stage 3 requires geometry, provenance, and visible-continuity validation before promotion.</p><main><section><h2>0. Active Face Set (v7 / v5 / v6)</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02d_active_face_parts_v7.png\"></section><section><h2>0a. Detailed Face Placement Audit</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_03d_detailed_face_placement.png\"></section><section><h2>0b. Head + Separate Face Parts</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_03a_head_root_alignment.png\"></section><section><h2>1. Face Analysis</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_01_face_analysis.png\"></section><section><h2>2. Part Contract</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02_part_contract.png\"></section><section><h2>2b. Legacy Face Candidates</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02b_isolated_face_features.png\"></section><section><h2>2c. Detailed Face Rig Parts</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02c_detailed_face_parts.png\"></section><section><h2>2. Generated Candidates</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_02_candidate_review.png\"></section><section><h2>3. Source Comparison</h2><img src=\"../../generated/fox_mage/reference_first_v1/step_03_source_comparison.png\"></section></main>"""
    html = html.replace('.png\"', '.png' + cache + '\"')
    html = html.replace(
        '<section><h2>2. Part Contract</h2>',
        '<section><h2>1b. Detailed Cheek / Jaw Guide</h2><img src="../../generated/fox_mage/reference_first_v1/step_01b_source_jaw_contour.png"></section><section><h2>2. Part Contract</h2>',
    ).replace(
        '</section></main>',
        '</section><section><h2>3b. Head / Jaw Geometry</h2><img src="../../generated/fox_mage/reference_first_v1/step_03b_head_jaw_alignment.png"></section><section><h2>3c. Head + Hair Placement</h2><img src="../../generated/fox_mage/reference_first_v1/step_03c_head_hair_assembly.png"></section></main>',
        1,
    )
    (preview_dir / "index.html").write_text(html, encoding="utf-8")
    print(json.dumps({"assembly": str(OUT / "step_03_assembled_candidate.png"), "comparison": str(OUT / "step_03_source_comparison.png"), "preview": str(preview_dir / "index.html")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
