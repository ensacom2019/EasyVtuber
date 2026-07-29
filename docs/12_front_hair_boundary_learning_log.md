# Front-Hair Boundary Learning Log

## Objective

Extract a clean Live2D front-hair ownership boundary from the immutable source while
using the user's red annotation only as a coarse region reference. The active output
must follow real source material edges, remain connected to the reviewed parting, and
exclude face-feature lines.

## Immutable Inputs

- Source: `workspace/source_character/varsity_bob/varsity_bob_source_v1.png`
- User boundary: `workspace/source_character/varsity_bob/user_front_hair_boundary_reference_v3.png`
- Reviewed parting root: `[441, 94]`

## Iteration Record

| Iteration | Attempt | Failure observed | Rule retained |
| --- | --- | --- | --- |
| v14 | Nearest Canny edge around an inside seed | Many short fragments and face-feature edges | Nearest contrast is not material ownership |
| v15 | Largest enclosed component | Cleaned noise but discarded reviewed side regions | Preserve rejected candidates and separate ownership from active rendering |
| v16 | Full marker network | Reintroduced eyebrow and disconnected marker branches | User marks define search regions, not final pixels |
| v17 | Parting-connected graph | Source graph was connected but final rendered paths split | Validate final alpha topology, not only the candidate graph |
| v18 | Directional hair-above/skin-below edge | Sparse skin transitions caused fallback segments and uneven tracing | Use a local forehead material mask across the reviewed band |
| v19 | Parting-connected top envelope plus local skin-boundary bottom envelope | Accepted by topology, registration, material-edge, and brow-copy checks | Promote only after automated regression QA and visual review |
| v20 | Outer envelope plus user-reviewed source-connected return edges | The v19 x-envelope passed QA but discarded non-monotonic bang tips and return edges that remained connected to the front-hair mass | Keep one closed outer ownership contour, but retain reviewed internal/return seams when they are source-traced inside crown-connected hair and pass face-feature exclusion |
| v21 | ROI-only source component selection | Snapping the skeleton of a rough user mark still copied the user's approximate shape | Use annotation components only to open search ROIs; all rendered geometry must come from ranked connected edge components measured on the source image |
| v22 | Paired strand-boundary extraction | Treating a bang tip as one generic edge either copied a brow or stopped before the full strand shape was represented | For every reviewed strand ROI, extract both the face-facing hair/skin edge and the hair-facing return edge; reject brow-curve copying but allow oblique hair tips to cross the brow corridor |
| v23 | One semantic hair/skin silhouette | Region-wise green/yellow candidates passed when each region contained any pixels, but unrelated short internal lines were paired and the left edge followed the horizontal brow | Treat faceward hair tips and hairward skin notches as alternating turns of one ordered silhouette; remove brow-following bridges, infer only genuinely occluded arms from source-ink continuity, and require one connected component plus explicit tip/return anchors |
| v24 | Explicit reviewed return seams | Collapsing everything into the outer silhouette removed four real dark strand-return lines that the user highlighted over the forehead | Register the highlight image to the source, reject round marker dots, skeletonize each elongated search stroke, snap every ordered point to nearby source Canny ink, and validate four paths independently from the outer perimeter and brows |
| v25 | Material-first return-edge tracing | Generic Canny snapping could still place a valid-looking line on peach or brown skin-side antialiasing pixels | Classify peach/brown pixels as skin before dark neutral hair, restrict the classifier to the reviewed boundary corridor, exclude brows by path identity, and connect every accepted path only through hair-material pixels |
| v26 | Reviewed blue minus brow | Reclassifying an already approved blue guide introduced unnecessary interpretation and movement | Freeze the reviewed blue pixel set, subtract only registered eyebrow overlap, and validate that every removed pixel belonged to that overlap |
| v27 | Full cyan search corridor with source-ink tracing | Directly skeletonizing the user's thick cyan strokes reproduced annotation geometry and Canny produced doubled parallel edges | Register cyan as a search corridor only, skeletonize source pixels with luminance at most 66 within 3 px of its centerline, subtract the 7 px brow paths, and require source-ink support for the rendered guide |
| v28 | Smoothed source-ink presentation | Rendering the accepted 1 px source skeleton directly exposed staircase pixels and tiny isolated fragments | Remove only connected source components smaller than 4 px, preserve every remaining core pixel, and antialias at sigma 0.65 with maximum support drift bounded to 2 px |
| v29 | Darkest-ink-only review | The smoothed guide still retained midtone hair boundaries the user did not want | Keep only source luminance 42 or darker within 3 px of the accepted guide, preserve reviewed anchor components regardless of size, remove other sub-4 px fragments, and validate coarse anchors against the nearest darkest ink within 5 px |

