from __future__ import annotations

import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IMPORT_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
EXPORT_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_export"
VTS_DIR = ROOT / "outputs" / "live2d" / "chisa_vtube_studio_package"
REPORT_JSON = EXPORT_DIR / "chisa_export_validation.json"
REPORT_MD = EXPORT_DIR / "CHISA_EXPORT_QA.md"


REQUIRED_EXPORTS = {
    "editable_source": ["chisa.cmo3"],
    "model_json": ["chisa.model3.json"],
    "moc": ["chisa.moc3"],
}

EXPECTED_MOTIONS = [
    "idle_blink_sway.motion3.json",
    "head_xy_test.motion3.json",
]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def find_texture_files() -> list[Path]:
    return sorted(EXPORT_DIR.glob("**/*.png"))


def find_motion_files() -> list[Path]:
    return sorted(EXPORT_DIR.glob("**/*.motion3.json"))


def validate_model3(path: Path, errors: list[str], warnings: list[str]) -> dict | None:
    if not path.exists():
        return None
    data = read_json(path)
    file_refs = data.get("FileReferences", {})
    moc = file_refs.get("Moc")
    textures = file_refs.get("Textures", [])
    motions = file_refs.get("Motions", {})

    if not moc:
        errors.append("model3.json has no FileReferences.Moc.")
    elif not (path.parent / moc).exists():
        errors.append(f"model3.json references missing Moc file: {moc}")

    if not textures:
        warnings.append("model3.json has no texture atlas references.")
    for texture in textures:
        if not (path.parent / texture).exists():
            errors.append(f"model3.json references missing texture: {texture}")

    referenced_motions = []
    if isinstance(motions, dict):
        for group_items in motions.values():
            if isinstance(group_items, list):
                for item in group_items:
                    motion_file = item.get("File") if isinstance(item, dict) else None
                    if motion_file:
                        referenced_motions.append(motion_file)
                        if not (path.parent / motion_file).exists():
                            warnings.append(f"model3.json references missing motion: {motion_file}")

    return {
        "version": data.get("Version"),
        "moc": moc,
        "textures": textures,
        "motions": referenced_motions,
    }


def validate_motion_json(path: Path, errors: list[str], warnings: list[str]) -> dict:
    data = read_json(path)
    curves = data.get("Curves", [])
    meta = data.get("Meta", {})
    if data.get("Version") != 3:
        warnings.append(f"{path.name} is not motion3 Version 3.")
    if not curves:
        warnings.append(f"{path.name} has no curves.")
    return {
        "file": rel(path),
        "duration": meta.get("Duration"),
        "curve_count": len(curves),
    }


def copy_test_motions_if_missing() -> list[str]:
    copied = []
    motion_dir = EXPORT_DIR / "motions"
    motion_dir.mkdir(parents=True, exist_ok=True)
    for name in EXPECTED_MOTIONS:
        source = IMPORT_DIR / "motions" / name
        target = motion_dir / name
        if source.exists() and not target.exists():
            shutil.copy2(source, target)
            copied.append(rel(target))
    return copied


def validate_export() -> dict:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    copied_motions = copy_test_motions_if_missing()
    if copied_motions:
        info.append(f"Copied test motions into export folder: {', '.join(copied_motions)}")

    files = {}
    for key, names in REQUIRED_EXPORTS.items():
        found = [EXPORT_DIR / name for name in names if (EXPORT_DIR / name).exists()]
        files[key] = [rel(path) for path in found]
        if not found:
            errors.append(f"Missing required export: {', '.join(names)}")

    model3_path = EXPORT_DIR / "chisa.model3.json"
    model3 = validate_model3(model3_path, errors, warnings)

    textures = find_texture_files()
    if not textures:
        errors.append("Missing texture atlas PNG files.")

    motion_stats = []
    for motion_path in find_motion_files():
        motion_stats.append(validate_motion_json(motion_path, errors, warnings))

    for name in EXPECTED_MOTIONS:
        if not any(path.name == name for path in find_motion_files()):
            warnings.append(f"Missing expected test motion in export folder: {name}")

    result = {
        "version": "chisa_cubism_export_validation_v1",
        "export_dir": rel(EXPORT_DIR),
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "files": files,
        "model3": model3,
        "texture_count": len(textures),
        "textures": [rel(path) for path in textures],
        "motions": motion_stats,
        "vtube_studio_target": rel(VTS_DIR),
    }
    REPORT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(result), encoding="utf-8")
    return result


def render_markdown(result: dict) -> str:
    lines = [
        "# Chisa Cubism Export QA",
        "",
        f"- Status: {'PASS' if result['ok'] else 'FAIL'}",
        f"- Export folder: `{result['export_dir']}`",
        f"- Texture count: `{result['texture_count']}`",
        f"- VTube Studio target: `{result['vtube_studio_target']}`",
        "",
        "## Errors",
    ]
    lines.extend([f"- {item}" for item in result["errors"]] or ["- None"])
    lines.extend(["", "## Warnings"])
    lines.extend([f"- {item}" for item in result["warnings"]] or ["- None"])
    lines.extend(["", "## Notes"])
    lines.extend([f"- {item}" for item in result["info"]] or ["- None"])
    lines.extend(["", "## Files"])
    for key, values in result["files"].items():
        lines.append(f"- `{key}`: {', '.join(f'`{value}`' for value in values) if values else 'missing'}")
    lines.extend(["", "## model3.json"])
    if result["model3"]:
        lines.append(f"- Version: `{result['model3']['version']}`")
        lines.append(f"- Moc: `{result['model3']['moc']}`")
        lines.append(f"- Textures: `{result['model3']['textures']}`")
        lines.append(f"- Motions: `{result['model3']['motions']}`")
    else:
        lines.append("- Missing")
    lines.extend(["", "## Motions"])
    if result["motions"]:
        for motion in result["motions"]:
            lines.append(f"- `{motion['file']}`: duration `{motion['duration']}`, curves `{motion['curve_count']}`")
    else:
        lines.append("- None")
    return "\n".join(lines) + "\n"


def main() -> int:
    result = validate_export()
    print(json.dumps({"ok": result["ok"], "errors": result["errors"], "warnings": result["warnings"]}, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
