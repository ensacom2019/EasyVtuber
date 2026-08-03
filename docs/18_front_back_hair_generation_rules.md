# Front/Back Hair Generation and Placement Rules

## Purpose

This is the binding refinement of the reference-first hair standard. It
captures the construction and placement lessons from reviewed front/back hair
iterations: generate coherent hair masses first, then place them from shared
scalp anchors. Do not use source cutouts, bbox stretching, or a visual
``close enough`` judgement as a substitute for the contract.

The terms *front* and *back* describe render depth in the **front camera
view**. `hair_back_core` is not an illustration of the rear of the head.
It is a newly drawn front-view mass that sits behind the front-view head.

## Non-Negotiable Layer Stack

The default stack is fixed unless a reviewed occlusion contract declares a
specific exception:

```text
hair_back_core + optional hair_back_lower
  -> body with its attached neck
  -> head_face_base
  -> independent non-human ears
  -> brows, eyes, nose shading, mouth, blush
  -> side_root only when it is physically behind an ear
  -> side_face_frame locks beside the cheek/jaw
  -> hair_front_bang + optional crown connector
  -> hair accessories
```

- Keep the neck inside the body part. The hair and head must underlap it; do
  not introduce a separate neck strip just to repair a seam.
- Non-human ears are separate head children. No hair image may paint an ear,
  face, eyebrow, eye, neck, clothing, or accessory.
- A face-frame lock may be behind the fringe, but it must remain in front of
  the cheek wherever the source shows it crossing the face plane.

## Shared Construction Contract

Before generating art, record one contract shared by front, back, and side
hair. It must lock:

- source canvas and front-camera view;
- head center, chin, ear roots, neck center, and scalp parting anchor;
- outer back-hair silhouette, crown width, lower/nape coverage, and full tips;
- fringe root, hair-to-skin tip path, and its eyebrow/eye exclusion corridor;
- every face-frame root, cheek/jaw path, tip extent, and depth relative to
  ears, face, fringe, and collar;
- base, shadow, highlight, and line-art relationships.

The contract is geometry. Prompt wording is derived from it; it does not
replace it.

## Back Hair: Generate a Filled Rear Mass

Generate `hair_back_core` first. It must be a continuous, front-view canopy
behind the skull with a coherent crown, side silhouette, nape, and enough
hidden overlap under the head and collar for motion.

Required generation constraints:

- no face-shaped alpha hole, U-shaped ring, or narrow crown-only rim;
- no ears, skin, neck, clothing, facial features, front bangs, or accessories;
- follow the same parting direction as the intended fringe, even where the
  head will later cover the painted area;
- retain the full outer silhouette and complete tips; never cut it to the head
  bbox;
- use the front hair as the palette reference, but make its shadow/base mass
  subtly darker rather than a different hue family;
- align highlight paths with the shared root-to-tip flow. A highlight that
  begins from a different parting is a rejection.

The head and ears create the visible center occlusion at assembly time. The
back-hair alpha itself stays filled through that center.

## Front Hair: Generate Only the Foreground Fringe

Generate front hair from the shared parting after the back-hair contract is
locked. It owns only crown-connected material that crosses the forehead or
face plane.

Required generation constraints:

- use the approved parting, strand count, directional flow, and true
  hair-to-skin tips;
- cover the back core at the crown, leaving only the reviewed narrow rear-hair
  reveal around the crown/sides. The reveal is a measured placement value,
  not a decorative outline;
- preserve a single shared hue family, shadow direction, highlight direction,
  and line weight with back hair;
- do not generate a whole head cap, outer bob silhouette, face-shaped opening,
  cheek-length side locks, ears, skin, brows, lashes, eyes, neck, body, or
  accessory pixels;
- do not use a brow or eyelash as a fringe edge. The lower boundary follows
  only the reviewed hair/skin edges and real strand return paths;
- provide small newly drawn underlap at the crown/root so normal head motion
  cannot expose a seam.

## Side Face-Frame Locks

