from __future__ import annotations

from copy import deepcopy


RIG_RULES_VERSION = "chisa_rig_rules_v7_expression_sources_head_attachment"
SOURCE_RULES_VERSION = "chisa_source_alignment_v11_source_shape_guard"
FACE_RIG_VERSION = "live2d_detailed_face_rig_v4_expression_art"
CANVAS = (1024, 1536)


# These are the source-placement layers handled by the browser alignment tool.
# The three legacy eye/mouth layers are input art for semantic decomposition and
# are not emitted as final Cubism ArtMeshes.
REQUIRED_LAYERS = (
    "hair_back",
    "body_merged",
    "head_face_base",
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    "face_eye_viewer_left",
    "face_eye_viewer_right",
    "face_nose",
    "face_mouth",
    "hair_front",
    "accessory_hair_ribbon",
    "accessory_necktie",
)

LEGACY_FACE_SOURCE_LAYERS = (
    "face_eye_viewer_left",
    "face_eye_viewer_right",
    "face_mouth",
)

EYE_SIDES = ("viewer_left", "viewer_right")
EYE_COMPONENTS = (
    "sclera",
    "shadow",
    "iris",
    "pupil",
    "highlight",
    "lower_lash",
    "upper_lash",
    "eyelid",
    "smile",
)
VISEME_COMPONENTS = (
    "viseme_a",
    "viseme_i",
    "viseme_u",
    "viseme_e",
    "viseme_o",
)
MOUTH_COMPONENTS = (
    "cavity",
    "teeth",
    "tongue",
    "upper_lip",
    "lower_lip",
    "corner_left",
    "corner_right",
    *VISEME_COMPONENTS,
)


def eye_layer(side: str, component: str) -> str:
    return f"face_eye_{side}_{component}"


EYE_LAYERS = tuple(eye_layer(side, component) for side in EYE_SIDES for component in EYE_COMPONENTS)
MOUTH_LAYERS = tuple(f"face_mouth_{component}" for component in MOUTH_COMPONENTS)

FACE_LAYERS = (
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    *EYE_LAYERS,
    "face_nose",
    *MOUTH_LAYERS,
)

HEAD_LAYERS = (
    "hair_back",
    "hair_crown",
    "head_face_base",
    *FACE_LAYERS,
    "hair_front",
    "accessory_hair_ribbon",
)

PACKAGE_LAYERS = (
    "hair_back",
    "body_merged",
    "head_face_base",
    "hair_crown",
    *FACE_LAYERS,
    "hair_front",
    "accessory_hair_ribbon",
    "accessory_necktie",
)


# Placement z-values remain compatible with the manual alignment data.
PLACEMENT_LAYER_Z = {
    "hair_back": 10,
    "body_merged": 20,
    "head_face_base": 30,
    "face_brow_viewer_left": 42,
    "face_brow_viewer_right": 42,
    "face_eye_viewer_left": 43,
    "face_eye_viewer_right": 43,
    "face_nose": 44,
    "face_mouth": 45,
    "hair_front": 50,
    "accessory_hair_ribbon": 57,
    "accessory_necktie": 60,
}


# Final package order. Front hair remains above every facial ArtMesh.
LAYER_Z = {
    "hair_back": 10,
    "body_merged": 20,
    "head_face_base": 30,
    "hair_crown": 35,
    "face_eye_viewer_left_sclera": 40,
    "face_eye_viewer_right_sclera": 40,
    "face_eye_viewer_left_shadow": 41,
    "face_eye_viewer_right_shadow": 41,
    "face_eye_viewer_left_iris": 42,
    "face_eye_viewer_right_iris": 42,
    "face_eye_viewer_left_pupil": 43,
    "face_eye_viewer_right_pupil": 43,
    "face_eye_viewer_left_highlight": 44,
    "face_eye_viewer_right_highlight": 44,
    "face_eye_viewer_left_lower_lash": 45,
    "face_eye_viewer_right_lower_lash": 45,
    "face_eye_viewer_left_upper_lash": 46,
    "face_eye_viewer_right_upper_lash": 46,
    "face_eye_viewer_left_eyelid": 47,
    "face_eye_viewer_right_eyelid": 47,
    "face_eye_viewer_left_smile": 48,
    "face_eye_viewer_right_smile": 48,
    "face_brow_viewer_left": 50,
    "face_brow_viewer_right": 50,
    "face_nose": 54,
    "face_mouth_cavity": 56,
    "face_mouth_teeth": 57,
    "face_mouth_tongue": 58,
    "face_mouth_upper_lip": 59,
    "face_mouth_lower_lip": 60,
    "face_mouth_corner_left": 61,
    "face_mouth_corner_right": 61,
    "face_mouth_viseme_a": 62,
    "face_mouth_viseme_i": 63,
    "face_mouth_viseme_u": 64,
    "face_mouth_viseme_e": 65,
    "face_mouth_viseme_o": 66,
    "hair_front": 70,
    "accessory_hair_ribbon": 80,
    "accessory_necktie": 90,
}


# Parent-first hierarchy. Eyeballs are nested below their eye deformers so
# blink/smile and gaze can be keyed independently.
DEFORMER_PARENTS = {
    "Root": None,
    "D_Body": "Root",
    "D_Breath": "D_Body",
    "D_Head": "D_Breath",
    "D_HeadXYZ": "D_Head",
    "D_HairCommon": "D_HeadXYZ",
    "D_HairBack": "D_HairCommon",
    "D_HairCrown": "D_HairCommon",
    "D_Face": "D_HeadXYZ",
    "D_EyeL": "D_Face",
    "D_EyeBallL": "D_EyeL",
    "D_EyeR": "D_Face",
    "D_EyeBallR": "D_EyeR",
    "D_Mouth": "D_Face",
    "D_HairFront": "D_HairCommon",
    "D_Ribbon": "D_HairCommon",
    "D_Necktie": "D_Breath",
}

