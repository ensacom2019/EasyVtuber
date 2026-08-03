# Hair Generation and Rigging Standard

## Goal

Generate hair parts that are reusable for rigging, reassemble cleanly on the
source canvas, and remain recognizably the same character across later
costume, expression, and motion variants. This standard combines a universal
hair schema with a per-character hair template.

Source analysis, masks, and contours are planning and validation guides only.
Every promoted hair part is newly generated or redrawn art; it is never a
source crop or a removed-background extraction.

## Data Model: Universal Schema Plus Character Template

Use three layers of decisions.

1. **Universal schema** defines the slots and metadata every project
   understands.
2. **Hair archetype** activates a sensible starting subset of those slots.
3. **Character hair template** locks the approved split count, silhouette,
   signature strands, palette, anchors, pivots, and render order for one
   character.

The first approved decomposition creates the character template. Derived
versions inherit it and may change only an explicitly approved variation.

## Slot Taxonomy

Every hair part is classified by five independent tags instead of relying on a
fragile filename alone.

| Axis | Values |
| --- | --- |
| Position | `front`, `side_left`, `side_right`, `back`, `top`, `rear_lower` |
| Depth | `frontmost`, `front`, `middle`, `back`, `rearmost` |
| Function | `base`, `sub`, `connector`, `silhouette_support`, `motion_tip`, `decorative` |
| Form | `mass`, `bang`, `strand`, `tail`, `curl`, `bun`, `ahoge`, `panel` |
| Attachment | `head`, `ear_left`, `ear_right`, `accessory` |

Canonical IDs combine these roles, for example
`hair_front_front_base_bang_01` or
`hair_side_left_middle_motion_tip_strand_01`.

### Required Baseline Slots

All ordinary hairstyles begin with these four conceptual masses:

- `hair_back`
- `hair_side_viewer_left`
- `hair_side_viewer_right`
- `hair_front`

They may each contain approved numbered subparts. Do not add detail merely to
meet a count; add a part only when it has its own root, occlusion role,
silhouette value, or intended motion.

`hair_back` is not satisfied by a narrow top arch or by the two face-framing
side locks. It must be a separate skull-back mass that remains visibly
meaningful when all front/side hair is hidden. When a continuous side lock
passes behind an ear and then in front of the cheek, use two newly generated
layers (`side_root` and `side_face_frame`) with the same root contract instead
of pretending that one flat sprite has both depths.

### Conditional Slots

Enable only when supported by the source and character template:

- `hair_front_center`, `hair_front_left_01`, `hair_front_right_01`
- `hair_back_left_01`, `hair_back_right_01`, `hair_back_lower_01`
- `hair_side_viewer_left_01`, `hair_side_viewer_right_01`
- `ahoge_01`, `loose_hair_*`, `twin_tail_*`, `side_tail_*`, `bun_*`, `braid_*`
- `hair_inner_color_*`, `hair_highlight_*`, `hair_accessory_*`

Animal ears and tails are not hair slots: every non-human ear is an
independent left/right generated part, never a region inside `head_face_base`
or any hair sprite. Parent each ear to `Head`, anchor it at its skull root,
and record its own pivot, z-order, and hair-occlusion relationship. Human ears
may stay in the head base only when independent ear motion is intentionally
out of scope.

## Hair Analysis and Planning

### 1. Use Both Locked Source Resources

Use the front A-pose base for centered head geometry, parting location,
face-axis alignment, and root coordinates. Use the derived setting sheet for
the final hairstyle, color structure, highlights, accessories, and signature
strands. A disagreement requires correcting or regenerating the setting sheet
from the locked base before part generation.

### 2. Build Hair Evidence Maps

Generate analysis-only maps for:

- overall hair silhouette and outer contour;
- scalp/parting and each root attachment;
- hair-versus-skin boundary around forehead, non-human ear roots, jaw, and
  neck;
- dark source-ink paths, retaining only crown-connected paths;
- strand flow from root to tip;
- occlusion relationships and intended depth;
- accessory, ear, face-feature, skin, neck, clothing, and background
  exclusion regions.

Face features are explicit exclusions. A dark brow or lash is not hair merely
because it is close to a fringe edge. User markings define a search corridor,
not final geometry.

### 3. Choose an Archetype and Detail Density

Classify the hairstyle before creating slots, for example `short_bob`,
`short_messy`, `medium_straight`, `long_straight`, `long_wavy`, `twin_tail`,
`side_tail`, `ponytail`, `hime_cut`, `braided`, or `bun_style`.

Then choose the minimum useful density:

- **Low:** four baseline masses plus required accessories/traits.
- **Medium:** baseline masses plus distinct bangs, face-framing locks, and
  motion tips.
- **High:** medium density plus independent tails, braids, curls, inner color,
  or signature locks that require separate motion or occlusion.

Split a mass only when at least one condition is true: it has a different
root/pivot, crosses another layer, has a separately visible tip, changes the
outer silhouette, or is an identity-lock feature.

### 4. Lock Character Identity

Record the elements that cannot drift between generations:

- overall silhouette and top/side/back volume;
- parting and bang pattern;
- face-framing locks and asymmetric elements;
- signature flyaways, tails, curls, braids, and ends;
- base, shadow, highlight, inner, and tip color relationships;
- accessory location and attachment.

These are generation constraints and validation checks, not optional style
notes.

## Ownership Boundaries

Define every part as an ordered, root-connected contour plus explicit excluded
content.

### Back Hair

`hair_back` owns the mass behind the skull, ears, jaw, neck, and body. It may
provide hidden underlap beneath the head and side hair, but it never contains
face, ears, clothing, accessories, or background fragments.

