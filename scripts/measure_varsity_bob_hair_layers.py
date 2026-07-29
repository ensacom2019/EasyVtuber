"""Record source-traced coarse front, side, and back hair guides."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "generated" / "varsity_bob" / "hair_layer_measurement_v24.json"


HAIR_FRONT = {
    "parting_root": [441, 94],
    "parting_measurement": "source radial-ink convergence; strongest local corner at [441, 94], not the outer silhouette apex",
    "root_rays": [
        [[441, 94], [430, 101], [417, 111], [404, 124], [390, 140], [376, 160], [363, 184], [351, 211]],
        [[441, 94], [434, 104], [426, 115], [416, 128], [405, 144], [395, 163], [383, 188], [371, 207]],
        [[441, 94], [438, 106], [433, 120], [428, 137], [422, 156], [416, 177], [407, 198], [397, 211]],
        [[441, 94], [447, 105], [455, 117], [464, 134], [474, 155], [485, 180], [496, 207]],
    ],
    "bang_tip_sections": [
        [[351, 219], [354, 216], [357, 211], [360, 205], [363, 199], [366, 194]],
        [[372, 207], [374, 204], [376, 201]],
        [[382, 209], [384, 206], [386, 204], [388, 207]],
        [[390, 193], [392, 190], [394, 186], [396, 184]],
        [[398, 203], [400, 202], [402, 196], [404, 193], [406, 190], [408, 187], [410, 183], [412, 179]],
        [[414, 208], [416, 206], [418, 205], [420, 203], [422, 201], [424, 199], [426, 202], [428, 200], [430, 197], [432, 193], [434, 190], [436, 186], [438, 182], [440, 177], [442, 175]],
        [[444, 199], [446, 188], [448, 181], [450, 172], [452, 161], [454, 149], [456, 151], [458, 155], [460, 159], [462, 163], [464, 167], [466, 172], [468, 176], [470, 179], [472, 183]],
        [[474, 175], [476, 177], [478, 180], [480, 182], [482, 185], [484, 187], [486, 192], [488, 192], [490, 193], [492, 196], [494, 208]],
    ],
    "bang_tip_measurement": "skin-colour transition sampled every 2px, split where adjacent boundary samples jump more than 12px; far-left occluded tip is manually ink-traced",
    "front_side_seam_left": [[441, 94], [430, 101], [417, 111], [404, 124], [390, 140], [376, 160], [363, 184], [351, 211], [351, 219]],
    "front_side_seam_right": [[441, 94], [447, 105], [455, 117], [464, 134], [474, 155], [485, 180], [496, 207], [494, 208]],
    "coverage_artifacts": {
        "visible_geometry_mask": "outputs/generated/varsity_bob/front_hair_visible_coverage_mask_v1.png",
        "preview_overlay": "outputs/generated/varsity_bob/front_hair_visible_coverage_overlay_v1.png",
        "review": "outputs/generated/varsity_bob/front_hair_visible_coverage_review_v1.png",
        "report": "outputs/generated/varsity_bob/front_hair_visible_coverage_report_v1.json",
    },
    "user_boundary_reference": {
        "source_image": "workspace/source_character/varsity_bob/user_front_hair_reference_v1.png",
        "mapped_overlay": "outputs/generated/varsity_bob/front_hair_user_boundary_overlay_v1.png",
        "mapped_review": "outputs/generated/varsity_bob/front_hair_user_boundary_mapped_review_v1.png",
        "report": "outputs/generated/varsity_bob/front_hair_user_boundary_report_v1.json",
        "ownership_regions": ["main_fringe", "viewer_left_temple_lock", "viewer_right_ear_front_lock"],
        "state": "coarse_ownership_reference_only_not_rendered",
    },
    "source_ink_trace": {
        "trace": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_mask.png",
        "overlay": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_overlay.png",
        "smooth_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v3_smooth_alpha.png",
        "detail_edge_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_detail_edge_mask.png",
        "hair_skin_edge_mask": "outputs/generated/varsity_bob/front_hair_boundary_v3_hair_skin_edge_mask.png",
        "review": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_review.png",
        "report": "outputs/generated/varsity_bob/front_hair_boundary_v3_source_edge_report.json",
        "user_boundary_reference": "workspace/source_character/varsity_bob/user_front_hair_boundary_reference_v3.png",
        "ownership_regions": ["main_fringe", "viewer_left_temple_lock"],
        "analysis_only_independent_regions": ["viewer_right_ear_front_lock"],
        "quality_report": "outputs/generated/varsity_bob/front_hair_boundary_quality_v1.json",
        "quality_review": "outputs/generated/varsity_bob/front_hair_boundary_quality_review_v1.png",
        "state": "active_darkest_source_ink_v12",
        "coarse_extent_preserved": False,
        "mapped_boundary_bbox": [321, 91, 512, 289],
        "source_edge_component_count": 1,
        "source_edge_pixel_count": 488,
        "source_edge_snap_radius_px": 5.5,
        "boundary_extraction": "largest enclosed main-fringe contour rooted at the reviewed parting; independent marker branches excluded",
        "invented_internal_splines_rendered": False,
        "outer_boundaries_source_snapped": True,
        "outer_boundary_line_width_px": 1,
        "path_simplify_epsilon_px": 1.35,
        "render_supersample": 4,
        "cap_curve": "single cubic smoothing spline; lower bang corners preserved",
        "internal_dark_mass_boundaries_rendered": False,
        "outer_boundaries_only_rendered": False,
        "user_reviewed_connected_strand_seams_rendered": True,
        "semantic_silhouette_trace": {
            "reference": "workspace/source_character/varsity_bob/user_front_hair_connected_strands_reference_v1.png",
            "reference_role": "ownership and search-region reference only; red pixels are not rendered",
            "source_mask": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_source_mask_v4.png",
            "left_lock_alpha": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_alpha_v4.png",
            "combined_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v7_semantic_silhouette_alpha.png",
            "combined_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v7_semantic_silhouette_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_review_v4.png",
            "report": "outputs/generated/varsity_bob/front_hair_semantic_silhouette_report_v4.json",
            "state": "active_single_silhouette_with_source_inspected_left_lock_v4",
        },
        "reviewed_return_edges": {
            "reference": "workspace/source_character/varsity_bob/user_front_hair_return_edges_reference_v5.png",
            "reference_role": "four yellow search paths only; yellow pixels and the round marker dot are never rendered",
            "mapped_mask": "outputs/generated/varsity_bob/front_hair_return_edges_mapped_mask_v5.png",
            "source_mask": "outputs/generated/varsity_bob/front_hair_return_edges_source_mask_v5.png",
            "seam_alpha": "outputs/generated/varsity_bob/front_hair_return_edges_alpha_v5.png",
            "combined_alpha": "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_alpha.png",
            "combined_overlay": "outputs/generated/varsity_bob/front_hair_boundary_v15_darkest_ink_overlay.png",
            "review": "outputs/generated/varsity_bob/front_hair_return_edges_review_v7_material_aware.png",
            "report": "outputs/generated/varsity_bob/front_hair_return_edges_report_v7.json",
            "material_review": "outputs/generated/varsity_bob/front_hair_material_classification_review_v1.png",
            "state": "active_darkest_source_ink_with_brow_subtraction_v12",
        },
        "selected_flyaway_double_boundaries_rendered": False,
        "selected_hair_skin_gap_boundaries_rendered": False,
        "face_feature_edges_rendered_as_hair_detail": False,
        "independent_edge_components_rendered": False,
        "active_outline_root": [441, 94],
        "outline_construction": "single closed silhouette; the lower edge alternates faceward hair tips and hairward skin notches, while the occluded left lock uses two source-inspected arms and never follows the horizontal brow curve",
        "outline_is_single_connected_component": True,
        "previous_candidate": "v6 generic paired fragments remain rejected; v8 restores only the four return edges explicitly highlighted by the user and snapped to source ink",
    },
    "coverage_policy": "front hair owns the closed main fringe plus the source-inspected viewer-left temple lock; the independent viewer-right ear-front lock and face-feature edges remain analysis-only",
    "previous_coverage_candidate": "front_hair_visible_coverage_mask_v1 retained for comparison but rejected as too narrow because it omitted both temple/ear-front locks",
    "hidden_cap_overlap": [[365, 130], [390, 112], [416, 100], [441, 94], [466, 105], [486, 126], [502, 151]],
    "bbox": [290, 88, 521, 306],
    "pivot_candidate": [430, 150],
    "render_order": "above head_face_base, face_features, ears, and hair_side",
    "draw_through_required": True,
}


HAIR_SIDE_LEFT = {
    "viewer_side": "left",
    "character_side": "right",
    "definition": "all visible non-bang hair on the viewer-left side of the parting/crown split",
    "parting_root": [441, 94],
    "parting_to_outer": [[441, 94], [437, 81], [433, 68], [428, 55], [418, 53], [402, 53]],
    "outer_edge": [[402, 53], [382, 60], [367, 72], [357, 89], [337, 109], [309, 148], [297, 175], [296, 188], [298, 196], [291, 200], [281, 200], [300, 200], [296, 214], [296, 231], [302, 243], [302, 253], [306, 267], [311, 274], [303, 280], [298, 280], [311, 278], [322, 269], [324, 279], [329, 287], [343, 299], [339, 305], [350, 292], [354, 298], [350, 296], [357, 304], [354, 307], [360, 306], [359, 301], [365, 307], [375, 311], [371, 309], [366, 301], [369, 295], [378, 300], [375, 309], [380, 306], [385, 297], [391, 305], [389, 308], [393, 305], [396, 306], [393, 303], [394, 298], [405, 307]],
    "lower_inner_boundary": [[405, 307], [407, 290], [416, 295], [423, 299], [428, 302], [432, 304]],
    "center_divide": [[441, 94], [437, 115], [434, 135], [432, 155], [431, 175], [430, 195], [431, 215], [431, 235], [430, 255], [431, 275], [432, 304]],
    "visible_crown_split": [[428, 55], [433, 68], [437, 81], [441, 94]],
    "front_hair_policy": "front bang artwork is excluded as a separate layer; hidden overlap beneath it is required",
    "ear_overlap": "side mass passes behind the visible ear; local strands that cover the ear are deferred to the front-hair overlap pass",
    "bbox": [281, 53, 432, 311],
    "pivot_candidate": [386, 155],
    "render_order": "above hair_back draw-through and below head_face_base, ears, face features, and hair_front",
    "draw_through_required": True,
    "mask_policy": "split the full non-bang hair mass at the reviewed parting/crown axis; do not reduce side hair to an ear-adjacent lock",
}


HAIR_SIDE_RIGHT = {
    "viewer_side": "right",
    "character_side": "left",
    "definition": "all visible non-bang hair on the viewer-right side of the parting/crown split",
    "parting_root": [441, 94],
    "parting_to_outer": [[441, 94], [437, 81], [433, 68], [428, 55]],
    "outer_edge": [[428, 55], [442, 63], [445, 68], [465, 69], [493, 86], [515, 113], [526, 137], [535, 170], [537, 170], [544, 185], [551, 208], [552, 220], [549, 200], [537, 171], [535, 173], [538, 189], [551, 222], [550, 244], [541, 256], [548, 247], [550, 233], [541, 210], [541, 239], [531, 270], [534, 278], [538, 281], [530, 275], [520, 288], [513, 291], [523, 279], [522, 276], [516, 283], [524, 273], [524, 269], [504, 288], [506, 289], [503, 299], [504, 290], [500, 291], [497, 296], [499, 302], [495, 296], [491, 299], [494, 296], [494, 287], [492, 286], [483, 297], [484, 304], [487, 307], [480, 302], [477, 296], [467, 304], [471, 299], [471, 295], [463, 303], [464, 308]],
    "lower_inner_boundary": [[464, 308], [459, 287], [454, 291], [450, 294], [445, 297], [441, 300], [436, 302], [432, 304]],
    "center_divide": [[441, 94], [437, 115], [434, 135], [432, 155], [431, 175], [430, 195], [431, 215], [431, 235], [430, 255], [431, 275], [432, 304]],
    "visible_crown_split": [[428, 55], [433, 68], [437, 81], [441, 94]],
    "front_hair_policy": "front bang artwork is excluded as a separate layer; hidden overlap beneath it is required",
    "ear_overlap": "side mass passes behind the visible ear; local strands that cover the ear are deferred to the front-hair overlap pass",
    "bbox": [428, 55, 552, 308],
    "pivot_candidate": [480, 156],
    "render_order": "above hair_back draw-through and below head_face_base, ears, face features, and hair_front",
    "draw_through_required": True,
    "mask_policy": "split the full non-bang hair mass at the reviewed parting/crown axis; do not reduce side hair to an ear-adjacent lock",
}


HAIR_BACK = {
    "role": "hidden draw-through underlay, not a third visible front-view hair region",
    "visible_ownership": "the source-facing outer silhouette belongs to the left/right side-hair masses after the parting split",
    "outer_left": [[402, 53], [382, 60], [367, 72], [357, 89], [337, 109], [309, 148], [297, 175], [296, 188], [298, 196], [291, 200], [281, 200], [300, 200], [296, 214], [296, 231], [302, 243], [302, 253], [306, 267], [311, 274], [303, 280], [298, 280], [311, 278], [322, 269], [324, 279], [329, 287], [343, 299], [339, 305], [350, 292], [354, 298], [350, 296], [357, 304], [354, 307], [360, 306], [359, 301], [365, 307], [375, 311], [371, 309], [366, 301], [369, 295], [378, 300], [375, 309], [380, 306], [385, 297], [391, 305], [389, 308], [393, 305], [396, 306], [393, 303], [394, 298], [405, 307]],
    "outer_right": [[402, 53], [428, 55], [442, 63], [445, 68], [465, 69], [493, 86], [515, 113], [526, 137], [535, 170], [537, 170], [544, 185], [551, 208], [552, 220], [549, 200], [537, 171], [535, 173], [538, 189], [551, 222], [550, 244], [541, 256], [548, 247], [550, 233], [541, 210], [541, 239], [531, 270], [534, 278], [538, 281], [530, 275], [520, 288], [513, 291], [523, 279], [522, 276], [516, 283], [524, 273], [524, 269], [504, 288], [506, 289], [503, 299], [504, 290], [500, 291], [497, 296], [499, 302], [495, 296], [491, 299], [494, 296], [494, 287], [492, 286], [483, 297], [484, 304], [487, 307], [480, 302], [477, 296], [467, 304], [471, 299], [471, 295], [463, 303], [464, 308]],
    "lower_inner_boundary": [[405, 307], [407, 290], [416, 295], [423, 299], [428, 302], [432, 304], [436, 302], [441, 300], [445, 297], [450, 294], [454, 291], [459, 287], [464, 308]],
    "nape_left": [[382, 312], [390, 311], [397, 306], [403, 298]],
    "nape_right": [[462, 298], [468, 305], [478, 310], [489, 309]],
    "hidden_head_overlap": [[403, 298], [392, 270], [384, 235], [381, 190], [390, 140], [407, 96], [432, 78], [459, 93], [481, 132], [491, 180], [487, 229], [475, 270], [462, 298]],
    "separate_wisp_candidates": [],
    "outer_trace_method": "largest dark connected-component external contour, simplified at 1.6px; face, neck, and garment-connected segments removed manually",
    "outer_review_scope": "visible background-facing contour only; nape and hidden head overlap are deferred",
    "mask_artifacts": {
        "drawthrough_mask": "outputs/generated/varsity_bob/back_hair_drawthrough_mask_v4.png",
        "checkerboard_review": "outputs/generated/varsity_bob/back_hair_drawthrough_mask_review_v4.png",
        "report": "outputs/generated/varsity_bob/back_hair_drawthrough_mask_report_v4.json",
    },
    "mask_policy": "fill the back-hair draw-through volume, but set source-neutral background holes outside the locked cranium to transparent; never bake source face pixels into a back-hair texture",
    "bbox": [281, 53, 552, 311],
    "pivot_candidate": [432, 126],
    "render_order": "behind head_face_base, ears, neck_base, and all front/side hair",
    "draw_through_required": True,
}


def main() -> None:
    payload = {
        "version": "varsity_bob_hair_layer_measurement_v24_reviewed_return_edges",
        "source": "workspace/source_character/varsity_bob/varsity_bob_source_v1.png",
        "coordinate_origin": "source image upper-left",
        "method": "the measured parting remains locked; the outer hair/skin silhouette stays ordered, while exactly four user-highlighted return seams are registered to the source and snapped point-by-point to real ink with brow curves excluded",
        "hair_front": HAIR_FRONT,
        "hair_side_left": HAIR_SIDE_LEFT,
        "hair_side_right": HAIR_SIDE_RIGHT,
        "hair_back": HAIR_BACK,
        "layer_order": ["hair_back", "head_face_base", "ears", "hair_side_left", "hair_side_right", "face_features", "hair_front"],
        "review_status": "four_reviewed_return_edges_qa_candidate",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