LAYER_DEFORMERS = {
    "hair_back": "D_HairBack",
    "body_merged": "D_Breath",
    "head_face_base": "D_HeadXYZ",
    "hair_crown": "D_HairCrown",
    "face_brow_viewer_left": "D_Face",
    "face_brow_viewer_right": "D_Face",
    "face_nose": "D_Face",
    "hair_front": "D_HairFront",
    "accessory_hair_ribbon": "D_Ribbon",
    "accessory_necktie": "D_Necktie",
}
for side, eye_deformer, ball_deformer in (
    ("viewer_left", "D_EyeL", "D_EyeBallL"),
    ("viewer_right", "D_EyeR", "D_EyeBallR"),
):
    for component in EYE_COMPONENTS:
        LAYER_DEFORMERS[eye_layer(side, component)] = (
            ball_deformer if component in {"iris", "pupil", "highlight"} else eye_deformer
        )
for component in MOUTH_COMPONENTS:
    LAYER_DEFORMERS[f"face_mouth_{component}"] = "D_Mouth"


FACE_RIG_CLIPPING = {
    eye_layer(side, component): eye_layer(side, "sclera")
    for side in EYE_SIDES
    for component in ("shadow", "iris", "pupil", "highlight")
}
FACE_RIG_CLIPPING.update(
    {
        "face_mouth_teeth": "face_mouth_cavity",
        "face_mouth_tongue": "face_mouth_cavity",
    }
)

FACE_RIG_DEFAULT_OPACITY = {name: 1.0 for name in EYE_LAYERS + MOUTH_LAYERS}
for side in EYE_SIDES:
    FACE_RIG_DEFAULT_OPACITY[eye_layer(side, "eyelid")] = 0.0
    FACE_RIG_DEFAULT_OPACITY[eye_layer(side, "smile")] = 0.0
for component in ("cavity", "teeth", "tongue"):
    FACE_RIG_DEFAULT_OPACITY[f"face_mouth_{component}"] = 0.0
for component in VISEME_COMPONENTS:
    FACE_RIG_DEFAULT_OPACITY[f"face_mouth_{component}"] = 0.0

FACE_RIG_SOURCE_LAYER = {
    eye_layer(side, component): f"face_eye_{side}"
    for side in EYE_SIDES
    for component in EYE_COMPONENTS
}
FACE_RIG_SOURCE_LAYER.update({name: "face_mouth" for name in MOUTH_LAYERS})


def _parameter(
    parameter_id: str,
    name: str,
    minimum: float,
    default: float,
    maximum: float,
    deformer_targets: list[str],
    targets: list[str],
    *,
    parameter_type: str = "standard",
    weight_limit_group: str | None = None,
) -> dict:
    item = {
        "id": parameter_id,
        "name": name,
        "min": minimum,
        "default": default,
        "max": maximum,
        "deformer_targets": deformer_targets,
        "targets": targets,
        "parameter_type": parameter_type,
    }
    if weight_limit_group:
        item["weight_limit_group"] = weight_limit_group
    return item


LEFT_EYE_LAYERS = [eye_layer("viewer_left", component) for component in EYE_COMPONENTS]
RIGHT_EYE_LAYERS = [eye_layer("viewer_right", component) for component in EYE_COMPONENTS]
LEFT_EYEBALL_LAYERS = [eye_layer("viewer_left", component) for component in ("iris", "pupil", "highlight")]
RIGHT_EYEBALL_LAYERS = [eye_layer("viewer_right", component) for component in ("iris", "pupil", "highlight")]
VISEME_PARAMETER_IDS = ("ParamMouthA", "ParamMouthI", "ParamMouthU", "ParamMouthE", "ParamMouthO")
VISEME_COMPONENT_BY_PARAMETER = {
    parameter_id: f"viseme_{parameter_id[-1].lower()}"
    for parameter_id in VISEME_PARAMETER_IDS
}

