# Source Guide Acceptance Protocol

## Non-Negotiable Order

For every new character, work in this order and do not skip a gate:

1. Register an immutable full-body source image.
2. Measure visible source coordinates before applying any symmetry or character-ratio heuristic.
3. Write a semantic guide: face base, face features, front/back/side hair, upper body, lower body, and accessories.
4. Record the face frame separately from the hair silhouette. Face roll must come from at least two source-traced feature baselines.
5. Draw the guide over the untouched source in full, face, upper-body, and lower-body reviews.
6. Reject or correct every line that does not sit on its declared source boundary.
7. Obtain review acceptance. Only then may candidate artwork, masks, or rig placement be created.

## Measurement Rules

- Do not force left/right symmetry. Preserve source asymmetry first; store any later symmetry target as a separate rig constraint.
- Do not use a face detector rectangle, a generic anime ratio, or a bounding box as a part boundary.
- Treat these as distinct data types: visible silhouette, material seam, facial landmark, occlusion boundary, and rig pivot.
- A face frame contains eye, brow, and mouth baselines plus a measured roll angle. Do not draw a vertical center line unless the source actually validates it.
- A jacket hem and a skirt waistband are different boundaries even when they overlap in projection.
- Hair front, hair back, and side hair each need independent visible contours and explicit overlap ownership.

## Required Guide Data

Each semantic group must include: source coordinates, visible contour or landmarks,
bounding box, pivot, z-order, intended overlap, confidence, and a source-reference
note. Face features additionally require brow, eye outline, iris/pupil center, nose,
mouth corners, and mouth-open bounds.

## Review Gates

| Gate | Required evidence | Blocks when missing |
| --- | --- | --- |
| Source | Immutable path and canvas size | All work |
| Face | Raw feature anchors, roll measurement, face overlay | Hair/face parts |
| Hair | Front/back/side ownership and nape/face overlaps | Hair generation |
| Upper body | Collar, sleeves, cuffs, hands, placket, jacket hem | Upper-body generation |
| Lower body | Waistband, skirt pleats/hem, knees, ankles, footwear | Lower-body generation |
| Overlay | Full + face + upper + lower review images | Any acceptance |
| Acceptance | Explicit pass/reject note for every group | Part promotion and rigging |

## Automatic Rejection

- A guide that contains only rectangles, a generic ellipse, or mirrored placeholders.
- A guide whose visible overlay does not follow the source.
- A guide that uses a vertical face axis despite a measured roll.
- A guide that uses the same line for unrelated occlusion boundaries.
- A generated part created before the guide is accepted.

## Correction Loop

When a review fails, preserve the immutable source and rejected guide for audit, create
the next guide version, and re-run the four overlays. Do not patch a failed part to
hide a guide error.

## Front-Hair Material Boundary Gate

Before a front-hair guide can be promoted, validate the final rendered alpha rather
than only the source edge candidates. The active fringe ownership perimeter must be
one ordered closed contour rooted at the reviewed parting. Its lower edge must follow the local
hair/forehead material boundary, and it must not copy an eyebrow or eyelash curve.
Disconnected locks and flyaways remain analysis-only until their ownership is
explicitly reviewed. Source-connected bang-tip return edges and internal strand seams
must be retained after review instead of being flattened into an x-monotonic envelope.

For the varsity-bob reference implementation, run
`scripts/validate_varsity_bob_front_hair_boundary.py`. Promotion is blocked when
topology, registration, skin-edge coverage, edge distance, or brow-copy limits fail.
See `docs/12_front_hair_boundary_learning_log.md` for the failure history and the
rules derived from it.
