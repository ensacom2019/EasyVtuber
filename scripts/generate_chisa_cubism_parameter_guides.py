from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
PARAMETER_PLAN = PACKAGE_DIR / "rigging_parameter_plan.json"
ARTMESH_GUIDE = PACKAGE_DIR / "artmesh_setup_guide.json"
GUIDE_JSON = PACKAGE_DIR / "parameter_keyform_guide.json"
GUIDE_CSV = PACKAGE_DIR / "cubism_parameter_keyforms.csv"
GUIDE_MD = PACKAGE_DIR / "PARAMETER_KEYFORM_GUIDE.md"
SEQUENCE_MD = PACKAGE_DIR / "FIRST_PASS_RIG_SEQUENCE.md"


PRIORITY = [
    "ParamEyeLOpen",
    "ParamEyeROpen",
    "ParamEyeLSmile",
    "ParamEyeRSmile",
    "ParamMouthOpenY",
    "ParamMouthForm",
    "ParamEyeBallX",
    "ParamEyeBallY",
    "ParamEyeBallForm",
    "ParamMouthA",
    "ParamMouthI",
    "ParamMouthU",
    "ParamMouthE",
    "ParamMouthO",
    "ParamBrowLY",
    "ParamBrowRY",
    "ParamAngleX",
    "ParamAngleY",
    "ParamAngleZ",
    "ParamBodyAngleX",
    "ParamBodyAngleY",
    "ParamBodyAngleZ",
    "ParamBreath",
    "ParamHairBackSway",
    "ParamHairFrontSway",
    "ParamRibbonSway",
    "ParamNecktieSway",
]


