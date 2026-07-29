from __future__ import annotations

import base64
import json
import mimetypes
import re
import shutil
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse


ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
DATASET_DIR = ROOT / "datasets" / "joint_annotations"
ANNOTATIONS_DIR = DATASET_DIR / "annotations"
IMAGES_DIR = DATASET_DIR / "images"
MANIFEST = DATASET_DIR / "manifest.jsonl"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def safe_slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    return cleaned.strip("._") or "sample"


def rel_path(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def decode_data_url(data_url: str) -> tuple[bytes, str]:
    header, encoded = data_url.split(",", 1)
    mime = "application/octet-stream"
    if header.startswith("data:") and ";base64" in header:
        mime = header[5:].split(";", 1)[0]
    extension = mimetypes.guess_extension(mime) or ".png"
    return base64.b64decode(encoded), extension


class DatasetHandler(BaseHTTPRequestHandler):
    server_version = "JointDatasetServer/1.0"

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in {"/", "/joint_marker.html"}:
            self.serve_file(TOOLS_DIR / "joint_marker.html")
            return
        if parsed.path == "/api/health":
            self.write_json({"ok": True, "dataset_dir": rel_path(DATASET_DIR)})
            return

        candidate = (ROOT / unquote(parsed.path.lstrip("/"))).resolve()
        try:
            candidate.relative_to(ROOT)
        except ValueError:
            self.send_error(403)
            return
        if candidate.is_file():
            self.serve_file(candidate)
            return
        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/save-joint-sample":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            result = save_sample(payload)
        except Exception as exc:
            self.write_json({"ok": False, "error": str(exc)}, status=400)
            return
        self.write_json({"ok": True, **result})

    def serve_file(self, path: Path) -> None:
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def write_json(self, payload: dict, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def save_sample(payload: dict) -> dict:
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    ANNOTATIONS_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    character_id = safe_slug(payload.get("character_id") or "chisa")
    sample_id = safe_slug(payload.get("sample_id") or f"{character_id}_{timestamp}")

    image_info = payload.get("image", {})
    image_filename = safe_slug(image_info.get("filename") or f"{sample_id}.png")
    image_path = IMAGES_DIR / image_filename

    image_data_url = image_info.get("data_url")
    if image_data_url:
        image_bytes, extension = decode_data_url(image_data_url)
        if not image_path.suffix:
            image_path = image_path.with_suffix(extension)
        image_path.write_bytes(image_bytes)
    else:
        source = payload.get("source") or "workspace/source_character/chisa/chisa_a_pose_source.png"
        source_path = (ROOT / source).resolve()
        source_path.relative_to(ROOT)
        if not source_path.exists():
            raise FileNotFoundError(source)
        if not image_path.suffix:
            image_path = image_path.with_suffix(source_path.suffix or ".png")
        shutil.copy2(source_path, image_path)

    annotation = {
        "version": payload.get("version", "chisa_user_joint_coordinates_v1"),
        "dataset_version": "joint_annotations_v1",
        "sample_id": sample_id,
        "created_at": timestamp,
        "character_id": character_id,
        "source": payload.get("source"),
        "image": rel_path(image_path),
        "image_size": payload.get("image_size"),
        "coordinate_basis": payload.get("coordinate_basis", "character_left_right"),
        "left_right_note": payload.get("left_right_note"),
        "points": payload.get("points", {}),
        "visibility": payload.get("visibility", {}),
        "notes": payload.get("notes", ""),
    }

    annotation_path = ANNOTATIONS_DIR / f"{sample_id}.json"
    annotation_path.write_text(json.dumps(annotation, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest_record = {
        "sample_id": sample_id,
        "annotation": rel_path(annotation_path),
        "image": rel_path(image_path),
        "point_count": len(annotation["points"]),
        "created_at": timestamp,
    }
    with MANIFEST.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(manifest_record, ensure_ascii=False) + "\n")

    return {
        "sample_id": sample_id,
        "annotation": manifest_record["annotation"],
        "image": manifest_record["image"],
        "manifest": rel_path(MANIFEST),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Serve the joint marker and save downloaded annotations into a dataset.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.host, args.port), DatasetHandler)
    print(f"Joint marker: http://{args.host}:{args.port}/joint_marker.html")
    print(f"Dataset dir: {DATASET_DIR}")
    server.serve_forever()


if __name__ == "__main__":
    main()
