from __future__ import annotations

import json
import math
import subprocess
import sys
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from chisa_model_rules import REQUIRED_LAYERS, RIG_RULES_VERSION, SOURCE_RULES_VERSION

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts" / "USER_LOCKED_PLACEMENT.json"
MAX_PAYLOAD_BYTES = 1_000_000


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def normalize_alignment_payload(data: dict, current: dict) -> dict:
    incoming = data.get("locked_layers")
    if not isinstance(incoming, dict):
        raise ValueError("locked_layers must be an object")
    unknown_layers = set(incoming) - set(REQUIRED_LAYERS)
    if unknown_layers:
        raise ValueError(f"Unknown layers in manual lock: {sorted(unknown_layers)}")

    normalized_layers: dict[str, dict] = {}
    for name, transform in incoming.items():
        if not isinstance(transform, dict):
            raise ValueError(f"{name} transform must be an object")
        unknown_fields = set(transform) - {"left", "top", "scale", "anchor_source"}
        if unknown_fields:
            raise ValueError(f"{name} has unsupported lock fields: {sorted(unknown_fields)}")
        if not all(field in transform for field in ("left", "top", "scale")):
            raise ValueError(f"{name} requires left, top, and scale")
        left, top, scale = (float(transform[field]) for field in ("left", "top", "scale"))
        if not all(math.isfinite(value) for value in (left, top, scale)) or scale <= 0:
            raise ValueError(f"{name} transform must contain finite coordinates and a positive scale")
        normalized_layers[name] = {
            "left": round(left, 3),
            "top": round(top, 3),
            "scale": round(scale, 6),
            "anchor_source": "manual_alignment_tool",
        }

    version = "chisa_placement_lock_v4_manual_browser_adjustment"
    previous_version = current.get("previous_version") if current.get("version") == version else current.get("version")
    rules = dict(current.get("rules", {}))
    rules.update(
        {
            "placement_authority": "user_manual_browser_alignment",
            "detector_role": "diagnostic_only",
            "reason": "Explicit browser adjustments override canonical generated-part transforms. Detector output remains diagnostic only.",
        }
    )
    return {
        **current,
        "version": version,
        "previous_version": previous_version,
        "locked_at": data.get("locked_at", str(date.today())),
        "updated_at": str(date.today()),
        "placement_mode": "manual_alignment_browser_tool",
        "rig_rules_version": RIG_RULES_VERSION,
        "source_rules_version": SOURCE_RULES_VERSION,
        "source_guides": data.get("source_guides", current.get("source_guides", {})),
        "rules": rules,
        "locked_layers": normalized_layers,
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def do_POST(self) -> None:
        if self.path != "/api/save_alignment":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_PAYLOAD_BYTES:
                raise ValueError(f"Content-Length must be between 1 and {MAX_PAYLOAD_BYTES} bytes")
            payload = self.rfile.read(length).decode("utf-8")
            data = json.loads(payload)
            previous_text = LOCK_PATH.read_text(encoding="utf-8")
            normalized = normalize_alignment_payload(data, read_json(LOCK_PATH))
            LOCK_PATH.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "build_chisa_cubism_package.py")],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            validation = None
            if completed.returncode == 0:
                validation = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "validate_chisa_cubism_package.py")],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                )
            ok = completed.returncode == 0 and validation is not None and validation.returncode == 0
            if not ok:
                LOCK_PATH.write_text(previous_text, encoding="utf-8")
                subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "build_chisa_cubism_package.py")],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                )
            command_output = completed.stdout + completed.stderr
            if validation is not None:
                command_output += validation.stdout + validation.stderr
            response = {
                "ok": ok,
                "lock_restored": not ok,
                "output": command_output[-4000:],
            }
            self.send_response(200 if ok else 500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))
        except Exception as exc:
            self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8"))


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8766), Handler)
    print("Serving Chisa alignment tool on http://127.0.0.1:8766/")
    server.serve_forever()


if __name__ == "__main__":
    main()