Side locks are neither a substitute for back hair nor an extension of the
fringe. Their root belongs at the reviewed temple/ear-adjacent location and
their visible path follows immediately beside the cheek and jaw.

- Treat a visible side lock as an **independent tapered hair panel**, not a
  thin straight sideburn. It starts with real width beneath the fringe or at
  the temple root, carries one deliberate outer-volume contour and one
  deliberate inner hair-to-skin contour, then narrows smoothly into a natural
  curved tip.
- The panel must read as a root-to-tip lock at isolation: broad enough to
  carry its own base/shadow/highlight band near the root, with a controlled
  taper and a small source-guided curl or hook only at the free end. Do not
  reduce it to two parallel lines or a rectangular vertical strip.
- Use the source to choose whether the lower tip bends inward, outward, or
  behind the collar. The curvature must continue the strand flow; it is not a
  generic S-curve added after placement.
- Never place a sideburn lock on the outer hair silhouette merely because its
  alpha box fits there.
- Do not start it from the crown unless the source has a real strand with that
  root.
- Preserve its root-to-tip silhouette and let its lower end continue into the
  approved jaw-to-collar zone. Do not crop it at the face box.
- For symmetric pairs, generate one clean single-lock asset and mirror it with
  the same uniform scale. Record the source part, mirror state, root anchor,
  and viewer-left/viewer-right placement separately.
- If one lock passes behind an ear and in front of the cheek, generate
  `side_root` and `side_face_frame` as two new assets sharing one root
  contract. Do not cut one image through an ear.

## Placement: Anchors Before Boxes

Place the parts in this order:

1. Place body/attached-neck from the neck-center anchor.
2. Place the head base from cheek/jaw/chin anchors; do not change its outline
   simply to compensate for hair.
3. Place the back core from its crown and outer-silhouette anchors.
4. Place the fringe from the same parting anchor and match its outside width
   to the back core with the reviewed rear-hair reveal.
5. Place side locks from their temple/cheek anchors, not from the head or hair
   bbox center.
6. Place ears and facial details at their independently locked anchors, then
   check the complete stack.

Hair placement always uses one scale for X and Y. A part may be translated or
uniformly scaled, but it must not be independently widened, squashed, or
rotated to hide a generation error. Regenerate a mismatched part instead.

Record the actual `placed_top_left`, `placed_size`, `root_anchor`,
`parting_anchor`, `uniform_scale`, `underlap`, `z_order`, and any mirror flag
in the manifest. A target bbox alone is insufficient placement data.

## Required Review Previews

Every front/back change produces all of these before promotion:

1. **Back-core isolation:** checkerboard preview with head, ears, front hair,
   and side locks hidden. It must still read as rear hair.
2. **Front/side contact sheet:** generated assets only, with root anchors,
   complete tips, and mirror source labels.
3. **Source comparison:** source and fully ordered assembly at face zoom with
   parting, crown reveal, jaw, temple roots, and collar/neck join visible.
4. **Occlusion/motion review:** front hair hidden, side hair hidden, then
   head turn/breathing/sway preview. No holes, detached roots, or painted
   hidden anatomy may appear.

## Hard Rejections

Reject and regenerate when any condition is true:

- back hair is a rim, ring, rear-view drawing, or has a face/head-shaped hole;
- front hair is a whole wig, contains non-hair anatomy, or leaves an arbitrary
  bright seam against the back core;
- front/back crown widths are matched with different X/Y scales;
- the fringe and back core use different partings, color families, highlight
  directions, or line weights;
- a side lock floats on the outer silhouette instead of tracking its temple,
  cheek, and jaw route;
- a side lock is a straight bar, parallel-line strip, head-sized crop, or has
  a detached root;
- a crop, automatic background removal, user markup, or source pixels are
  promoted as the final art;
- numeric checks pass but the source comparison is visibly wrong.

## Promotion Rule

Promotion needs all required previews, source-pixel provenance checks, and a
human visual approval. When a new part changes crown width, parting,
face-frame path, palette, highlight direction, pivot, or z-order, version the
character hair template and re-run the entire review set.
