# Head Practice PSD Reference

## Scope and Rights Boundary

`Head practice file SHYFENICH.psd` is a **structural reference only**. The
composite explicitly says `do not reuse for your model`; therefore its image
pixels, masks, line art, PSD layers, and exported PNGs must never become a
project asset or a generated-part input. Only the observed layer architecture
below may inform the generic pipeline.

This file contains a face-rig practice head, not a hair-part decomposition.
Do not infer a hair split or a hairstyle template from it.

## Observed Layer Architecture

The PSD canvas is `1912 x 1856` and has 116 Photoshop layers. Its relevant
head hierarchy is:

```text
HEAD_PRACTICE
  FACE_SKIN
    Faceskin_outline
    Faceskin
    Face_skinblush
    Face_skin_shadow
    face_detail_*
  EYEBROWS
    eyebrow left/right base and shadow
  EYES
    EYE_L / EYE_R
      eyelid line and eyelid highlights
      sclera
      iris + pupil + iris detail
      highlights and reflection variants
      top lashes / bottom lashes / side lash
  NOSE
    nose highlight
    upper and lower nose line
    optional freckles
  MOUTH
    expression groups
      lips, inner mouth, teeth, tongue, shadow
  HEAD_XY_REFERENCE
    hidden position-reference variants
```

## Pipeline Rules Derived From It

1. `head_face_base` owns only the facial skin silhouette, outline, approved
   skin shadow, blush, and non-moving face details. It owns no eyes, brows,
   nose, mouth, human ears, or non-human ears.
2. A detailed eye is not a single immutable sprite. The minimum rig-ready eye
   contract is `eyelid_top`, `sclera`, `iris_pupil`, `top_lash`, and
   `bottom_lash`; highlights are an optional child of `iris_pupil`.
3. Keep viewer-left and viewer-right eye families independent even when the
   reference looks symmetric. Each has its own outer corner, iris offset,
   lash silhouette, anchor, and deformation range.
4. Eyebrows are independent of both front hair and eyelids. Front-hair
   exclusion must protect the eyebrow corridor rather than erasing the
   bang-tip boundary there.
5. The nose is a small group of line/highlight details, not a filled teardrop
   shape. The mouth is an expression group with a closed-line baseline and
   optional inner-mouth, teeth, and tongue children.
6. Preserve an analysis-only `Head XY Reference` group for face-position and
   expression verification. It is never final art and is disabled in output.
7. Hair remains a separate topic: use the source-guided `hair_back`,
   `hair_side_*`, and `hair_front_*` contracts in
   `docs/15_hair_generation_and_rigging_standard.md`. This PSD supplies no
   evidence for hair roots, parting, front/side ownership, or hair motion.

## Required Output Schema Extension

For high-detail face rigs, use this hierarchy rather than a single eye image:

```text
head_face_base
face_brow_viewer_left / face_brow_viewer_right
face_eye_viewer_left
  face_eye_lid_top_viewer_left
  face_eye_sclera_viewer_left
  face_eye_iris_pupil_viewer_left
  face_eye_lash_top_viewer_left
  face_eye_lash_bottom_viewer_left
face_eye_viewer_right
  equivalent right-eye children
face_nose_line / face_nose_highlight
face_mouth_closed
  optional face_mouth_inner / face_mouth_teeth / face_mouth_tongue
```

Generated atlas cells may supply these parts only after the atlas itself is
newly generated against the target character guide. A source crop, extracted
PSD layer, or reference export may not be promoted.
