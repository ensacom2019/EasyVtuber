"""Reject a face guide that merges neck skin into the face base."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GUIDE_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "measured_semantic_guide_v3.json"
MANIFEST_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "character_manifest.json"
PREVIEW_PATH = ROOT / "outputs" / "live2d" / "varsity_bob_preview" / "index.html"
MEASUREMENT_PATH = ROOT / "outputs" / "generated" / "varsity_bob" / "face_neck_contour_measurement_v5.json"


def main() -> None:
    guide = json.loads(GUIDE_PATH.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    preview = PREVIEW_PATH.read_text(encoding="utf-8")
    measurement = json.loads(MEASUREMENT_PATH.read_text(encoding="utf-8"))
    groups = guide["groups"]
    face = groups.get("head_face_base", {})
    neck = groups.get("neck_base", {})
    errors: list[str] = []

    if "visible_face_contour" not in face or "neck" in face:
        errors.append("head_face_base must contain only a face contour")
    if not all(key in neck for key in ("visible_neck_contour", "face_attachment", "collar_occlusion", "rig_parent")):
        errors.append("neck_base is missing its independent contour or attachment metadata")
    if face.get("visible_face_contour") != measurement.get("recommended_face_contour"):
        errors.append("face contour differs from the source-measured recommendation")
    if neck.get("visible_neck_contour") != measurement.get("recommended_neck_contour"):
        errors.append("neck contour differs from the source-measured recommendation")
    for guide_key, measurement_key in (
        ("hidden_under_head_overlap", "recommended_hidden_under_head_overlap"),
        ("paint_detail_reference", "recommended_paint_detail_reference"),
        ("collar_occlusion", "recommended_collar_occlusion"),
    ):
        if neck.get(guide_key) != measurement.get(measurement_key):
            errors.append(f"{guide_key} differs from the source-measured recommendation")
    if neck.get("paint_detail_reference", {}).get("edge_class") != "paint_detail_not_cut_boundary":
        errors.append("neck paint details are not explicitly prevented from becoming cut boundaries")
    if any(key in neck for key in ("under_jaw_shadow", "clavicle_left", "clavicle_right")):
        errors.append("tonal neck details are incorrectly promoted to part-boundary guides")
    if neck.get("rig_parent") != "body_upper" or neck.get("render_policy") != "above body_upper, below head_face_base":
        errors.append("neck_base has an invalid render or rig parent relationship")
    if "neck_base" not in manifest.get("coarse_part_plan", []) or "neck_base" not in manifest.get("part_relationships", {}):
        errors.append("character manifest does not plan neck_base as a separate part")
    for literal in ("guides.face.outline", "guides.neck.outline", "[403, 330]", "[432, 304]", "[432, 379]"):
        if literal not in preview:
            errors.append(f"preview is missing split guide literal: {literal}")
    if "underJawShadow" in preview or "clavicleLeft" in preview or "clavicleRight" in preview:
        errors.append("preview draws tonal neck references as structural outlines")
    if "guides.face.neck" in preview or "guides.neck.faceAttachment" in preview:
        errors.append("preview still merges neck into the face guide")

    if errors:
        for error in errors:
            print(f"FACE-NECK SPLIT REJECTED: {error}")
        raise SystemExit(1)
    print("FACE-NECK SPLIT ACCEPTED AS A REVIEW CANDIDATE")


if __name__ == "__main__":
    main()
