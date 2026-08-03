# Reference-First Iteration and Assembly Direction

## Purpose

This document records the operating method refined during reference-first
character assembly. It complements the part taxonomy, face-rigging, and hair
construction standards with the rules for choosing a generated candidate,
placing it without deformation, and deciding whether a visible result may be
promoted.

It is deliberately resource-free: source art, user annotations, generated
PNG files, and previews remain local and ignored by Git. The repository stores
the repeatable method, contracts, metadata shape, validation logic, and change
history only.

## Working Direction

The system is not a crop-and-place pipeline. It is a staged process:

```text
locked A-pose base + locked style reference
  -> source-guide analysis
  -> part ownership contracts
  -> parallel new-art candidate generation
  -> alpha cleanup and atlas-cell isolation
  -> anchor-based assembly
  -> source / isolation / motion review
  -> explicit candidate promotion
```

The A-pose base is the geometry authority. It must use a front-facing face,
head, and body with no unintended tilt. A derived setting sheet may describe
the final costume, color, hairstyle, and accessory details, but it cannot
override the base's head axis, face frame, neck center, or body scale.

## 1. Freeze Evidence Before Making Parts

Create a source guide before any generated part can become active. It records:

- canvas dimensions and source version;
- face axis, eye centers, brow spans, nose-dot center, mouth center, chin, and
  jaw/cheek contour;
- scalp parting, crown width, ear roots, hair outer silhouette, and natural
  root-to-tip flow;
- neck center, neck-top contact, collar boundary, and body attachment;
- exclusion masks for skin, brows, lashes, eyes, ears, neck, clothing,
  accessories, and background.

Detection models and contour tools are evidence generators. They are not the
final authority. A detector box that is visibly too tight, misidentifies a
shadow as a jaw, or treats a brow as hair must be corrected in the guide
before any generation or placement proceeds.

## 2. Write Ownership Before Generating Art

Every part contract states four things: what it owns, what it excludes, where
it roots, and which depth it occupies. A part does not become valid because
its color happens to match nearby pixels.

### Baseline Stack

The default order is:

```text
back hair
  -> body including its attached neck
  -> head/face skin base
  -> independently generated non-human ears
  -> brows, eyes, nose dot/shading, mouth, blush
  -> side hair at its reviewed depth
  -> front fringe
  -> hair accessories
```

Keep the neck inside the body part unless neck motion is explicitly in scope.
Do not repair a head/body seam by inserting an unrelated neck strip.

Hair depth is decided per visible span, not by the label `side hair` alone:

- a `side_root` behind the skull or ear is rendered before `head_face_base`;
- a cheek-crossing `side_face_frame` is rendered after the head base but under
  the fringe;
- if one physical lock changes depth, generate those spans as separate new
  parts with a shared root contract;
- no side lock may be placed on the outer silhouette merely because its bbox
  happens to fit there.

Non-human ears are always separate from both head and hair. Human ears may
stay with the head base only when independent ear movement is not needed.

## 3. Generate New Art in Candidate Sets

Source masks, contour paths, and user annotations describe a search corridor.
They are never copied into a final part. Final art must be newly generated or
redrawn and carry `material_origin: reference_guided_new_generation` plus
`source_pixel_reuse: false` in its manifest entry.

After prompt contracts are locked, generate independent slots in parallel.
For each slot, preserve the same character identity inputs: palette bands,
line weight, root flow, highlight direction, and front-camera view. Generate
candidate variants only for the requested difference, such as a broader
left/right fringe mass or a different temple-lock volume.

For symmetrical locks, one clean generated part may be mirrored. Its root
anchor, mirror state, target side, and z-order remain independently recorded.

Reject a candidate immediately when it contains source crop edges, chroma
residue, face/ear/neck/body pixels in a hair part, accessories merged into the
wrong slot, a face-shaped hole in back hair, or a different hair color and
highlight system.

## 4. Candidate Selection Is Explicit