RULES = {
    "ParamAngleX": {
        "purpose": "First-pass horizontal head turn. Keep motion subtle because the source is a front-facing redraw.",
        "keyforms": [
            {"value": -30, "target": "D_HeadXYZ", "operation": "shift and warp the complete head group 8 px viewer-left", "note": "Back-hair roots, front hair, face, and ribbon inherit this key."},
            {"value": -30, "target": "D_Face", "operation": "add up to 2 px viewer-left facial parallax", "note": "Keep all face features together before local expression keys."},
            {"value": 0, "target": "D_HeadXYZ", "operation": "neutral imported pose", "note": "No deformation."},
            {"value": 30, "target": "D_HeadXYZ", "operation": "shift and warp the complete head group 8 px viewer-right", "note": "Mirror the -30 key without detaching back-hair roots."},
            {"value": 30, "target": "D_Face", "operation": "add up to 2 px viewer-right facial parallax", "note": "Keep spacing from the reviewed face guide."},
        ],
    },
    "ParamAngleY": {
        "purpose": "First-pass vertical head tilt.",
        "keyforms": [
            {"value": -30, "target": "D_HeadXYZ", "operation": "move the head group up and compress the lower face slightly", "note": "Hair roots remain attached; lower bang tips may move down locally."},
            {"value": 0, "target": "D_HeadXYZ", "operation": "neutral imported pose", "note": "No deformation."},
            {"value": 30, "target": "D_HeadXYZ", "operation": "move the head group down and lift the upper face slightly", "note": "Avoid revealing empty scalp under the front hair."},
        ],
    },
    "ParamAngleZ": {
        "purpose": "Head roll.",
        "keyforms": [
            {"value": -30, "target": "D_HeadXYZ", "operation": "rotate -6 deg around the neck attachment pivot", "note": "Keep the chin/neck overlap anchored; do not rotate around the face center."},
            {"value": 0, "target": "D_HeadXYZ", "operation": "neutral rotation", "note": "No deformation."},
            {"value": 30, "target": "D_HeadXYZ", "operation": "rotate 6 deg around the neck attachment pivot", "note": "Mirror the -30 key while keeping the neck seam closed."},
        ],
    },
    "ParamBodyAngleX": {
        "purpose": "Small torso parallax.",
        "keyforms": [
            {"value": -10, "target": "D_Body", "operation": "shift the torso root 5 px viewer-left while keeping feet visually grounded", "note": "The head inherits the body position before its own angle key."},
            {"value": 0, "target": "D_Body", "operation": "neutral imported pose", "note": "No deformation."},
            {"value": 10, "target": "D_Body", "operation": "shift the torso root 5 px viewer-right while keeping feet visually grounded", "note": "Mirror the -10 key."},
        ],
    },
    "ParamBodyAngleY": {
        "purpose": "Small torso up/down lean.",
        "keyforms": [
            {"value": -10, "target": "D_Body", "operation": "compress torso 1% and move the upper hierarchy 3 px down", "note": "Subtle only."},
            {"value": 0, "target": "D_Body", "operation": "neutral imported pose", "note": "No deformation."},
            {"value": 10, "target": "D_Body", "operation": "stretch torso 1% and move the upper hierarchy 3 px up", "note": "Keep skirt hem visually stable."},
        ],
    },
    "ParamBodyAngleZ": {
        "purpose": "Small whole-body roll with local lower back-hair follow-through.",
        "keyforms": [
            {"value": -10, "target": "D_Body", "operation": "rotate -3 deg around waist pivot", "note": "Body, head, and hair roots inherit the roll."},
            {"value": -10, "target": "D_HairBack", "operation": "counter-bend lower hair tips slightly viewer-right", "note": "Keep the crown fixed to D_HeadXYZ."},
            {"value": 0, "target": "D_Body", "operation": "neutral imported pose", "note": "No deformation."},
            {"value": 10, "target": "D_Body", "operation": "rotate 3 deg around waist pivot", "note": "Mirror the -10 key."},
            {"value": 10, "target": "D_HairBack", "operation": "counter-bend lower hair tips slightly viewer-left", "note": "Keep the crown fixed to D_HeadXYZ."},
        ],
    },
    "ParamEyeLOpen": {
        "purpose": "Viewer-left blink using eyelid contours and a sclera clipping mask.",
        "keyforms": [
            {"value": 0, "target": "D_EyeL", "operation": "bring upper and lower lash contours together; compress the sclera mask to the closed line", "note": "Set face_eye_viewer_left_eyelid opacity to 100% and keep eyeball parts clipped."},
            {"value": 1, "target": "D_EyeL", "operation": "neutral open eye with reviewed sclera contour", "note": "Set the closed-eyelid layer opacity to 0%."},
        ],
    },
    "ParamEyeROpen": {
        "purpose": "Viewer-right blink using eyelid contours and a sclera clipping mask.",
        "keyforms": [
            {"value": 0, "target": "D_EyeR", "operation": "bring upper and lower lash contours together; compress the sclera mask to the closed line", "note": "Set face_eye_viewer_right_eyelid opacity to 100% and match viewer-left timing."},
            {"value": 1, "target": "D_EyeR", "operation": "neutral open eye with reviewed sclera contour", "note": "Set the closed-eyelid layer opacity to 0%."},
        ],
    },
    "ParamEyeLSmile": {
        "purpose": "Viewer-left smiling-eye difference layered over eye open/close.",
        "keyforms": [
            {"value": 0, "target": "D_EyeL", "operation": "neutral eye contour", "note": "Lock this default before adding the smile key."},
            {"value": 1, "target": "D_EyeL", "operation": "raise the lower lash center and curve the upper lash into a soft crescent", "note": "Keep ParamEyeLOpen functional; expressions should use Multiply mode for blink compatibility."},
        ],
    },
    "ParamEyeRSmile": {
        "purpose": "Viewer-right smiling-eye difference layered over eye open/close.",
        "keyforms": [
            {"value": 0, "target": "D_EyeR", "operation": "neutral eye contour", "note": "Lock this default before adding the smile key."},
            {"value": 1, "target": "D_EyeR", "operation": "raise the lower lash center and curve the upper lash into a soft crescent", "note": "Keep ParamEyeROpen functional; expressions should use Multiply mode for blink compatibility."},
        ],
    },
    "ParamEyeBallX": {
        "purpose": "Horizontal gaze on the nested iris/pupil/highlight deformers.",
        "keyforms": [
            {"value": -1, "target": "D_EyeBallL + D_EyeBallR", "operation": "shift iris, pupil, and highlight 3.2 px viewer-left", "note": "Sclera clipping must prevent spill."},
            {"value": 0, "target": "D_EyeBallL + D_EyeBallR", "operation": "neutral gaze", "note": "No deformation."},
            {"value": 1, "target": "D_EyeBallL + D_EyeBallR", "operation": "shift iris, pupil, and highlight 3.2 px viewer-right", "note": "Keep highlight locked to the iris group."},
        ],
    },
    "ParamEyeBallY": {
        "purpose": "Vertical gaze on the nested iris/pupil/highlight deformers.",
        "keyforms": [
            {"value": -1, "target": "D_EyeBallL + D_EyeBallR", "operation": "shift iris, pupil, and highlight 2.2 px down", "note": "Sclera clipping must prevent spill."},
            {"value": 0, "target": "D_EyeBallL + D_EyeBallR", "operation": "neutral gaze", "note": "No deformation."},
            {"value": 1, "target": "D_EyeBallL + D_EyeBallR", "operation": "shift iris, pupil, and highlight 2.2 px up", "note": "Keep highlight locked to the iris group."},
        ],
    },
    "ParamEyeBallForm": {
        "purpose": "Optional iris size/form adjustment without changing the sclera.",
        "keyforms": [
            {"value": -1, "target": "D_EyeBallL + D_EyeBallR", "operation": "scale iris/pupil group down about 12%", "note": "Keep centers fixed."},
            {"value": 0, "target": "D_EyeBallL + D_EyeBallR", "operation": "neutral iris size", "note": "Reviewed source form."},
            {"value": 1, "target": "D_EyeBallL + D_EyeBallR", "operation": "scale iris/pupil group up about 12%", "note": "Keep highlights proportional."},
        ],
    },
    "ParamBrowLY": {
        "purpose": "Viewer-left brow expression.",
        "keyforms": [
            {"value": -1, "target": "face_brow_viewer_left", "operation": "move brow 4 px down; rotate -2 deg", "note": "Avoid touching eye mesh."},
            {"value": 0, "target": "face_brow_viewer_left", "operation": "neutral brow", "note": "No deformation."},
            {"value": 1, "target": "face_brow_viewer_left", "operation": "move brow 4 px up; rotate 2 deg", "note": "Keep symmetric with right brow unless expression requires offset."},
        ],
    },
    "ParamBrowRY": {
        "purpose": "Viewer-right brow expression.",
        "keyforms": [
            {"value": -1, "target": "face_brow_viewer_right", "operation": "move brow 4 px down; rotate 2 deg", "note": "Avoid touching eye mesh."},
            {"value": 0, "target": "face_brow_viewer_right", "operation": "neutral brow", "note": "No deformation."},
            {"value": 1, "target": "face_brow_viewer_right", "operation": "move brow 4 px up; rotate -2 deg", "note": "Keep symmetric with left brow unless expression requires offset."},
        ],
    },
    "ParamMouthOpenY": {
        "purpose": "Base mouth opening using separate lips, cavity, teeth, and tongue.",
        "keyforms": [
            {"value": 0, "target": "D_Mouth", "operation": "closed lips; cavity, teeth, and tongue opacity 0%", "note": "Preserve the reviewed source mouth line."},
            {"value": 0.5, "target": "D_Mouth", "operation": "separate lips moderately and reveal the clipped cavity", "note": "Keep corners attached to both lip contours."},
            {"value": 1, "target": "D_Mouth", "operation": "open lips to the full reviewed rig box; cavity 100%, teeth/tongue shaped inside", "note": "Do not scale the entire mouth texture as one object."},
        ],
    },
    "ParamMouthForm": {
        "purpose": "Standard two-axis mouth form, independent from opening.",
        "keyforms": [
            {"value": -1, "target": "D_Mouth", "operation": "narrow lip width and lower both corners", "note": "Round/sad base form."},
            {"value": 0, "target": "D_Mouth", "operation": "neutral reviewed mouth form", "note": "Lock this default before visemes."},
            {"value": 1, "target": "D_Mouth", "operation": "widen the mouth and raise both corners 2 px", "note": "Smile base form."},
        ],
    },
    "ParamBreath": {
        "purpose": "Looping breath inherited by the body, head group, and necktie.",
        "keyforms": [
            {"value": 0, "target": "D_Breath", "operation": "neutral chest, shoulders, head, and attached parts", "note": "Base pose."},
            {"value": 1, "target": "D_Breath", "operation": "raise chest and the complete head group subtly; expand the upper torso", "note": "Head motion is inherited, not copied onto each layer."},
            {"value": 1, "target": "D_Necktie", "operation": "keep knot attached and deform only the lower tip", "note": "Do not translate the entire tie away from the chest."},
            {"value": 1, "target": "D_HairBack", "operation": "add a tiny lower-tip lag", "note": "Do not move the crown separately from the head."},
        ],
    },
    "ParamHairBackSway": {
        "purpose": "Back hair secondary sway.",
        "keyforms": [
            {"value": -1, "target": "hair_back", "operation": "bend lower hair tips 12 px viewer-left", "note": "Keep scalp/top anchored."},
            {"value": 0, "target": "hair_back", "operation": "neutral hair", "note": "No deformation."},
            {"value": 1, "target": "hair_back", "operation": "bend lower hair tips 12 px viewer-right", "note": "Mirror the -1 key."},
        ],
    },
    "ParamHairFrontSway": {
        "purpose": "Front bang micro sway.",
        "keyforms": [
            {"value": -1, "target": "hair_front", "operation": "shift lower bang tips 4 px viewer-left", "note": "Keep roots stable."},
            {"value": 0, "target": "hair_front", "operation": "neutral bangs", "note": "No deformation."},
            {"value": 1, "target": "hair_front", "operation": "shift lower bang tips 4 px viewer-right", "note": "Review eye occlusion."},
        ],
    },
    "ParamRibbonSway": {
        "purpose": "Hair ribbon sway.",
        "keyforms": [
            {"value": -1, "target": "accessory_hair_ribbon", "operation": "rotate tails -6 deg; move tips 8 px viewer-left", "note": "Keep knot anchored."},
            {"value": 0, "target": "accessory_hair_ribbon", "operation": "neutral ribbon", "note": "No deformation."},
            {"value": 1, "target": "accessory_hair_ribbon", "operation": "rotate tails 6 deg; move tips 8 px viewer-right", "note": "Mirror the -1 key."},
        ],
    },
    "ParamNecktieSway": {
        "purpose": "Necktie sway.",
        "keyforms": [
            {"value": -1, "target": "accessory_necktie", "operation": "keep knot anchored; move lower tip 12 px viewer-left", "note": "Use vertical center as bend lane."},
            {"value": 0, "target": "accessory_necktie", "operation": "neutral necktie", "note": "No deformation."},
            {"value": 1, "target": "accessory_necktie", "operation": "keep knot anchored; move lower tip 12 px viewer-right", "note": "Mirror the -1 key."},
        ],
    },
}