PARAMETERS = (
    _parameter("ParamAngleX", "Head Angle X", -30, 0, 30, ["D_HeadXYZ"], list(HEAD_LAYERS)),
    _parameter("ParamAngleY", "Head Angle Y", -30, 0, 30, ["D_HeadXYZ"], list(HEAD_LAYERS)),
    _parameter("ParamAngleZ", "Head Angle Z", -30, 0, 30, ["D_HeadXYZ"], list(HEAD_LAYERS)),
    _parameter("ParamBodyAngleX", "Body Angle X", -10, 0, 10, ["D_Body"], list(PACKAGE_LAYERS)),
    _parameter("ParamBodyAngleY", "Body Angle Y", -10, 0, 10, ["D_Body"], list(PACKAGE_LAYERS)),
    _parameter("ParamBodyAngleZ", "Body Angle Z", -10, 0, 10, ["D_Body"], list(PACKAGE_LAYERS)),
    _parameter("ParamEyeLOpen", "Viewer Left Eye Open", 0, 1, 1, ["D_EyeL"], LEFT_EYE_LAYERS),
    _parameter("ParamEyeROpen", "Viewer Right Eye Open", 0, 1, 1, ["D_EyeR"], RIGHT_EYE_LAYERS),
    _parameter("ParamEyeLSmile", "Viewer Left Eye Smile", 0, 0, 1, ["D_EyeL"], LEFT_EYE_LAYERS),
    _parameter("ParamEyeRSmile", "Viewer Right Eye Smile", 0, 0, 1, ["D_EyeR"], RIGHT_EYE_LAYERS),
    _parameter(
        "ParamEyeBallX",
        "Eye Ball X",
        -1,
        0,
        1,
        ["D_EyeBallL", "D_EyeBallR"],
        LEFT_EYEBALL_LAYERS + RIGHT_EYEBALL_LAYERS,
    ),
    _parameter(
        "ParamEyeBallY",
        "Eye Ball Y",
        -1,
        0,
        1,
        ["D_EyeBallL", "D_EyeBallR"],
        LEFT_EYEBALL_LAYERS + RIGHT_EYEBALL_LAYERS,
    ),
    _parameter(
        "ParamEyeBallForm",
        "Eye Ball Form",
        -1,
        0,
        1,
        ["D_EyeBallL", "D_EyeBallR"],
        LEFT_EYEBALL_LAYERS + RIGHT_EYEBALL_LAYERS,
    ),
    _parameter("ParamBrowLY", "Viewer Left Brow Y", -1, 0, 1, ["ArtMesh_face_brow_viewer_left"], ["face_brow_viewer_left"]),
    _parameter("ParamBrowRY", "Viewer Right Brow Y", -1, 0, 1, ["ArtMesh_face_brow_viewer_right"], ["face_brow_viewer_right"]),
    _parameter("ParamMouthOpenY", "Mouth Open", 0, 0, 1, ["D_Mouth"], list(MOUTH_LAYERS)),
    _parameter("ParamMouthForm", "Mouth Form", -1, 0, 1, ["D_Mouth"], list(MOUTH_LAYERS)),
    *tuple(
        _parameter(
            parameter_id,
            f"Mouth Viseme {parameter_id[-1]}",
            0,
            0,
            1,
            ["D_Mouth"],
            list(MOUTH_LAYERS),
            parameter_type="blend_shape",
            weight_limit_group="MouthViseme",
        )
        for parameter_id in VISEME_PARAMETER_IDS
    ),
    _parameter("ParamBreath", "Breath", 0, 0, 1, ["D_Breath"], list(PACKAGE_LAYERS)),
    _parameter(
        "ParamHairCommonSway",
        "Hair Common Sway",
        -1,
        0,
        1,
        ["D_HairCommon"],
        ["hair_back", "hair_crown", "hair_front", "accessory_hair_ribbon"],
    ),
    _parameter("ParamHairBackSway", "Back Hair Sway", -1, 0, 1, ["D_HairBack"], ["hair_back"]),
    _parameter("ParamHairFrontSway", "Front Hair Sway", -1, 0, 1, ["D_HairFront"], ["hair_front"]),
    _parameter("ParamRibbonSway", "Hair Ribbon Sway", -1, 0, 1, ["D_Ribbon"], ["accessory_hair_ribbon"]),
    _parameter("ParamNecktieSway", "Necktie Sway", -1, 0, 1, ["D_Necktie"], ["accessory_necktie"]),
)


PREVIEW_RENDERER = {
    "clipping": "destination_in_group_v2_expression_art",
    "shared_deformer_pivots": True,
    "root_pinned_secondary_motion": True,
}


PREVIEW_RULES = {
    "body": {
        "angle_x_px_per_unit": 0.4,
        "angle_y_px_per_unit": -0.3,
        "angle_y_scale_per_unit": 0.001,
        "angle_z_rad_per_unit": 0.004,
        "breath_y_px": -1.8,
        "breath_scale_y": 0.004,
    },
    "head": {
        "angle_x_px": 3.2,
        "angle_y_px": 1.4,
        "angle_y_scale": 0.012,
        "angle_z_rad": 0.065,
        "breath_secondary_y_px": 0.0,
        "attachment_y_from_head_bottom_px": 1.0,
    },
    "face": {"angle_x_parallax_px": 1.2, "angle_y_parallax_px": -0.8},
    "hair_common": {"sway_x_px": 4.2, "sway_y_px": 0.6, "sway_rotation_rad": 0.018},
    "hair_front": {
        "pivot_canvas": [515.0, 112.0],
        "sway_x_px": 0.0,
        "sway_rotation_rad": 0.004,
        "angle_y_counter_px": -0.2,
        "breath_lag_y_px": 0.1,
    },
    "hair_back": {
        "pivot_canvas": [515.0, 112.0],
        "sway_x_px": 0.0,
        "sway_rotation_rad": 0.005,
        "body_angle_z_counter_rad_per_unit": -0.00035,
    },
    "ribbon": {
        "pivot_canvas": [430.0, 157.0],
        "sway_x_px": 0.0,
        "sway_rotation_rad": 0.055,
    },
    "necktie": {"sway_x_px": 11.0, "sway_rotation_rad": 0.06},
    "eye": {
        "closed_scale_y": 0.08,
        "upper_lid_close_y_px": 4.8,
        "lower_lid_close_y_px": -2.8,
        "gaze_x_px": 3.2,
        "gaze_y_px": -2.2,
        "smile_close_bias": 1.0,
        "ball_form_scale": 0.12,
    },
    "brow": {"move_y_px": -4.0, "rotation_rad": 0.035},
    "mouth": {
        "lip_open_y_px": 5.2,
        "form_scale_x": 0.2,
        "corner_smile_y_px": -2.0,
        "visemes": {
            "ParamMouthA": {"sx": 1.08, "sy": 1.0, "open": 1.0, "round": 0.0, "teeth": 0.82, "tongue": 1.0},
            "ParamMouthI": {"sx": 1.28, "sy": 0.34, "open": 0.34, "round": 0.0, "teeth": 0.62, "tongue": 0.2},
            "ParamMouthU": {"sx": 0.68, "sy": 0.58, "open": 0.48, "round": 0.75, "teeth": 0.12, "tongue": 0.3},
            "ParamMouthE": {"sx": 1.2, "sy": 0.48, "open": 0.46, "round": 0.0, "teeth": 0.68, "tongue": 0.35},
            "ParamMouthO": {"sx": 0.72, "sy": 1.08, "open": 0.86, "round": 1.0, "teeth": 0.04, "tongue": 0.38},
        },
    },
}


