from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PSD_PATH = ROOT / "outputs" / "live2d" / "chisa_cubism_import" / "chisa_cubism_import.psd"
REPORT_PATH = ROOT / "outputs" / "live2d" / "chisa_cubism_import" / "cubism_launcher_report.json"


COMMON_DIRS = [
    Path("C:/Program Files"),
    Path("C:/Program Files (x86)"),
    Path.home() / "AppData" / "Local" / "Programs",
    Path("C:/ProgramData/Microsoft/Windows/Start Menu/Programs"),
    Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs",
]

KNOWN_CANDIDATES = [
    Path("C:/Program Files/Live2D Cubism/CubismEditor.exe"),
    Path("C:/Program Files/Live2D Cubism 5.3/CubismEditor5.exe"),
    Path("C:/Program Files/Live2D Cubism 5/CubismEditor.exe"),
    Path("C:/Program Files/Live2D Cubism 4.2/CubismEditor.exe"),
    Path("C:/Program Files/Live2D Cubism 4.1/CubismEditor.exe"),
    Path("C:/Program Files/Live2D Cubism 4.0/CubismEditor.exe"),
    Path("C:/Program Files (x86)/Live2D Cubism/CubismEditor.exe"),
    Path.home() / "AppData" / "Local" / "Programs" / "Live2D Cubism" / "CubismEditor.exe",
    Path.home() / "AppData" / "Local" / "Programs" / "Live2D Cubism 5" / "CubismEditor.exe",
]


EXECUTABLE_PATTERNS = (
    "*Cubism*.exe",
    "*Live2D*.exe",
    "*Cubism*.lnk",
    "*Live2D*.lnk",
)


def filesystem_roots() -> list[Path]:
    roots = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = Path(f"{letter}:/")
        if root.exists():
            roots.append(root)
    return roots


def is_likely_editor(path: Path) -> bool:
    text = str(path).lower()
    return "cubism" in text and path.suffix.lower() in {".exe", ".lnk"}


def find_candidates(search_all_drives: bool = False) -> list[Path]:
    if not search_all_drives:
        return [path for path in KNOWN_CANDIDATES if path.exists()]

    roots = filesystem_roots() if search_all_drives else COMMON_DIRS
    candidates: list[Path] = []
    seen = set()
    for root in roots:
        if not root.exists():
            continue
        for pattern in EXECUTABLE_PATTERNS:
            try:
                matches = root.rglob(pattern) if search_all_drives else bounded_glob(root, pattern, max_depth=5)
                for path in matches:
                    key = str(path).lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    if is_likely_editor(path):
                        candidates.append(path)
            except (PermissionError, OSError):
                continue
    return sorted(candidates, key=lambda item: (0 if "editor" in item.name.lower() else 1, len(str(item))))


def bounded_glob(root: Path, pattern: str, max_depth: int) -> list[Path]:
    matches: list[Path] = []
    stack = [(root, 0)]
    while stack:
        folder, depth = stack.pop()
        try:
            for child in folder.iterdir():
                if child.is_file() and child.match(pattern):
                    matches.append(child)
                elif child.is_dir() and depth < max_depth:
                    stack.append((child, depth + 1))
        except (PermissionError, OSError):
            continue
    return matches


def write_report(candidates: list[Path], opened: Path | None, error: str | None) -> None:
    REPORT_PATH.write_text(
        json.dumps(
            {
                "psd": str(PSD_PATH),
                "candidates": [str(path) for path in candidates],
                "opened": str(opened) if opened else None,
                "error": error,
                "next_step": "Import the PSD into Live2D Cubism, then follow CUBISM_WORK_ORDER.md.",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Find Live2D Cubism Editor and open the Chisa PSD handoff.")
    parser.add_argument("--cubism", type=Path, help="Explicit path to Cubism Editor executable.")
    parser.add_argument("--all-drives", action="store_true", help="Search every mounted drive instead of common locations.")
    parser.add_argument("--open", action="store_true", help="Open Cubism with the PSD if an executable is found.")
    args = parser.parse_args()

    if not PSD_PATH.exists():
        write_report([], None, f"Missing PSD: {PSD_PATH}")
        print(json.dumps({"ok": False, "error": f"Missing PSD: {PSD_PATH}"}, ensure_ascii=False, indent=2))
        return 1

    candidates = [args.cubism] if args.cubism else find_candidates(args.all_drives)
    candidates = [path for path in candidates if path and path.exists()]
    opened = None
    error = None

    if args.open:
        if not candidates:
            error = "No Cubism executable found. Install Live2D Cubism or pass --cubism <path>."
        else:
            opened = candidates[0]
            subprocess.Popen([str(opened), str(PSD_PATH)], cwd=str(ROOT), close_fds=True)

    write_report(candidates, opened, error)
    print(
        json.dumps(
            {
                "ok": error is None,
                "psd": str(PSD_PATH),
                "candidates": [str(path) for path in candidates],
                "opened": str(opened) if opened else None,
                "error": error,
                "report": str(REPORT_PATH),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