VISEME_RULES = {
    "ParamMouthA": ("A", "wide vertical opening with relaxed corners", "Show cavity, a small upper-teeth area, and tongue."),
    "ParamMouthI": ("I", "wide horizontal mouth with a shallow opening", "Keep the tongue low and avoid exposing too much cavity."),
    "ParamMouthU": ("U", "narrow rounded lips with a medium-small opening", "Pull corners inward and keep both lip contours smooth."),
    "ParamMouthE": ("E", "wide horizontal mouth with a moderate opening", "Use less vertical opening than A and preserve corner attachment."),
    "ParamMouthO": ("O", "narrow tall oval opening", "Round both lips around the cavity without scaling teeth outside it."),
}
for parameter_id, (vowel, operation, note) in VISEME_RULES.items():
    RULES[parameter_id] = {
        "purpose": f"{vowel} viseme Blend Shape layered after the neutral two-axis mouth.",
        "keyforms": [
            {
                "value": 0,
                "target": "D_Mouth and mouth ArtMeshes",
                "operation": "base/default form difference is zero",
                "note": "Lock every non-Blend-Shape default key before editing.",
            },
            {
                "value": 1,
                "target": "D_Mouth and mouth ArtMeshes",
                "operation": operation,
                "note": note + " Add this parameter to the MouthViseme weight-limit group (sum <= 1.0).",
            },
        ],
    }


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def build_guide() -> dict:
    plan = read_json(PARAMETER_PLAN)
    artmesh = read_json(ARTMESH_GUIDE)
    mesh_by_name = {item["name"]: item for item in artmesh["items"]}
    parameters = []
    for parameter in plan["parameters"]:
        rule = RULES.get(parameter["id"], {"purpose": "Create neutral/default keyforms first.", "keyforms": []})
        parameters.append(
            {
                **parameter,
                "priority": PRIORITY.index(parameter["id"]) + 1 if parameter["id"] in PRIORITY else 99,
                "purpose": rule["purpose"],
                "keyforms": rule["keyforms"],
            }
        )
    return {
        "version": "chisa_cubism_parameter_keyform_guide_v3_detailed_face",
        "rig_rules_version": plan.get("rig_rules_version"),
        "source_parameter_plan": "rigging_parameter_plan.json",
        "source_artmesh_guide": "artmesh_setup_guide.json",
        "coordinate_rule": plan["coordinate_rule"],
        "viseme_rule": plan["viseme_rule"],
        "artmesh_boxes": {name: item["recommended_artmesh_box"] for name, item in mesh_by_name.items()},
        "parameters": sorted(parameters, key=lambda item: item["priority"]),
    }