IDLE_MOTION_KEYS = {
    "ParamBreath": [(0, 0.15), (1, 1.0), (2, 0.2), (3, 0.9), (4, 0.15)],
    "ParamEyeLOpen": [(0, 1), (1.45, 1), (1.55, 0), (1.68, 1), (4, 1)],
    "ParamEyeROpen": [(0, 1), (1.45, 1), (1.55, 0), (1.68, 1), (4, 1)],
    "ParamAngleX": [(0, 0.4), (1, -2.2), (2, 1.2), (3, 2.0), (4, 0.4)],
    "ParamAngleY": [(0, 0.8), (1, -4.2), (2, 1.1), (3, -3.4), (4, 0.8)],
    "ParamAngleZ": [(0, -0.4), (1, 1.6), (2, -0.9), (3, 1.1), (4, -0.4)],
    "ParamHairCommonSway": [(0, 0.03), (1, 0.2), (2, -0.15), (3, 0.13), (4, 0.03)],
    "ParamHairBackSway": [(0, 0), (1, -0.1), (2, 0.08), (3, -0.08), (4, 0)],
    "ParamHairFrontSway": [(0, 0.02), (1, 0.1), (2, -0.08), (3, 0.08), (4, 0.02)],
    "ParamRibbonSway": [(0, 0), (1, -0.45), (2, 0.35), (3, -0.25), (4, 0)],
    "ParamNecktieSway": [(0, 0), (1, 0.35), (2, -0.25), (3, 0.2), (4, 0)],
}

HEAD_TEST_MOTION_KEYS = {
    "ParamAngleX": [(0, 0), (1, -15), (2, 15), (3, 0), (4.5, 8), (6, 0)],
    "ParamAngleY": [(0, 0), (1.5, 10), (3, -10), (4.5, 5), (6, 0)],
    "ParamAngleZ": [(0, 0), (1.5, -6), (3, 6), (4.5, -3), (6, 0)],
    "ParamEyeBallX": [(0, 0), (1, -0.7), (2, 0.7), (3, 0), (6, 0)],
    "ParamEyeBallY": [(0, 0), (1.5, 0.5), (3, -0.5), (6, 0)],
    "ParamHairCommonSway": [(0, 0), (1, 0.34), (2, -0.34), (3, 0), (4.5, -0.18), (6, 0)],
}

FACE_TEST_MOTION_KEYS = {
    "ParamEyeLOpen": [(0, 1), (0.65, 1), (0.78, 0), (0.95, 1), (8, 1)],
    "ParamEyeROpen": [(0, 1), (0.65, 1), (0.78, 0), (0.95, 1), (8, 1)],
    "ParamEyeBallX": [(0, 0), (1.1, -0.8), (1.6, 0.8), (2.1, 0), (8, 0)],
    "ParamEyeBallY": [(0, 0), (1.1, 0.5), (1.6, -0.5), (2.1, 0), (8, 0)],
    "ParamEyeLSmile": [(0, 0), (6.8, 0), (7.2, 1), (7.7, 0), (8, 0)],
    "ParamEyeRSmile": [(0, 0), (6.8, 0), (7.2, 1), (7.7, 0), (8, 0)],
    "ParamMouthOpenY": [(0, 0), (2.2, 0), (2.5, 0.85), (6.65, 0.85), (7.0, 0.35), (8, 0)],
    "ParamMouthForm": [(0, 0), (6.7, 0), (7.2, 1), (7.7, 0), (8, 0)],
    "ParamMouthA": [(0, 0), (2.2, 0), (2.5, 1), (2.9, 0), (8, 0)],
    "ParamMouthI": [(0, 0), (3.0, 0), (3.3, 1), (3.7, 0), (8, 0)],
    "ParamMouthU": [(0, 0), (3.8, 0), (4.1, 1), (4.5, 0), (8, 0)],
    "ParamMouthE": [(0, 0), (4.6, 0), (4.9, 1), (5.3, 0), (8, 0)],
    "ParamMouthO": [(0, 0), (5.4, 0), (5.7, 1), (6.1, 0), (8, 0)],
}


COMMON_HEAD_INHERITED = [
    "ParamBodyAngleX",
    "ParamBodyAngleY",
    "ParamBodyAngleZ",
    "ParamBreath",
    "ParamAngleX",
    "ParamAngleY",
    "ParamAngleZ",
]

COMMON_HAIR_INHERITED = [*COMMON_HEAD_INHERITED, "ParamHairCommonSway"]

