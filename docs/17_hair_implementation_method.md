# Hair Implementation Method

This is the executable production rule for generated Live2D hair. It replaces
the failed approach of generating a head-shaped wig and then trying to crop it
into front, side, and back layers.

## Fixed Order

1. Freeze the source canvas, face frame, jaw contour, ear roots, neck top, and
   scalp parting anchor.
2. Build analysis-only maps for hair silhouette, hair/skin edge, crown-connected
   dark ink, root-to-tip flow, face-feature exclusions, ear exclusions, and
   occlusion order.
3. Lock an ownership contract before generating any art:
   `hair_back`, `hair_side_viewer_left`, `hair_side_viewer_right`, and
   `hair_front`. Enable extra locks only when they have a distinct root,
   silhouette contribution, or motion role.
4. For every approved slot, create a **new-art prompt contract** that states
   its root, complete visible tip, allowed underlap, z-order, and prohibited
   anatomy. Generate the contracts in parallel only after they are locked.
5. Remove the chroma background, isolate only cells from newly generated
   atlases, and preserve full alpha bounds. Never turn an original reference
   crop into a part.
6. Assemble in the fixed order:

```text
back hair
  -> body + attached neck
  -> head/face skin base
  -> brows and detailed facial parts
  -> side hair that lies in front of the face
  -> front bangs
  -> hair accessories
```

   Place back hair and fringe from the shared parting/crown anchor. Apply only
   a uniform scale to every generated hair asset. Place face-frame locks from
   temple/cheek anchors, never from the outer hair bbox.

7. Run source-overlay, face-zoom, full-assembly, and motion previews. A part
   is promoted only when both geometry and visual-quality gates pass.

## Ownership Contracts

### Back Hair

- Owns the mass behind skull, ears, jaw, neck, and body.
- Must provide hidden overlap beneath the head and side layers.
- Contains no ear, face, clothing, or accessory pixels.

### Side Hair

- Starts at the approved parting or scalp/ear root.
- Retains its whole exterior silhouette and natural tip; it is never cut to a
  face rectangle.
- Is marked `front` or `back` relative to the jaw/ear for each visible span.
- When visible beside the face, it is generated as a tapered panel with root
  width, inner/outer contours, tonal volume, and a source-guided curved tip;
  never as a straight vertical strip.

### Front Hair

- Is a crown-connected foreground perimeter from parting to eyebrow/forehead
  boundary and back through each approved return edge.
- Excludes skin, brows, lashes, eyes, ears, neck, side locks, back hair, and
  accessories.
- Does not include a full scalp cap, an oval face hole, or a long cheek/neck
  lock. Those are back/side ownership failures.

### Detail Locks

- Create an independent lock only when it has a distinct root/pivot, visible
  tip, overlap role, signature value, or motion requirement.
- Store `root_anchor`, `tip_extent`, `flow`, `underlap`, `pivot`, and
  `z_order`; a bare tight-crop bbox is insufficient.

## Required Validation

- hair/skin boundary follows source material, not nearby brows or lashes;
- parting and root continuity hold across front, side, and back;
- all tips are complete and no source/background residue remains;
- front/back/side use one base-shadow-highlight relationship;
- ears and accessories are independent parts, never painted into hair;
- head turn, breathing, and hair sway reveal no seam or hidden anatomy;
- a visual reviewer accepts the result separately from numeric placement.

For every front/back change, save the isolated back core, front/side contact
sheet, source face-zoom comparison, and front/side-hidden motion review. The
complete contract is in `docs/18_front_back_hair_generation_rules.md`.

## Hard Rejections

- whole-wig/head-cap candidate presented as front hair;
- face-shaped opening or skin/ear/neck painted into a hair asset;
- side hair truncated to fit the head base;
- source crop, automatic background-removal crop, or user markup used as the
  final part art;
- successful coordinate metrics used to override visibly wrong hair art.