def write_csv(guide: dict) -> None:
    with GUIDE_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["priority", "parameter_id", "value", "target", "operation", "note"],
        )
        writer.writeheader()
        for parameter in guide["parameters"]:
            for keyform in parameter["keyforms"]:
                writer.writerow(
                    {
                        "priority": parameter["priority"],
                        "parameter_id": parameter["id"],
                        "value": keyform["value"],
                        "target": keyform["target"],
                        "operation": keyform["operation"],
                        "note": keyform["note"],
                    }
                )


def write_markdown(guide: dict) -> None:
    lines = [
        "# Chisa Parameter Keyform Guide",
        "",
        "Use this after ArtMeshes and deformers are created. Build the priority parameters first, then test with the included `.motion3.json` files.",
        "",
        f"Coordinate rule: {guide['coordinate_rule']}",
        "",
        f"Viseme rule: {guide['viseme_rule']}",
        "",
        "| Priority | Parameter | Type | Range | Purpose |",
        "|---:|---|---|---|---|",
    ]
    for parameter in guide["parameters"]:
        lines.append(
            f"| {parameter['priority']} | `{parameter['id']}` | `{parameter.get('parameter_type', 'standard')}` | `{parameter['min']} / {parameter['default']} / {parameter['max']}` | {parameter['purpose']} |"
        )
    for parameter in guide["parameters"]:
        lines.extend(["", f"## {parameter['id']}", ""])
        lines.append("| Value | Target | Operation | Note |")
        lines.append("|---:|---|---|---|")
        for keyform in parameter["keyforms"]:
            lines.append(f"| {keyform['value']} | `{keyform['target']}` | {keyform['operation']} | {keyform['note']} |")
    GUIDE_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_sequence(guide: dict) -> None:
    lines = [
        "# Chisa First-Pass Rig Sequence",
        "",
        "1. Import `chisa_cubism_import.psd`.",
        "2. Confirm layer order with `cubism_layer_manifest.json`.",
        "3. Create deformers from `artmesh_deformer_plan.md`.",
        "4. Create ArtMeshes using `ARTMESH_SETUP_GUIDE.md`.",
        "5. Create parameters in priority order from `PARAMETER_KEYFORM_GUIDE.md`.",
        "6. Key blink and the standard two-axis mouth before head angles.",
        "7. Lock every default form, then add A/I/U/E/O Blend Shape keys and a MouthViseme weight limit of 1.0.",
        "8. Key head angles before breath and secondary motion.",
        "9. Run `motions/face_rig_test.motion3.json`, then the head and idle tests.",
        "10. Export `.cmo3`, `.moc3`, `.model3.json`, and texture atlases only after all three tests play cleanly.",
        "",
        "## Priority Order",
        "",
    ]
    for parameter in guide["parameters"]:
        lines.append(f"{parameter['priority']}. `{parameter['id']}` - {parameter['purpose']}")
    SEQUENCE_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    guide = build_guide()
    GUIDE_JSON.write_text(json.dumps(guide, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(guide)
    write_markdown(guide)
    write_sequence(guide)
    print(json.dumps({"parameters": len(guide["parameters"]), "guide": str(GUIDE_JSON)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