ARTMESH_STYLES = {
    "hair_back": {
        "padding": 24,
        "density": "medium-high",
        "direct_parameters": ["ParamHairBackSway"],
        "inherited_parameters": COMMON_HAIR_INHERITED,
        "notes": "Anchor roots to D_HairCommon and deform only lower strand lanes for local sway.",
    },
    "hair_crown": {
        "padding": 18,
        "density": "medium",
        "direct_parameters": [],
        "inherited_parameters": COMMON_HAIR_INHERITED,
        "notes": "Keep the crown connector fixed under D_HairCommon. It covers the face-base scalp and receives no differential local sway.",
    },
    "body_merged": {
        "padding": 18,
        "density": "medium",
        "direct_parameters": ["ParamBreath"],
        "inherited_parameters": ["ParamBodyAngleX", "ParamBodyAngleY", "ParamBodyAngleZ"],
        "notes": "Add control around neck, shoulders, sleeves, skirt hem, knees, ankles, shoes, and hands.",
    },
    "head_face_base": {
        "padding": 16,
        "density": "medium",
        "direct_parameters": ["ParamAngleX", "ParamAngleY", "ParamAngleZ"],
        "inherited_parameters": ["ParamBodyAngleX", "ParamBodyAngleY", "ParamBodyAngleZ", "ParamBreath"],
        "notes": "Keep cheek, jaw, and chin vertices clean; pivot at the reviewed neck attachment.",
    },
    "hair_front": {
        "padding": 18,
        "density": "medium",
        "direct_parameters": ["ParamHairFrontSway"],
        "inherited_parameters": COMMON_HAIR_INHERITED,
        "notes": "Keep roots fixed to D_HairCommon; key only bang tips for the small differential sway.",
    },
    "face_brow_viewer_left": {
        "padding": 14,
        "min_size": [76, 32],
        "density": "manual-simple",
        "direct_parameters": ["ParamBrowLY"],
        "inherited_parameters": COMMON_HEAD_INHERITED,
        "notes": "Use a long thin manual mesh and keep it under the front hair.",
    },
    "face_brow_viewer_right": {
        "padding": 14,
        "min_size": [76, 32],
        "density": "manual-simple",
        "direct_parameters": ["ParamBrowRY"],
        "inherited_parameters": COMMON_HEAD_INHERITED,
        "notes": "Use a long thin manual mesh and keep it under the front hair.",
    },
    "face_nose": {
        "padding": 0,
        "min_size": [44, 48],
        "density": "simple",
        "direct_parameters": [],
        "inherited_parameters": COMMON_HEAD_INHERITED,
        "notes": "Use a larger selectable mesh centered on the tiny visible nose pixels.",
    },
    "accessory_hair_ribbon": {
        "padding": 16,
        "density": "medium",
        "direct_parameters": ["ParamRibbonSway"],
        "inherited_parameters": COMMON_HAIR_INHERITED,
        "notes": "Knot follows D_HairCommon; only tails receive local ribbon sway.",
    },
    "accessory_necktie": {
        "padding": 16,
        "density": "medium",
        "direct_parameters": ["ParamNecktieSway"],
        "inherited_parameters": ["ParamBodyAngleX", "ParamBodyAngleY", "ParamBodyAngleZ", "ParamBreath"],
        "notes": "Knot follows D_Breath; deform the lower tip locally.",
    },
}

for side, open_id, smile_id in (
    ("viewer_left", "ParamEyeLOpen", "ParamEyeLSmile"),
    ("viewer_right", "ParamEyeROpen", "ParamEyeRSmile"),
):
    for component in EYE_COMPONENTS:
        name = eye_layer(side, component)
        if component in {"iris", "pupil", "highlight"}:
            direct = ["ParamEyeBallX", "ParamEyeBallY", "ParamEyeBallForm"]
            density = "simple-medium" if component != "highlight" else "simple"
            note = "Clip to the matching sclera ArtMesh and move only through the nested eyeball deformer."
        elif component == "sclera":
            direct = [open_id, smile_id]
            density = "manual-medium-high"
            note = "This is the clipping mask. Put vertices on both eyelid contours and key the full 0..1 range."
        elif component in {"upper_lash", "lower_lash", "eyelid", "smile"}:
            direct = [open_id, smile_id]
            density = "manual-high"
            note = "Use a hand-built contour mesh; do not rely on automatic triangulation for the lash curve."
        else:
            direct = [open_id, smile_id]
            density = "medium"
            note = "Clip to the sclera and follow the eye-open deformer without independent gaze drift."
        ARTMESH_STYLES[name] = {
            "padding": 10,
            "min_size": [64, 36],
            "density": density,
            "direct_parameters": direct,
            "inherited_parameters": COMMON_HEAD_INHERITED,
            "notes": note,
        }

for component in MOUTH_COMPONENTS:
    name = f"face_mouth_{component}"
    clip_note = " Clip to face_mouth_cavity." if component in {"teeth", "tongue"} else ""
    viseme_parameter = next(
        (parameter_id for parameter_id, mapped in VISEME_COMPONENT_BY_PARAMETER.items() if mapped == component),
        None,
    )
    ARTMESH_STYLES[name] = {
        "padding": 8,
        "min_size": [68, 42],
        "density": (
            "manual-high"
            if component in {"upper_lip", "lower_lip", "corner_left", "corner_right"}
            else "medium"
        ),
        "direct_parameters": (
            [viseme_parameter]
            if viseme_parameter
            else ["ParamMouthOpenY", "ParamMouthForm", *VISEME_PARAMETER_IDS]
        ),
        "inherited_parameters": COMMON_HEAD_INHERITED,
        "notes": (
            (
                "Use the dedicated generated vowel artwork as the keyed target; keep neutral opacity at zero for this layer."
                if viseme_parameter
                else "Key the neutral two-axis mouth first, lock the default form, then add vowel blend shapes."
            )
            + clip_note
        ),
    }


SOURCE_HEAD_GUIDE = [447.425, 46.233, 586.525, 239.033]
SOURCE_FACE_GUIDE = [461.477, 136.012, 573.677, 236.712]

BASE_HAIR_BACK_TRANSFORM = {
    "left": 185,
    "top": -7,
    "scale": 0.64,
    "source_bbox": [72, 76, 940, 1470],
}

