from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPORT_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
EXPORT_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_export"
VTS_DIR = ROOT / "outputs" / "live2d" / "chisa_vtube_studio_package"
PLAN_JSON = VTS_DIR / "vts_handoff_plan.json"
README_MD = VTS_DIR / "README_VTUBE_STUDIO_HANDOFF.md"
QA_MD = VTS_DIR / "POST_EXPORT_QA_CHECKLIST.md"


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def main() -> None:
    VTS_DIR.mkdir(parents=True, exist_ok=True)
    plan = {
        "version": "chisa_vtube_studio_handoff_plan_v1",
        "source_export_dir": rel(EXPORT_DIR),
        "target_package_dir": rel(VTS_DIR),
        "expected_model_files": [
            "chisa.model3.json",
            "chisa.moc3",
            "texture atlas PNG files",
            "motions/idle_blink_sway.motion3.json",
            "motions/head_xy_test.motion3.json",
        ],
        "validation": {
            "export_validator": "scripts/validate_chisa_cubism_export.py",
            "import_package_qa": rel(IMPORT_DIR / "QA_CUBISM_IMPORT.md"),
            "export_qa": rel(EXPORT_DIR / "CHISA_EXPORT_QA.md"),
        },
        "manual_vts_checks": [
            "Model loads without missing texture or moc errors.",
            "Idle blink sway motion plays without broken ArtMeshes.",
            "Head XY test motion moves head, face, front hair, side hair, and ribbon together.",
            "Blink does not collapse eye width.",
            "Mouth open/form remains selectable and visible despite tiny source pixels.",
            "Hair/ribbon/necktie sway does not detach from anchors.",
        ],
    }
    PLAN_JSON.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    README_MD.write_text(readme_text(plan), encoding="utf-8")
    QA_MD.write_text(qa_text(plan), encoding="utf-8")
    print(json.dumps({"handoff_dir": rel(VTS_DIR), "plan": rel(PLAN_JSON)}, ensure_ascii=False, indent=2))


def readme_text(plan: dict) -> str:
    return f"""# Chisa VTube Studio Handoff

This folder is the target handoff location after the Cubism export passes validation.

## Source

- Cubism export folder: `{plan['source_export_dir']}`
- Import package QA: `{plan['validation']['import_package_qa']}`
- Export QA: `{plan['validation']['export_qa']}`

## Required Model Files

- `chisa.model3.json`
- `chisa.moc3`
- texture atlas PNG files
- `motions/idle_blink_sway.motion3.json`
- `motions/head_xy_test.motion3.json`

## Flow

1. Finish ArtMesh, deformer, and parameter setup in Cubism.
2. Export `.cmo3`, `.moc3`, `.model3.json`, and texture atlas PNGs into `{plan['source_export_dir']}`.
3. Run `python scripts\\validate_chisa_cubism_export.py`.
4. When `CHISA_EXPORT_QA.md` reports `PASS`, copy the model files into this handoff folder.
5. Load the folder in VTube Studio and run the checks in `POST_EXPORT_QA_CHECKLIST.md`.
"""


def qa_text(plan: dict) -> str:
    lines = [
        "# Chisa Post-Export QA Checklist",
        "",
        "Run this after Cubism export validation passes and the model is opened in VTube Studio.",
        "",
        "## File Checks",
        "",
        "- [ ] `chisa.model3.json` loads without missing file errors.",
        "- [ ] `chisa.moc3` is referenced correctly.",
        "- [ ] Texture atlas PNGs render without blank materials.",
        "- [ ] Test motion files are present under `motions/`.",
        "",
        "## Motion Checks",
        "",
    ]
    for item in plan["manual_vts_checks"]:
        lines.append(f"- [ ] {item}")
    lines.extend(
        [
            "",
            "## Known First-Pass Limits",
            "",
            "- Body is merged, so body articulation is intentionally limited.",
            "- Eyes are whole-eye layers, so eye-ball movement should stay tiny.",
            "- Nose and mouth are very small; their ArtMeshes should remain larger than visible pixels.",
            "- Face features are above front hair; review bang-over-eye occlusion visually.",
        ]
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