Never replace an active part merely because a newer candidate exists. Keep the
active part unchanged while creating a labeled review sheet:

```text
current active part
candidate A
candidate B
candidate C
```

Each candidate is shown both in isolation and over the locked source head at
the same reviewed root anchor. The reviewer chooses the candidate; only that
choice is copied into the active manifest and assembly spec. Unselected
candidates remain review-only and cannot silently re-enter an assembly.

## 5. Place From Anchors, Never From Convenient Rectangles

Use anchor relationships instead of centering arbitrary alpha bounds:

- **body:** match the attached neck stump to the locked neck-center anchor;
  a wand, tail, or sleeve must not redefine the anatomical center;
- **head:** use the reviewed cheek, jaw, chin, face-axis, and ear-root
  anchors; do not rotate a 2D head to compensate for a wrong 3D generation;
- **back hair:** place from crown, parting, and outer-silhouette anchors;
- **front fringe:** place from the same parting anchor as back hair;
- **side locks:** place from temple/ear root and cheek/jaw route;
- **features:** place from their source centers and visible-content bounds,
  not an eye detector's iris-only rectangle.

Scale a part uniformly. Scaling X and Y independently to force it inside a
target box is a generation failure, not a placement solution. When a part must
be resized during review, scale it around its root anchor or other declared
pivot so that the attachment point does not drift.

For a front fringe, record the measured rear-hair rim, crown-overlap lift,
uniform scale, root anchor, and final top-left placement. This makes small
reviewed scale revisions reproducible without turning the front/back join into
two unrelated hairstyles.

## 6. Eye and Face Detail Rules

Face details are evaluated at face zoom and at whole-character scale. For
eyes, keep two boxes conceptually separate:

- **support bounds:** include the reviewed outer/lower breathing room needed
  to place the generated part;
- **visible-content bounds:** the actual lid, lash tail, sclera, iris, and
  lower lash that must align to the source.

The nose dot is a valid independent feature when it exists in the source; do
not replace it with a larger generic nose line. Keep eye scale, upper-lid
thickness, iris placement, brow height, mouth angle, blush, and face-axis
alignment under the same source guide. A numeric center match is insufficient
when the visible lid or lash shape is wrong.

## 7. Required Review Outputs

Every active-candidate change must regenerate the following review set:

1. source guide and face-detail overlay;
2. part contact sheet, including alpha/background cleanup review;
3. active face-part sheet and face-placement audit;
4. back-hair isolation and front/side hair contact sheet;
5. source versus assembled head-and-hair comparison;
6. full assembled comparison with the body/neck join visible;
7. occlusion and motion preview with front hair and side hair hidden in turn;
8. a browser preview page that links the review outputs in stage order.

The browser preview is a review surface, not evidence by itself. Save the
underlying staged images and manifest so a complete-page screenshot can always
be reproduced from local ignored resources.

## 8. Promotion and Regression Policy

Promote only after the following are all true:

- geometry anchors and contour checks pass;
- source comparison looks correct at face zoom and full-body scale;
- layer depth matches the ownership contract;
- no residue, crop border, hidden anatomy, or transparent seam appears;
- front/back/side palette, highlights, and parting are continuous;
- breathing, head motion, and hair sway preserve root attachment;
- the reviewer explicitly accepts the candidate.

On failure, do not conceal the issue with an unrelated remainder layer, a
head-sized hair crop, or a compensating transform. Update the source guide or
part contract, regenerate only the failed slot, and repeat the review set.

## 9. What to Persist

Commit code and text only:

- source-guide schema and validation code;
- part contracts, template schema, and candidate-selection metadata shape;
- assembly and preview builders;
- process documents and postmortems.

Keep local-only and ignored:

- source character art, user-marked images, PSD files, generated parts,
  chroma-key raws, alpha PNGs, assembled renders, and preview screenshots.

This preserves a reproducible production method without publishing the
character resources themselves.