BASE_HAIR_FRONT_TRANSFORM = {
    "left": 398.945352,
    "top": -0.580387,
    "scale": 0.227282,
    "source_bbox": [227, 320, 795, 748],
}

# Recovered from the user's later jaw-first alignment pass. These are the final
# transformed alpha bounds that visually matched the original source.
MANUAL_SOURCE_FEATURE_BOXES = {
    "face_brow_viewer_left": [467.072, 157.064, 507.991, 164.037],
    "face_brow_viewer_right": [529.373, 154.974, 569.330, 161.752],
    "face_eye_viewer_left": [466.811, 169.735, 501.710, 182.387],
    "face_eye_viewer_right": [533.421, 169.448, 567.534, 181.866],
    "face_nose": [514.526, 190.075, 517.901, 201.164],
    "face_mouth": [505.788, 213.165, 529.151, 214.765],
}

# Feature centers measured on the immutable original source during the same
# jaw-first pass. Generated art follows these centers rather than bbox centers.
ORIGINAL_SOURCE_FEATURE_CENTERS = {
    "face_brow_viewer_left": [487.445, 158.886],
    "face_brow_viewer_right": [547.948, 158.104],
    "face_eye_viewer_left": [486.601, 177.265],
    "face_eye_viewer_right": [547.768, 176.988],
    "face_nose": [516.877, 197.290],
    "face_mouth": [516.795, 213.098],
}

FACE_TARGET_BOXES = {
    "face_brow_viewer_left": (467, 157, 508, 164),
    "face_brow_viewer_right": (529, 155, 569, 162),
    "face_eye_viewer_left": (467, 170, 502, 182),
    "face_eye_viewer_right": (533, 169, 568, 182),
    "face_nose": (513, 188, 521, 203),
    "face_mouth": (504, 211, 530, 216),
}

# Generated eye art is asymmetric around its alpha bbox. These boxes preserve
# aspect ratio while compensating for the measured iris/lash visual centroid.
FACE_RIG_BOXES = {
    "eye_viewer_left": [465, 165, 505, 185],
    "eye_viewer_right": [530, 165, 570, 185],
    "mouth_closed": [511, 211, 523, 219],
    "mouth_open": [510, 210, 524, 224],
}

FACE_VISEME_BOXES = {
    "ParamMouthA": [510, 210, 524, 224],
    "ParamMouthI": [508, 211, 526, 217],
    "ParamMouthU": [511, 211, 523, 221],
    "ParamMouthE": [508, 210, 526, 220],
    "ParamMouthO": [511, 210, 523, 223],
}

FACE_RIG_CALIBRATED_BOX_CENTERS = {
    "eye_viewer_left": [485.0, 175.0],
    "eye_viewer_right": [550.0, 175.0],
    "mouth_closed": [517.0, 215.0],
}

FACE_RIG_SUBPIXEL_OFFSETS = {
    "eye_viewer_left": [0.0, 0.0],
    "eye_viewer_right": [0.0, -0.875],
    "mouth_closed": [0.0, -0.5],
    "mouth_open": [0.0, 0.0],
}

FULL_CANVAS_ACTIVE_LAYERS = {"hair_back", "hair_front", *LEGACY_FACE_SOURCE_LAYERS, "face_brow_viewer_left", "face_brow_viewer_right", "face_nose"}


def face_rig_spec_payload() -> dict:
    return {
        "version": FACE_RIG_VERSION,
        "rig_rules_version": RIG_RULES_VERSION,
        "source_layers": list(LEGACY_FACE_SOURCE_LAYERS),
        "source_boxes": deepcopy(FACE_RIG_BOXES),
        "viseme_source_boxes": deepcopy(FACE_VISEME_BOXES),
        "source_subpixel_offsets": deepcopy(FACE_RIG_SUBPIXEL_OFFSETS),
        "eye": {
            "sides": list(EYE_SIDES),
            "components": list(EYE_COMPONENTS),
            "layers": list(EYE_LAYERS),
            "iris_mask_policy": "largest_8_connected_component_only",
            "pupil_mask_policy": "largest_8_connected_component_only",
            "clipping": deepcopy({name: target for name, target in FACE_RIG_CLIPPING.items() if name in EYE_LAYERS}),
            "parameters": [
                "ParamEyeLOpen",
                "ParamEyeROpen",
                "ParamEyeLSmile",
                "ParamEyeRSmile",
                "ParamEyeBallX",
                "ParamEyeBallY",
                "ParamEyeBallForm",
            ],
        },
        "mouth": {
            "components": list(MOUTH_COMPONENTS),
            "layers": list(MOUTH_LAYERS),
            "clipping": deepcopy({name: target for name, target in FACE_RIG_CLIPPING.items() if name in MOUTH_LAYERS}),
            "base_parameters": ["ParamMouthOpenY", "ParamMouthForm"],
            "viseme_parameters": list(VISEME_PARAMETER_IDS),
            "viseme_parameter_type": "blend_shape",
            "weight_limit": {"group": "MouthViseme", "sum_max": 1.0},
        },
        "default_opacity": deepcopy(FACE_RIG_DEFAULT_OPACITY),
        "build_order": [
            "Create and manually mesh sclera/lashes/lips first.",
            "Set standard parameter default keys and lock default forms.",
            "Create blink and two-axis mouth keyforms.",
            "Add nested eyeball gaze and clipping.",
            "Add A/I/U/E/O blend shapes and weight limits last.",
        ],
        "official_references": [
            "https://docs.live2d.com/en/cubism-editor-manual/standard-parameter-list/",
            "https://docs.live2d.com/en/cubism-editor-manual/clipping-mask/",
            "https://docs.live2d.com/en/cubism-editor-manual/mesh-edit-manual/",
            "https://docs.live2d.com/en/cubism-editor-manual/blend-shape/",
            "https://docs.live2d.com/en/cubism-editor-manual/limit-settings-for-blend-shape-weights/",
            "https://docs.live2d.com/en/cubism-editor-manual/motion-sync/",
        ],
    }


