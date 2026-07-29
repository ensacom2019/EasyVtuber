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