Build it as `back_core` first: a complete canopy with crown width, outer
silhouette, nape coverage, and clean overlap behind the face. Add lower or
left/right back masses only for a separate silhouette or motion purpose. A
head-shaped loop that becomes invisible once the head is composited is a
rejected back-hair candidate, not a valid baseline.

The core is placed from its reviewed crown/outer-silhouette anchors, not by
stretching it to a head rectangle. Its front-facing crown must share the
parting, line weight, root-to-tip highlight direction, and hue family of the
front fringe. Keep it subtly darker as the rear mass, never as a separate
unrelated hairstyle.

### Side Hair

Each side mass starts at the approved parting/root and follows the exterior
silhouette to its complete tips. It may be behind or in front of the face only
where the contract says so. Do not crop a side mass to make it fit a head box;
retain its natural tip and create controlled underlap beneath covering parts.

For face-frame locks, the placement root is temple/ear-adjacent and the route
is beside the cheek and jaw. An outer-silhouette placement is not an
acceptable substitute. A symmetric pair may use one newly generated asset
mirrored with a single uniform scale, provided both placements and mirror
metadata are recorded independently.

A visible lock is a complete tapered panel with its own root width, outer
volume contour, inner hair-to-skin contour, base/shadow/highlight band, and a
source-guided curved free tip. Do not represent it as a narrow straight strip
or two parallel boundary lines.

### Front Hair

`hair_front` starts at the parting and includes only locks that cross in front
of the forehead or face. Trace one crown-connected ownership perimeter over
the true hair/skin boundary and preserve approved return seams for real locks.
It must exclude skin, brows, lashes, eyes, ears, neck, side hair, back hair,
and accessories. Never turn a brow curve into a fringe boundary.

Place the fringe from the same parting anchor as the back core. Preserve its
aspect ratio: it may be translated and uniformly scaled, but never widened or
compressed independently to force a bbox match. It must overlap the back-core
crown while retaining the reviewed narrow rear-hair reveal around the crown
and sides; the reveal is a measured contract value, not a bright outline.

### Isolated Locks and Ahoge

Only promote a disconnected lock when it has a reviewed root, a clear
silhouette/motion role, or is a character identity lock. Otherwise keep it as
analysis-only rather than inventing a needless rig part.

## New-Art Generation Method

1. Produce a **hair construction sheet** from both locked references. It is a
   shared style/identity guide, not a final part: record roots, silhouette,
   color bands, highlight direction, line weight, and part ownership.
2. Create one prompt contract per approved slot. All contracts share the same
   character identity, palette, line-art, and lighting constraints; only the
   slot ownership, underlap, and view-depth differ.
3. Generate independent slot candidates in parallel after their contracts are
   locked. Paired/symmetrical structures may use one atlas generation to keep
   style coherent, but each output still needs an individual ownership review.
4. Generate hidden overlap as clean new art extending under the covering part.
   Use enough underlap for motion, but do not paint unrelated anatomy or an
   entire hidden character behind the part.
5. Reject candidates with source-pixel reuse, rectangular crop boundaries,
   background residue, merged accessories, facial features in hair, or a
   different color/highlight system.

The goal is coherent redrawn assets, not a source cutout with transparent
background.

## Placement and Rig Metadata

Keep analysis and output canvas coordinates distinct. During early validation,
full-canvas transparent outputs are preferred because reassembly can be
compared pixel-for-pixel. Tight crops are allowed only after the assembly is
approved and must preserve the full-canvas bbox and anchor data.

Each generated part records at minimum:

```json
{
  "id": "hair_front_center_01",
  "enabled": true,
  "slot": "hair_front",
  "tags": ["front", "frontmost", "base", "bang", "head"],
  "source_references": ["base_a_pose_front_source", "setting_sheet_source"],
  "material_origin": "reference_guided_new_generation",
  "source_pixel_reuse": false,
  "visible_bbox": [0, 0, 0, 0],
  "root_anchor": [0, 0],
  "pivot_normalized": [0.5, 0.1],
  "flow": "root_to_tip",
  "underlap": {"target_parts": [], "minimum_pixels": 0},
  "z_order": 0,
  "parent": "HeadRoot",
  "identity_lock": false,
  "review_state": "pending"
}
```

Use root-based pivots: fringe near its scalp root, side locks near scalp/ear
attachment, back-hair masses at the head root, and flyaways at their scalp
connection. Free ends receive secondary motion; roots follow the head.

## Acceptance and Motion Gates

Before promotion, render the candidate in isolation, then reassemble it at
full body and face zoom. Require:

- parting and root continuity;
- silhouette match and complete tip preservation;
- clean skin/forehead boundary with brow and lash exclusion;
- matching color, line weight, and highlight direction across front, side, and
  back hair;
- no accessory, ear, neck, face, clothing, or background leakage;
- no transparent seam during head rotation, breathing, or hair sway;
- correct viewer-left/viewer-right labels, anchors, parent, and z-order;
- manifest approval from the final-part origin validator.

For front/back hair, the review set also needs a back-core isolation image,
front/side contact sheet with roots and tips, face-zoom source comparison, and
an occlusion/motion preview with front then side layers hidden. See
`docs/18_front_back_hair_generation_rules.md` for the binding placement and
rejection rules.

Save a part contact sheet, source overlay, assembled comparison, and motion
contact sheet. A failed part is regenerated from its contract. Do not hide the
failure behind a remainder layer or change the stored character template until
the replacement is approved.

## Template Inheritance

Save the approved `hair_template` for each character. A later costume or
expression version inherits it by default. It may modify only declared
variations such as an added accessory, explicitly changed hairstyle, or a
different motion density. Any change to parting, silhouette, signature lock,
palette structure, pivot, or z-order requires a new review preview and a
versioned template update.
