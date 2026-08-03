# Hair Construction Reference Standard

This standard turns reference-first hair analysis into a construction contract.
It applies to generated/redrawn parts only: source artwork is evidence, never
final part pixels.

## What The Reference Sheets Establish

The supplied sheets agree on three non-negotiable ideas.

1. **Back hair is a mass, not a rim.** It covers the skull behind the face,
   continues behind ears and the nape, and retains sufficient hidden underlap
   below the face/body so head motion cannot reveal a gap.
2. **Front hair owns only forehead-crossing material.** Its root starts at the
   reviewed parting/crown and its lower perimeter alternates across real
   hair-to-skin tips. It does not include the whole head, ears, face, or a
   generic helmet-shaped curtain.
3. **Side hair is root-to-tip material.** Each lock starts from a reviewed
   scalp or temple root and keeps its complete tip. A visible face-framing
   lock is not shortened to a face-sized box just because it overlaps the
   cheek or clothing.

All of these parts use the source camera view. In particular, `hair_back_core`
is **front-view hair behind a front-view head**, not an illustration of the
back of the character's head. Its strand flow must follow the front-view
parting and rear side silhouette; the head layer provides center occlusion.

## Required Construction Layers

The minimum riggable stack is below. `back_core` is required whenever a
character visibly has hair behind the skull; it may not be replaced by two
front-side locks.

| Order | Slot | Purpose | Generation boundary |
| --- | --- | --- | --- |
| 10 | `hair_back_core` | Full skull-back canopy and outer back silhouette | A continuously filled hair mass: no face-shaped alpha hole. The head/ear layers hide its center during composition. No face, ears, neck, clothing, or front bangs. |
| 20 | `hair_back_lower_*` | Separate lower masses only when they move or form distinct silhouette tips | Root joins `back_core`; extend behind body/neck for motion coverage. |
| 30 | `hair_crown_connector` | Small scalp bridge where a separately generated front fringe meets back hair | No forehead skin or ears. Use only when the join would otherwise expose a seam. |
| 40 | `hair_front_bang_*` | Crown-connected locks that cross the forehead | Hair/skin boundary only; exclude brows, lashes, ears, and side locks. |
| 50 | `hair_side_*_root` | Temple/ear-adjacent supporting mass when it must render behind an ear | May sit behind a separate non-human ear. |
| 60 | `hair_side_*_face_frame` | Complete lock rendered in front of the cheek/shoulder | Keep the scalp root and full tip; provide underlap under front bangs/clothes. |
| 70 | `hair_motion_tip_*` | Independent long, curl, braid, tail, or flyaway with its own motion | Promote only when it has a distinct root or silhouette/motion role. |
| 80 | `hair_accessory_*` | Ribbon, clip, tie, bead, etc. | Never merge it into any hair image. |

For a simple short bob, use `hair_back_core`, `hair_front_bang_*`, and one
face-frame lock per visible side. Do not invent `back_lower_*` merely to meet
a part count. For long hair, the back core supplies the scalp canopy while
left/right/lower masses carry the long independent silhouette and motion.

## Render Order

The default visual order is:

```text
hair_back_core / hair_back_lower
  -> body with attached neck
  -> head_face_base
  -> independent non-human ears (when their root is visible)
  -> face features
  -> hair_crown_connector
  -> hair_front_bang
  -> side_face_frame locks
  -> hair accessories
```

An ear-root side segment may render behind the ear, while the same visible
lock continues in front of the cheek. In that case create `side_root` and
`side_face_frame` as separate **newly generated** layers with shared root
metadata; do not cut a single source-derived image through the ear.

The visible `side_face_frame` root is anchored beside the temple/ear and its
path follows the cheek and jaw. It is not positioned at the outside hair
silhouette. For a symmetric style, one newly generated lock may be mirrored,
but both viewer-side anchors must be checked against the source separately.
Construct it as a tapered face-frame panel: a real root width under the
fringe, an outer volume contour, an inner skin-facing contour, and a natural
curved free tip. A pair of thin vertical lines is not a side-hair part.

## Back-Hair Requirements

Before accepting `hair_back_core`, test it with every front/side layer hidden.
It must still read as the character's rear hairstyle: crown width, top volume,
outer left/right silhouette, lower/nape coverage, and the intended hair color
system must remain visible. Its alpha is one filled continuous mass, not a
U-shaped ring or a face-shaped window. The front head/ear layers create the
visible center occlusion. A narrow arch above the forehead or two side strands
fails this test.

The core needs a generous clean underlap under `head_face_base` and, for long
hair, under the body collar. Hidden portions should be newly drawn with the
same base/shadow/highlight rhythm, but do not draw ears, skin, clothing, or
features into the back-hair part.

## Front And Side-Hair Requirements

Front-bang prompts must declare: parting position, left/right strand count,
each tip's eyebrow/eye relation, silhouette asymmetry, palette, highlight
direction, and explicit excluded anatomy. The front fringe does not own a
face-shaped opening or the outer bob silhouette; those belong to the back
core and side layers.

Back-core and fringe prompts are one coupled generation contract. They share
the same parting, hue family, line weight, and highlight flow. The back core
is slightly darker in value, while the fringe uniformly scales from the same
parting anchor to cover the crown and leave only the reviewed rear-hair rim.
Never use different horizontal and vertical scales to make those silhouettes
appear to fit.

Side-lock prompts must declare the root attachment, whether the root is in
front of or behind the ear, the path beside the cheek, the natural tip, and
the required lower underlap. Generate left/right in one atlas when consistent
style matters, but extract only the generated atlas cells, never a source crop.

## Acceptance Preview Set

Every hair change must output these four views before it can be promoted:

1. isolated back-core over checkerboard;
2. isolated front/side contact sheet with root anchors and full tips;
3. source versus ordered head assembly at face zoom;
4. motion underlap preview with front hair hidden, then side hair hidden.

Reject when the back core disappears after composition, a side lock floats
away from its root, the front fringe covers ears/face features, a gap opens at
the nape, or front/back hair use incompatible color/highlight systems.

Run `scripts/validate_hair_construction_contract.py` before any final
promotion. It intentionally blocks the current fox-mage candidate until an
approved front-bang layer exists; a back-hair/side-hair-only assembly is a
review artifact, not a finished hairstyle.

The full placement procedure and hard-rejection list are maintained in
`docs/18_front_back_hair_generation_rules.md`.
