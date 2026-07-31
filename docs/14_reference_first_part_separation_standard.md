# Reference-First Part Separation Standard

## Purpose

This is the required workflow for every new Live2D character. It treats the
source image as the visual truth, uses analysis only as a guide, and promotes
only newly generated or redrawn art as final parts. Every stage writes both a
machine-readable record and a review preview before the next stage starts.

## Non-Negotiable Rules

- Every new character begins with the two locked source resources defined
  below. Do not begin part analysis from an unapproved illustration.
- Source masks, detector landmarks, colors, and outlines are guides. They are
  never final art and source pixels are never copied into a final part.
- A final part must record `material_origin:
  reference_guided_new_generation` and `source_pixel_reuse: false`.
- Generate independent approved part prompts in parallel, but validate every
  resulting candidate independently.
- Do not start assembly while any required candidate is rejected or pending.
  The result must state `assembly_status: blocked`, not create a misleading
  partial rig.
- Save a PNG preview and JSON record for stages 1, 2, and 3.

## Required Source Resource Generation

Generate and lock the following two source resources before face analysis.

### 1. Neutral A-Pose Base Source

Generate a full-body A-pose image first. The face, skull, and hair must be
front-facing: no head roll, yaw, or pitch, and no intentionally tilted
shoulders or hair angle that disguises the frontal construction. The entire
body must be visible with separated arms and a neutral presentation.

This is the **geometry authority** for the project: body scale, head-to-body
ratio, centered face axis, eye-height baseline, jaw/neck attachment, and
anchor coordinate system all follow this base source.

Required file role: `base_a_pose_front_source`.

### 2. Setting-Sheet Source Derived From the Base

Use the locked A-pose base as the image reference when generating the character
setting sheet with the approved setting-sheet prompt. The attached prompt is a
design-document prompt: it should preserve the same character identity and
include the full-body front A-pose, face close-up, feature placement notes,
color specifications, costume details, and hairstyle/design variants required
by the sheet.

The setting sheet is the **design authority** for face detail, hair shape,
costume, accessories, palette, and material treatment. It must not redesign
the base character or introduce a different face, body proportion, or viewing
angle.

Required file roles:

- `setting_sheet_prompt_file`
- `setting_sheet_source`

### 3. Dual-Reference Rule for Part Separation

Both locked sources are required during face analysis, part-contract planning,
generation prompts, candidate review, and assembly comparison.

- Use the A-pose base to resolve pose, frontal geometry, anchor coordinates,
  head scale, face axis, jaw, and neck attachment.
- Use the setting sheet to resolve identity detail: eyes, brows, nose, mouth,
  hair strands, costume, accessories, colors, and rendering treatment.
- When the two sources disagree, stop and regenerate or correct the setting
  sheet from the locked base. Do not silently choose a third interpretation.

Required record: `step_00_source_resource_manifest.json`, containing both
immutable paths, the setting-sheet prompt path, review status, and their
authority roles.

## Stage 0: Reference Intake

1. Store the immutable A-pose base and the derived setting sheet with their
   canvas dimensions and the approved prompt path.
2. Confirm the A-pose base: full body visible, arms separated from the torso,
   face and head front-facing without roll/yaw/pitch, and detachable
   accessories identified.
3. Confirm the setting sheet preserves the base identity, frontal geometry,
   and A-pose instead of substituting another illustration.
4. Create the character project spec from
   `docs/templates/character_project_spec.template.json`.
5. Reject cropped, strongly foreshortened, seated, action-pose, or tilted-head
   sources
   before face analysis begins.

Required records: `step_00_source_resource_manifest.json` and
`step_00_reference_intake.json`.

## Stage 1: Face Analysis and Anchors

Use at least two independent sources of evidence:

1. `anime-face-detector` or another face-landmark detector for a diagnostic
   candidate.
2. Source-pixel review of skin boundary, dark ink lines, face roll, jaw,
   brows, eyelids, iris centers, nose, mouth, ears, hairline, and neck
   attachment.

Review the front A-pose base and the derived setting sheet side by side. The
base locks the face axis and geometry; the setting sheet supplies identity
detail and final design intent.

The detector is not authoritative. Correct its candidate against a zoomed
source overlay, then lock the reviewed anchors:

- face center and roll;
- jaw/cheek contour and chin;
- left and right eye bounds, iris centers, lid and lash contour;
- left and right brow bounds, explicitly excluding lashes;
- nose and mouth center, size, and angle;
- ear attachment and neck-to-jaw attachment;
- parting, hair silhouette, and skull guide.

