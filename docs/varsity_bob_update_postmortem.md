# Varsity Bob Update Postmortem

## Scope

This note records the failed frontal-regeneration iteration only. The related generated assets and active snapshots are intentionally removed; this document is the retained process record.

## What Went Wrong

1. The request to make the existing split rig face forward was treated as permission to regenerate assets.
   - It was not. The requested constraint was to work from the existing parts.
2. A unified frontal candidate was promoted into the preview before the split rig itself had been updated.
   - A separate comparison candidate must never replace the active split rig implicitly.
3. New generated face and hair parts were allowed to replace a source-tracked assembly without an explicit replacement approval.
   - This discarded the visual continuity and alignment work already present in the existing parts.
4. The preview mode labels obscured the distinction between a candidate and the actual active rig.
   - The active manifest, preview title, and layer panel must identify exactly which assets are rendered.

## Rules Going Forward

1. **Preserve-first policy**: when the user says to use existing parts, keep the current asset files and adjust only registration, hierarchy, masking, and declared transforms.
2. **No silent regeneration**: image generation requires an explicit request to create or replace that semantic part. A pose goal alone is not replacement approval.
3. **Candidate isolation**: a regenerated candidate belongs in a separate review output and cannot become the default preview until the user approves it.
4. **Manifest gate**: before publishing a snapshot, compare active asset paths and hashes against the previous snapshot. If an asset changed from an existing part to a generated material, require an explicit `replacement_approved` flag.
5. **Pose-change gate**: distinguish these cases before editing:
   - Existing-part registration adjustment: translate, scale, anchor, z-order, and mask only.
   - Existing-part deformation: requires a defined mesh/warp plan and visual review.
   - New artwork: requires explicit generation/replacement approval.
6. **Preview truthfulness**: the default preview, layer panel, and parts page must use the same active manifest. Candidate previews get a different filename and visible `candidate` label.
7. **Validation before publishing**: verify original body asset hash is unchanged, verify the active asset whitelist contains no stale files, and render a source-overlay comparison before changing the default page.

## Existing-Part Workflow

1. Freeze the current active manifest and make a non-destructive snapshot.
2. Measure the source head center, eye line, jaw center, crown, and neck anchor.
3. Apply small registration changes to existing layers in this order: body/neck anchor, back hair, head base, eyes/brows/nose/mouth, side hair, front hair.
4. Review at 100% with source opacity, then inspect the separated layer view.
5. Publish only the adjusted existing assets and write the exact offsets to the active manifest.

## Code Improvements Needed

- Move active-version selection out of hard-coded preview JavaScript and into one manifest file.
- Add a `material_origin` field per part: `user_provided`, `existing_generated`, `new_generated`, or `source_visible`.
- Add a build-time guard that refuses to publish `new_generated` parts when preserve-first mode is active.
- Add a preview banner that reads the active manifest version instead of manually typed version text.
- Keep comparison candidates under a dedicated `candidates/` directory so they cannot be loaded accidentally by the active preview.