def parameter_plan() -> dict:
    return {
        "version": "chisa_live2d_rig_parameter_plan_v4_hair_common_sway",
        "rig_rules_version": RIG_RULES_VERSION,
        "coordinate_rule": "viewer-left/right names are screen directions. Convert only if the Cubism project naming policy requires it.",
        "viseme_rule": "A/I/U/E/O are custom blend-shape parameters. Limit the MouthViseme group to a combined weight of 1.0.",
        "parameters": deepcopy(list(PARAMETERS)),
    }


def parameter_defaults() -> dict[str, float]:
    return {item["id"]: float(item["default"]) for item in PARAMETERS}


def deformer_chain(deformer: str) -> list[str]:
    chain: list[str] = []
    current: str | None = deformer
    while current is not None:
        if current in chain:
            raise ValueError(f"Deformer cycle detected at {current}")
        chain.append(current)
        if current not in DEFORMER_PARENTS:
            raise ValueError(f"Unknown deformer: {current}")
        current = DEFORMER_PARENTS[current]
    return chain


def hierarchy_markdown_lines() -> list[str]:
    children: dict[str, list[str]] = {name: [] for name in DEFORMER_PARENTS}
    for name, parent in DEFORMER_PARENTS.items():
        if parent is not None:
            children[parent].append(name)
    layers_by_deformer: dict[str, list[str]] = {name: [] for name in DEFORMER_PARENTS}
    for layer, deformer in LAYER_DEFORMERS.items():
        layers_by_deformer[deformer].append(layer)

    lines: list[str] = []

    def visit(name: str, depth: int) -> None:
        lines.append(f"{'  ' * depth}- `{name}`")
        for layer in sorted(layers_by_deformer[name], key=lambda item: (LAYER_Z[item], item)):
            lines.append(f"{'  ' * (depth + 1)}- `ArtMesh_{layer}`")
        for child in children[name]:
            visit(child, depth + 1)

    visit("Root", 0)
    return lines


def rig_rules_payload() -> dict:
    return {
        "version": RIG_RULES_VERSION,
        "source_rules_version": SOURCE_RULES_VERSION,
        "canvas": list(CANVAS),
        "groups": {
            "placement_layers": list(REQUIRED_LAYERS),
            "face_layers": list(FACE_LAYERS),
            "head_layers": list(HEAD_LAYERS),
            "required_layers": list(PACKAGE_LAYERS),
        },
        "layer_z": deepcopy(LAYER_Z),
        "placement_layer_z": deepcopy(PLACEMENT_LAYER_Z),
        "deformer_parents": deepcopy(DEFORMER_PARENTS),
        "layer_deformers": deepcopy(LAYER_DEFORMERS),
        "face_rig": face_rig_spec_payload(),
        "preview_rules": deepcopy(PREVIEW_RULES),
        "source_guides": {
            "head": SOURCE_HEAD_GUIDE,
            "face": SOURCE_FACE_GUIDE,
            "manual_source_feature_boxes": deepcopy(MANUAL_SOURCE_FEATURE_BOXES),
            "original_source_feature_centers": deepcopy(ORIGINAL_SOURCE_FEATURE_CENTERS),
            "feature_target_boxes": {name: list(box) for name, box in FACE_TARGET_BOXES.items()},
        },
    }