For a naturally tilted source, retain the reviewed roll. Do not force left and
right features to the same height merely because the character is near front
view. Detector coordinates are diagnostic only until the overlay is reviewed.

Required outputs:

- `step_01_face_analysis.json`
- `step_01_face_analysis.png` (source overlay at face zoom)

## Stage 2: Part Contract and New-Art Candidates

Create a part contract before any final-art generation. The default contract
is deliberately narrow:

| Group | Required parts | Boundary rule |
| --- | --- | --- |
| Body | `body_full_attached_neck` | Keep upper body, lower body, arms, legs, and neck in one generated part by default. Do not create a separate neck part. |
| Head | `head_face_base` | Newly generate the complete skull, cheeks, and jaw. Human ears may remain with this base only when they are not intended to move independently. Non-human ears are never included: exclude them completely and use the separate animal-trait slots. It must not contain front hair, feature art, or the body/neck behind it. |
| Hair | `hair_back`, `hair_side_viewer_left`, `hair_side_viewer_right`, `hair_front` | Split hair in detail only. Front hair starts at the parting and contains only the strands in front of the face. It must never show skin, brows, eyes, ears, neck, back hair, or side hair behind it. Side hair remains a complete side mass; do not crop off tips simply to fit the head. |
| Face | `brows_atlas`, `eyes_atlas`, `nose`, `mouth` | Generate paired brows and paired eyes as individual atlases to keep both sides in one style pass. Later Cubism components may be drawn from the approved atlas, never source crops. |
| Animal traits | `ear_viewer_left`, `ear_viewer_right`, `tail` when present | Generate separately. Every non-human ear is a required independent left/right part, parented to `Head`, with its own root/pivot and no human ear, face skin, hair, neck, or clothing embedded in it. Tail excludes body, clothing, bags, and background. |

Candidate generation uses the source anchors, palette, silhouette, and
occlusion notes as prompts and validation data. It does not use a rectangular
source crop, mask extraction, or removed-background source art as a final
candidate.

Each candidate must have a manifest entry with its prompt, anchors, ownership
mask policy, source-origin fields, review status, and rejection reason when
applicable. Generate independent candidates in parallel after prompts are
locked.

Required outputs:

- `step_02_part_contract.json`
- `step_02_part_contract.png`
- `step_02_candidate_review.png` (individual parts and source overlays)

### Stage 2 Acceptance Gate

Approve each required part only when all checks pass:

- its silhouette follows the reviewed source contour without leftover
  background, clothing, or accessory fragments;
- its ownership boundary excludes layers behind or in front of it;
- paired eyes/brows preserve the correct viewer-left and viewer-right anatomy;
- front hair follows the parting and skin boundary without absorbing brows or
  facial skin;
- head, ears, jaw, and neck attachment match the source at face zoom;
- a non-human ear appears exactly once per side as `ear_viewer_left` or
  `ear_viewer_right`, never baked into `head_face_base`, `hair_back`,
  `hair_side_*`, or `hair_front`;
- its origin manifest passes `scripts/validate_final_part_origin.py`.

Any failure keeps the candidate rejected and blocks stage 3. Regenerate the
failed part from the contract; never promote a source crop as a shortcut.

## Stage 3: Anchor-Based Assembly

Place approved parts using only the reviewed source anchors and stored part
placement data. Use uniform scale, translation, and reviewed rotation; do not
apply non-uniform stretching to make an incorrect candidate fit.

Default render order is:

1. `hair_back` and tail behind the character as required;
2. `body_full_attached_neck`;
3. `head_face_base`;
4. animal ears at their reviewed relationship to the head/hair;
5. brows, eyes, nose, and mouth;
6. side hair and `hair_front` in their recorded foreground order;
7. detachable accessories.

Compare the assembled image directly against the source at full-body and
face-zoom scales. Check head/body ratio, face roll, eye/brow spacing, jaw/neck
continuity, hair parting, ears, tail root, color continuity, and edge residue.

Required outputs:

- `step_03_assembled_preview.png`
- `step_03_source_comparison.png`
- `step_03_assembly.json`

## Required Preview Page

The character preview must expose the three review images in order: face
analysis, part contract/candidate review, then assembly comparison. It must
also state the current gate status. A blocked stage-3 preview is valid and
preferable to a composition that hides rejected parts.

## Reuse Checklist

Before separating parts for a new character:

1. Copy the project spec template and set `part_separation_workflow.required`
   to `true`.
2. Produce and review stage 1 before writing generation prompts.
3. Produce stage 2 contract, generate candidates in parallel, and review them.
4. Run the origin validator and resolve every rejection.
5. Assemble only after the stage 2 gate passes, then publish the stage 3
   comparison preview.
