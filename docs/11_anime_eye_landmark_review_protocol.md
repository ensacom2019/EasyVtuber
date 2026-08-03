# Anime Eye Landmark Review Protocol

This protocol is for source-guided Live2D face placement. It prevents a
generic face box, a mirrored eye contour, or an unreviewed detector result from
becoming a final eye anchor.

## Evidence Sources

- `hysts/anime-face-detector` provides a near-frontal anime face detector and
  28 HRNetV2 landmarks. Its eye points are a candidate measurement, not art
  that can be cropped into the model.
- The immutable character source is the placement authority.
- The published detector result must be drawn over the source at face zoom and
  visually checked before it is promoted into a semantic guide.

References:

- https://github.com/hysts/anime-face-detector
- https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python
- https://docs.live2d.com/en/cubism-editor-manual/mesh-edit-manual/

## Measurement Sequence

1. Run the anime detector on the whole source image, using CPU when no CUDA
   runtime is present.
2. Reject the run unless exactly one near-frontal face is detected and every
   eye landmark has at least 0.80 confidence.
3. Use the six landmark points of each eye independently. Three points define
   the upper lid; the remaining three define the lower lid. Never mirror one
   eye to create the other.
4. Calculate the eye baseline from the two eye contour centers. It is the face
   roll for feature placement, not permission to rotate the head silhouette.
5. Locate the iris with a source-specific pigment centroid inside the detected
   eye polygon. In varsity_bob, the warm high-saturation iris pigment is used.
6. Draw the result on an enlarged source crop. Reject it if any lid point is
   outside the visible lash boundary or if either iris cross is outside the
   visible iris.
7. Copy only the accepted coordinates to the semantic guide and preview.
8. Run `scripts/validate_varsity_bob_eye_guide.py` before preview review.

## Live2D Use

The guide only establishes placement. When artwork generation is approved,
each eye still needs separate sclera, iris, pupil, upper lash, lower lash,
eyelid, highlight, and shadow layers. Live2D recommends deliberate ArtMesh
editing for facial detail so those layers can deform without rectangular crop
edges or unintended stretching.

## Tight Visible Eye-Part Bounds

The detector eye polygon is an analysis seed only. The final source guide and
the exported eye part use one **tight visible bounding box** per eye. Do not
add a second, larger grey "support box" to the review overlay: it obscures
which source pixels the part is supposed to own.

### What Belongs in the Visible Box

Trace the source in this order for each viewer-side eye, independently:

1. Find the complete upper-lid/lash path, including its thin outer tail.
2. Find the sclera and lower-lid/lash extent that are visibly attached to that
   eye.
3. Locate the iris/pupil center and verify it remains inside the proposed box.
4. Stop at the nose-facing blank region. Empty facial skin between an inner
   eyelid end and the nose is **not** part of the eye image.
5. Stop below the last visible lower-lid or lash pixel. The skin below it is
   not hidden eye padding.

For a front-facing character, this normally makes the eye bounds asymmetric:

```text
viewer-left eye:  include left outer tail; exclude right nose-facing gap
viewer-right eye: include right outer tail; exclude left nose-facing gap
```

Do not make the two boxes mirror images just because the pose is front-facing.
The source line work, lid tails, eye opening, iris position, and inner skin
gap can differ by side.

### Required Coordinates

Store the following source-reviewed data for every eye. These are semantic
guide data, not source-image crops.

```json
{
  "part_id": "face_eye_core_viewer_left",
  "visible_bbox": [left, top, right, bottom],
  "outer_tail_anchor": [x, y],
  "inner_lid_end": [x, y],
  "iris_center": [x, y],
  "top_lid_baseline": [[x, y], [x, y]],
  "lower_lid_extent": [[x, y], [x, y]],
  "source_pixel_reuse": false
}
```

`visible_bbox` is the only placement rectangle used by preview comparison and
part assembly. A renderer may retain one or two transparent antialiasing
pixels inside the PNG alpha, but that export implementation detail must not be
displayed as a larger semantic region or used to rescale the eye.

### Placement Rule

1. Generate or redraw a new eye part from the reviewed source guide. Never
   crop the source eye into the final PNG.
2. Crop only generated transparent padding, then place the part against its
   `visible_bbox` without independent X/Y stretching.
3. Compare the original at face zoom: cyan for the source `visible_bbox`,
   magenta for the assembled part bounds.
4. Verify the outer tail reaches the source tail, the nose-facing inner gap is
   still visible, and the lower skin gap remains visible.
5. Verify iris center separately from the box center. An asymmetric eyelid
   tail means the iris is often not at the visual-box midpoint.

If a candidate fills the whole detector rectangle, expands across the
nose-facing skin gap, or drops the outer eyelid tail, reject it. Do not solve
the failure by adding a larger support rectangle or by stretching the current
eye art until its box happens to match.

### Acceptance Checklist

- Each side has a separately reviewed visible bbox; no mirrored-box shortcut.
- The outer lid tail is inside the bbox and visible in the assembled preview.
- The nose-facing gap and lower skin gap remain outside the bbox.
- Iris center, upper lid, lower lid, and tail anchors are checked against the
  source at face zoom.
- The assembled part bounds match the source visible bounds before eye blink
  or eye-ball rigging begins.
- Final art provenance records `source_pixel_reuse: false`.