def validate_rules() -> list[str]:
    errors: list[str] = []
    package = set(PACKAGE_LAYERS)
    placement = set(REQUIRED_LAYERS)
    if set(PLACEMENT_LAYER_Z) != placement:
        errors.append("PLACEMENT_LAYER_Z keys must exactly match REQUIRED_LAYERS.")
    if set(LAYER_Z) != package:
        errors.append("LAYER_Z keys must exactly match PACKAGE_LAYERS.")
    if set(LAYER_DEFORMERS) != package:
        errors.append("LAYER_DEFORMERS keys must exactly match PACKAGE_LAYERS.")
    if set(ARTMESH_STYLES) != package:
        errors.append("ARTMESH_STYLES keys must exactly match PACKAGE_LAYERS.")

    if set(MANUAL_SOURCE_FEATURE_BOXES) != set(FACE_TARGET_BOXES):
        errors.append("Manual source feature boxes and face target boxes must use the same layers.")

    def box_center(box: list[float] | tuple[int, int, int, int]) -> tuple[float, float]:
        return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

    original_left_eye = ORIGINAL_SOURCE_FEATURE_CENTERS["face_eye_viewer_left"]
    original_right_eye = ORIGINAL_SOURCE_FEATURE_CENTERS["face_eye_viewer_right"]
    if not 60.0 <= original_right_eye[0] - original_left_eye[0] <= 62.0:
        errors.append("Original source eye-center spacing must remain between 60 and 62 pixels.")

    for side in ("viewer_left", "viewer_right"):
        rig_center = box_center(FACE_RIG_BOXES[f"eye_{side}"])
        if list(rig_center) != FACE_RIG_CALIBRATED_BOX_CENTERS[f"eye_{side}"]:
            errors.append(f"Generated {side} eye lost its visual-centroid calibration offset.")
        if FACE_RIG_BOXES[f"eye_{side}"][2] - FACE_RIG_BOXES[f"eye_{side}"][0] != 40:
            errors.append(f"Generated {side} eye width must remain at the reviewed 40px scale.")

    left_eye_box_center = box_center(FACE_RIG_BOXES["eye_viewer_left"])
    right_eye_box_center = box_center(FACE_RIG_BOXES["eye_viewer_right"])
    if left_eye_box_center[1] != right_eye_box_center[1]:
        errors.append("Frontal neutral eye boxes must share one horizontal center line.")
    if FACE_RIG_SUBPIXEL_OFFSETS.get("eye_viewer_left") != [0.0, 0.0]:
        errors.append("Viewer-left eye must remain the frontal subpixel reference.")
    if FACE_RIG_SUBPIXEL_OFFSETS.get("eye_viewer_right") != [0.0, -0.875]:
        errors.append("Viewer-right eye must retain the calibrated -0.875px vertical offset.")
    if set(FACE_RIG_SUBPIXEL_OFFSETS) != set(FACE_RIG_BOXES):
        errors.append("Every generated face rig source box must declare a subpixel offset.")

    rig_mouth_center = box_center(FACE_RIG_BOXES["mouth_closed"])
    if list(rig_mouth_center) != FACE_RIG_CALIBRATED_BOX_CENTERS["mouth_closed"]:
        errors.append("Generated neutral mouth lost its visual-centroid calibration offset.")
    if FACE_RIG_BOXES["mouth_closed"][2] - FACE_RIG_BOXES["mouth_closed"][0] != 12:
        errors.append("Generated neutral mouth width must remain at the original-source 12px visual scale.")
    if set(FACE_VISEME_BOXES) != set(VISEME_PARAMETER_IDS):
        errors.append("Every A/I/U/E/O expression must declare a dedicated generated-art target box.")

    head_preview = PREVIEW_RULES["head"]
    if abs(head_preview["angle_x_px"]) > 4.0 or abs(head_preview["angle_y_px"]) > 2.0:
        errors.append("Head preview translation exceeds the neck-attachment safety range.")
    if abs(head_preview["angle_z_rad"]) > 0.08:
        errors.append("Head preview rotation exceeds the neck-attachment safety range.")
    if abs(head_preview["attachment_y_from_head_bottom_px"]) > 2.0:
        errors.append("Head attachment pivot must stay within 2px of the reviewed head bottom.")
    for hair_name in ("hair_front", "hair_back"):
        if abs(PREVIEW_RULES[hair_name]["sway_x_px"]) > 0.5:
            errors.append(f"{hair_name} local translation can detach the crown connection.")

    for deformer in DEFORMER_PARENTS:
        try:
            deformer_chain(deformer)
        except ValueError as exc:
            errors.append(str(exc))
    for layer, deformer in LAYER_DEFORMERS.items():
        if deformer not in DEFORMER_PARENTS:
            errors.append(f"{layer} references unknown deformer {deformer}.")

    back_chain = deformer_chain(LAYER_DEFORMERS["hair_back"])
    for required_parent in ("D_HairCommon", "D_HeadXYZ", "D_Head", "D_Breath", "D_Body"):
        if required_parent not in back_chain:
            errors.append(f"hair_back must inherit {required_parent}.")

    for child in ("D_HairBack", "D_HairCrown", "D_HairFront", "D_Ribbon"):
        if DEFORMER_PARENTS.get(child) != "D_HairCommon":
            errors.append(f"{child} must be a direct child of D_HairCommon.")

    parameter_ids = [item["id"] for item in PARAMETERS]
    if len(parameter_ids) != len(set(parameter_ids)):
        errors.append("Parameter IDs must be unique.")
    hair_common = next((item for item in PARAMETERS if item["id"] == "ParamHairCommonSway"), None)
    expected_hair_targets = {"hair_back", "hair_crown", "hair_front", "accessory_hair_ribbon"}
    if hair_common is None:
        errors.append("ParamHairCommonSway is required.")
    elif hair_common["deformer_targets"] != ["D_HairCommon"] or set(hair_common["targets"]) != expected_hair_targets:
        errors.append("ParamHairCommonSway must target D_HairCommon and all attached hair layers.")
    for parameter in PARAMETERS:
        unknown_targets = set(parameter["targets"]) - package
        if unknown_targets:
            errors.append(f"{parameter['id']} has unknown layer targets: {sorted(unknown_targets)}")
        for target in parameter["deformer_targets"]:
            if target.startswith("ArtMesh_"):
                layer_name = target.removeprefix("ArtMesh_")
                if layer_name not in package:
                    errors.append(f"{parameter['id']} references unknown ArtMesh target {target}.")
            elif target not in DEFORMER_PARENTS:
                errors.append(f"{parameter['id']} references unknown deformer target {target}.")

    for clipped, mask in FACE_RIG_CLIPPING.items():
        if clipped not in package or mask not in package:
            errors.append(f"Invalid clipping pair: {clipped} -> {mask}.")
        elif LAYER_Z[mask] > LAYER_Z[clipped]:
            errors.append(f"Clipping mask {mask} must not render above {clipped}.")

    viseme_parameters = [item for item in PARAMETERS if item["id"] in VISEME_PARAMETER_IDS]
    if len(viseme_parameters) != len(VISEME_PARAMETER_IDS):
        errors.append("All five A/I/U/E/O viseme parameters are required.")
    for parameter in viseme_parameters:
        if parameter.get("parameter_type") != "blend_shape" or parameter.get("weight_limit_group") != "MouthViseme":
            errors.append(f"{parameter['id']} must be a MouthViseme blend-shape parameter.")
    return errors