## Permanent Rules

1. Register the user's annotation to the immutable source and record reprojection error.
2. Treat red pixels as a search prior only. Never render them as the final guide.
   Do not skeletonize or snap the red stroke into an active path; convert it only into coarse search regions.
3. Build the main fringe ownership perimeter as one ordered closed contour rooted at the reviewed parting. Do not confuse that perimeter with the complete set of visible strand boundaries.
4. Trace the upper boundary from source hair ink and the lower boundary from the local forehead skin transition.
5. Do not select an edge merely because it is the nearest dark line. Eyebrows and eyelashes are explicit exclusion classes.
   A strand is complete only when its face-facing edge and its hair-facing return edge are both present; excluding a brow must not truncate either side of the hair tip.
6. Keep disconnected temple locks and flyaways analysis-only until their layer ownership is reviewed. Retain source-connected bang-tip return edges and strand seams after explicit review; do not discard them merely because they are not part of an x-monotonic outer envelope.
7. Validate the outer perimeter path order and internal seams separately. The outer ownership contour must remain one component. Internal seams may be separate drawn paths because they can terminate inside the hair surface, but every seam must lie in the same crown-connected hair material.
8. Preserve every rejected candidate and its reason. Do not silently overwrite failure history.
9. Material ownership precedes edge selection. Peach and brown-red pixels are skin;
   neutral dark pixels are hair only inside the reviewed hair corridor. When classes
   overlap, skin wins. Final hair paths must contain zero skin-class pixels.
10. A color-coded guide is immutable intent, not necessarily immutable pixels. When
    the user asks to reference the source outline, use the approved color only as a
    narrow search corridor and render the source's dark ink geometry. Apply named
    exclusion masks afterward and retain the rejected direct-annotation result.

## Automated Acceptance

The validator is `scripts/validate_varsity_bob_front_hair_boundary.py` and writes:

- `outputs/generated/varsity_bob/front_hair_boundary_quality_v1.json`
- `outputs/generated/varsity_bob/front_hair_boundary_quality_review_v1.png`

Current blocking thresholds:

| Check | Required |
| --- | --- |
| Final alpha components | exactly 1 |
| Ordered active paths | exactly 1 |
| Distance from reviewed parting root | at most 5 px |
| Columns with a measurable hair/skin boundary | at least 80% |
| Measured boundary samples within 4 px | at least 85% |
| Hair/skin edge distance p95 | at most 8 px |
| Continuous brow-copy run | at most 6 px per brow |
| Registration median/max error | below 1 px / 2 px |

## Current Accepted Metrics

- Final alpha components: `1`
- Hair/skin column coverage: `85.82%`
- Hair/skin samples within 4 px: `89.26%`
- Hair/skin distance median/p95: `1 px / 7 px`
- Left/right brow-copy run: `3 px / 3 px`
- Registration median/max inlier error: `0.1922 px / 1.2863 px`

## Research Basis

Live2D's official mesh guidance says irregular textures such as hair need their
exterior perimeter protected and connected so excess lines do not become tied into
the mesh. Live2D's official material-separation guidance also requires dust and
unwanted residual pixels to be removed because they become part of the material.
This project applies those principles before mesh generation: one reviewed material
perimeter, no detached residual components, and explicit part ownership.

- https://docs.live2d.com/en/cubism-editor-manual/mesh-edit-manual/
- https://docs.live2d.com/en/cubism-editor-manual/material-separation-ps-plugin-manual/
- https://docs.live2d.com/en/cubism-editor-manual/psd-import/

## New Character Default

For each new character: lock source and user references, register coordinates,
classify material boundaries, construct a single active contour per owned material,
render a composite, run topology and semantic-edge QA, review visually, and only
then promote the part. Project learning is encoded in versioned scripts, reports,
and this rule log; it is not an untracked claim of model-weight training.
