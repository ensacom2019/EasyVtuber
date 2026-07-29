from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DETECTION_PATH = ROOT / "outputs" / "generated" / "chisa" / "anime_face_detector" / "chisa_a_pose_source_face_detection.json"
ANCHOR_PATH = ROOT / "outputs" / "generated" / "chisa" / "anime_face_detector" / "chisa_face_anchor.json"
ANCHOR_PREVIEW_PATH = ROOT / "outputs" / "generated" / "chisa" / "anime_face_detector" / "chisa_face_anchor_locked_preview.png"
REFERENCE_FACE_ANCHOR_PATH = ROOT / "outputs" / "live2d" / "chisa_anime25d_preview" / "reference_face_anchor.json"
SOURCE_PATH = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
GPT_DIR = ROOT / "outputs" / "generated" / "chisa" / "gpt_image_parts"
PLACEMENT_PATH = GPT_DIR / "chisa_layer_placement.json"
USER_LOCK_PATH = GPT_DIR / "USER_LOCKED_PLACEMENT.json"

FACE_LAYER_NAMES = [
    "face_brow_viewer_left",
    "face_brow_viewer_right",
    "face_eye_viewer_left",
    "face_eye_viewer_right",
    "face_nose",
    "face_mouth",
]

FACE_ART_SCALE_MULTIPLIER = 1.10
EYE_ART_SCALE_MULTIPLIER = 0.98
BROW_ART_SCALE_MULTIPLIER = 0.88
REFERENCE_CHEEK_WIDTH_TO_HEAD_WIDTH = 0.62
MAX_EYE_SPAN_TO_HEAD_WIDTH = 0.36
MAX_EYE_SPAN_TO_FACE_WIDTH = 0.50
TARGET_FACE_WIDTH_TO_HEAD_CORE_WIDTH = 0.62
TARGET_FACE_HEIGHT_TO_HEAD_CORE_HEIGHT = 0.54


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def center(box: list[float] | tuple[float, float, float, float]) -> np.ndarray:
    return np.array([(box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0], dtype=float)


def group_box(points: np.ndarray, pad_x: float, pad_y: float) -> list[float]:
    return [
        float(points[:, 0].min() - pad_x),
        float(points[:, 1].min() - pad_y),
        float(points[:, 0].max() + pad_x),
        float(points[:, 1].max() + pad_y),
    ]


def layer_by_name(placement: dict) -> dict[str, dict]:
    return {layer["name"]: layer for layer in placement["layers"]}


def apply_current_manual_lock(placement: dict) -> dict:
    if not USER_LOCK_PATH.exists():
        return placement
    lock = read_json(USER_LOCK_PATH)
    locked_layers = lock.get("locked_layers", {})
    return {
        **placement,
        "layers": [
            {
                **layer,
                **{
                    key: locked_layers.get(layer["name"], {}).get(key, layer[key])
                    for key in ("left", "top", "scale")
                },
            }
            for layer in placement["layers"]
        ],
    }


def placed_box(layer: dict) -> list[float]:
    return [
        float(layer["left"] + layer["source_bbox"][0] * layer["scale"]),
        float(layer["top"] + layer["source_bbox"][1] * layer["scale"]),
        float(layer["left"] + layer["source_bbox"][2] * layer["scale"]),
        float(layer["top"] + layer["source_bbox"][3] * layer["scale"]),
    ]


def union_box(boxes: list[list[float]]) -> list[float]:
    return [
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    ]


def face_target_boxes(kpts: np.ndarray) -> dict[str, list[float]]:
    left_eye = kpts[11:17, :2]
    right_eye = kpts[17:23, :2]
    mouth = kpts[24:28, :2]
    nose = kpts[23:24, :2]
    brows_left = kpts[5:8, :2]
    brows_right = kpts[8:11, :2]
    return {
        "face_brow_viewer_left": group_box(brows_left, 7, 5),
        "face_brow_viewer_right": group_box(brows_right, 7, 5),
        "face_eye_viewer_left": group_box(left_eye, 7, 5),
        "face_eye_viewer_right": group_box(right_eye, 7, 5),
        "face_nose": group_box(nose, 4, 7),
        "face_mouth": group_box(mouth, 8, 5),
    }


def fixed_head_core_report(layers: dict[str, dict], detector_face_box: list[int]) -> dict:
    head_layer_names = ("head_face_base", "hair_front")
    current_boxes = {name: placed_box(layers[name]) for name in head_layer_names}
    current_union = union_box(list(current_boxes.values()))
    head_w = max(1.0, current_union[2] - current_union[0])
    head_h = max(1.0, current_union[3] - current_union[1])
    detector_w = max(1.0, float(detector_face_box[2] - detector_face_box[0]))
    detector_h = max(1.0, float(detector_face_box[3] - detector_face_box[1]))
    target_w = min(detector_w, head_w * TARGET_FACE_WIDTH_TO_HEAD_CORE_WIDTH)
    target_h = min(detector_h, head_h * TARGET_FACE_HEIGHT_TO_HEAD_CORE_HEIGHT)
    face_center = center(detector_face_box)
    safe_box = [
        max(float(detector_face_box[0]), float(face_center[0] - target_w / 2.0)),
        max(float(detector_face_box[1]), float(face_center[1] - target_h / 2.0)),
        min(float(detector_face_box[2]), float(face_center[0] + target_w / 2.0)),
        min(float(detector_face_box[3]), float(face_center[1] + target_h / 2.0)),
    ]
    return {
        "head_core_layers": list(head_layer_names),
        "head_core_box": [round(float(v), 3) for v in current_union],
        "detector_face_box": [round(float(v), 3) for v in detector_face_box],
        "effective_face_safe_box": [round(float(v), 3) for v in safe_box],
        "target_face_width_to_head_core_width": TARGET_FACE_WIDTH_TO_HEAD_CORE_WIDTH,
        "target_face_height_to_head_core_height": TARGET_FACE_HEIGHT_TO_HEAD_CORE_HEIGHT,
        "head_core_scale_multiplier": 1.0,
        "detector_face_width_to_head_core_width": round(detector_w / head_w, 4),
        "effective_face_width_to_head_core_width": round((safe_box[2] - safe_box[0]) / head_w, 4),
        "detector_face_height_to_head_core_height": round(detector_h / head_h, 4),
        "effective_face_height_to_head_core_height": round((safe_box[3] - safe_box[1]) / head_h, 4),
    }


def spread_horizontal_box(box: list[float], center_x: float, multiplier: float) -> list[float]:
    box_center = (box[0] + box[2]) / 2.0
    shifted_center = center_x + (box_center - center_x) * multiplier
    shift = shifted_center - box_center
    return [box[0] + shift, box[1], box[2] + shift, box[3]]


def reference_eye_ratio() -> dict:
    reference = read_json(REFERENCE_FACE_ANCHOR_PATH)
    cheek_width = max(1.0, float(reference["right_cheek"][0] - reference["left_cheek"][0]))
    eye_span = float(reference["eye_span"])
    return {
        "source": str(REFERENCE_FACE_ANCHOR_PATH.relative_to(ROOT)).replace("\\", "/"),
        "reference_eye_span": round(eye_span, 3),
        "reference_cheek_width": round(cheek_width, 3),
        "eye_span_to_cheek_width": round(eye_span / cheek_width, 4),
        "cheek_width_to_head_width": REFERENCE_CHEEK_WIDTH_TO_HEAD_WIDTH,
        "max_eye_span_to_head_width": MAX_EYE_SPAN_TO_HEAD_WIDTH,
        "max_eye_span_to_face_width": MAX_EYE_SPAN_TO_FACE_WIDTH,
    }


def compute_anchor_lock(detection: dict, placement: dict) -> dict:
    face = detection["faces"][0]
    kpts = np.array(face["keypoints_xy_conf"], dtype=float)
    layers = layer_by_name(placement)

    target_left_eye_center = kpts[11:17, :2].mean(axis=0)
    target_right_eye_center = kpts[17:23, :2].mean(axis=0)
    target_eye_mid = (target_left_eye_center + target_right_eye_center) / 2.0
    target_eye_distance = float(np.linalg.norm(target_right_eye_center - target_left_eye_center))

    source_left_eye_center = center(layers["face_eye_viewer_left"]["source_bbox"])
    source_right_eye_center = center(layers["face_eye_viewer_right"]["source_bbox"])
    source_eye_mid = (source_left_eye_center + source_right_eye_center) / 2.0
    source_eye_distance = float(np.linalg.norm(source_right_eye_center - source_left_eye_center))
    detector_face_box = face["bbox_xyxy_int_clamped"]
    head_core_report = fixed_head_core_report(layers, detector_face_box)
    face_box = head_core_report["effective_face_safe_box"]

    target_boxes = face_target_boxes(kpts)
    head_base = layers["head_face_base"]
    head_box = [
        round(head_base["left"] + head_base["source_bbox"][0] * head_base["scale"], 3),
        round(head_base["top"] + head_base["source_bbox"][1] * head_base["scale"], 3),
        round(head_base["left"] + head_base["source_bbox"][2] * head_base["scale"], 3),
        round(head_base["top"] + head_base["source_bbox"][3] * head_base["scale"], 3),
    ]
    head_w = max(1.0, head_box[2] - head_box[0])
    head_h = max(1.0, head_box[3] - head_box[1])
    ref_ratio = reference_eye_ratio()
    raw_left_eye_center = center(target_boxes["face_eye_viewer_left"])
    raw_right_eye_center = center(target_boxes["face_eye_viewer_right"])
    raw_eye_span = max(1.0, float(raw_right_eye_center[0] - raw_left_eye_center[0]))
    face_w = max(1.0, float(face_box[2] - face_box[0]))
    reference_target_eye_span = head_w * REFERENCE_CHEEK_WIDTH_TO_HEAD_WIDTH * ref_ratio["eye_span_to_cheek_width"]
    capped_target_eye_span = min(
        reference_target_eye_span,
        head_w * MAX_EYE_SPAN_TO_HEAD_WIDTH,
        face_w * MAX_EYE_SPAN_TO_FACE_WIDTH,
    )
    horizontal_spread_multiplier = capped_target_eye_span / raw_eye_span
    face_center_x = float((face_box[0] + face_box[2]) / 2.0)
    for paired_name in (
        "face_brow_viewer_left",
        "face_brow_viewer_right",
        "face_eye_viewer_left",
        "face_eye_viewer_right",
    ):
        target_boxes[paired_name] = spread_horizontal_box(
            target_boxes[paired_name],
            face_center_x,
            horizontal_spread_multiplier,
        )
    locked_layers = {}
    representative_scales = []
    for name in FACE_LAYER_NAMES:
        src = layers[name]["source_bbox"]
        target = target_boxes[name]
        src_w = max(1.0, float(src[2] - src[0]))
        src_h = max(1.0, float(src[3] - src[1]))
        target_w = max(1.0, float(target[2] - target[0]))
        target_h = max(1.0, float(target[3] - target[1]))
        if name == "face_nose":
            scale = target_h / src_h
        else:
            scale = target_w / src_w
        if name in ("face_eye_viewer_left", "face_eye_viewer_right"):
            scale_multiplier = EYE_ART_SCALE_MULTIPLIER
        elif name in ("face_brow_viewer_left", "face_brow_viewer_right"):
            scale_multiplier = BROW_ART_SCALE_MULTIPLIER
        else:
            scale_multiplier = FACE_ART_SCALE_MULTIPLIER
        scale *= scale_multiplier
        source_center = center(src)
        target_center = center(target)
        left, top = (target_center - source_center * scale).tolist()
        locked_layers[name] = {
            "left": round(left, 3),
            "top": round(top, 3),
            "scale": round(scale, 6),
            "art_scale_multiplier": scale_multiplier,
            "anchor_source": "anime_face_detector_feature_box",
        }
        if name.startswith("face_eye_"):
            representative_scales.append(scale)

    representative_scale = float(np.mean(representative_scales)) if representative_scales else 0.0
    placed_boxes = {}
    for name in FACE_LAYER_NAMES:
        src = layers[name]["source_bbox"]
        lock = locked_layers[name]
        left = lock["left"]
        top = lock["top"]
        scale = lock["scale"]
        placed_boxes[name] = [
            round(left + src[0] * scale, 3),
            round(top + src[1] * scale, 3),
            round(left + src[2] * scale, 3),
            round(top + src[3] * scale, 3),
        ]
    feature_box = [
        min(box[0] for box in placed_boxes.values()),
        min(box[1] for box in placed_boxes.values()),
        max(box[2] for box in placed_boxes.values()),
        max(box[3] for box in placed_boxes.values()),
    ]
    eye_outer_box = [
        min(placed_boxes["face_eye_viewer_left"][0], placed_boxes["face_eye_viewer_right"][0]),
        min(placed_boxes["face_eye_viewer_left"][1], placed_boxes["face_eye_viewer_right"][1]),
        max(placed_boxes["face_eye_viewer_left"][2], placed_boxes["face_eye_viewer_right"][2]),
        max(placed_boxes["face_eye_viewer_left"][3], placed_boxes["face_eye_viewer_right"][3]),
    ]
    ratio_report = {
        "head_face_base_box": head_box,
        "reference_ratio": {
            **ref_ratio,
            "raw_detector_eye_span": round(raw_eye_span, 3),
            "reference_target_eye_span": round(reference_target_eye_span, 3),
            "capped_target_eye_span": round(capped_target_eye_span, 3),
            "applied_horizontal_spread_multiplier": round(horizontal_spread_multiplier, 4),
            "face_bbox_width": round(face_w, 3),
        },
        "head_core_ratio": head_core_report,
        "feature_outer_box": [round(float(v), 3) for v in feature_box],
        "eye_outer_box": [round(float(v), 3) for v in eye_outer_box],
        "eye_outer_width_to_head_width": round((eye_outer_box[2] - eye_outer_box[0]) / head_w, 4),
        "eye_height_to_head_height": round(max(
            placed_boxes["face_eye_viewer_left"][3] - placed_boxes["face_eye_viewer_left"][1],
            placed_boxes["face_eye_viewer_right"][3] - placed_boxes["face_eye_viewer_right"][1],
        ) / head_h, 4),
        "feature_outer_width_to_head_width": round((feature_box[2] - feature_box[0]) / head_w, 4),
        "mouth_center_y_to_head_height": round(((placed_boxes["face_mouth"][1] + placed_boxes["face_mouth"][3]) / 2 - head_box[1]) / head_h, 4),
        "aesthetic_intent": "Use the provided face-ratio reference, then constrain eye/brow spacing to the visible face box so features do not invade the ear area.",
    }

    return {
        "version": "chisa_face_anchor_detector_diagnostic_v12",
        "basis": {
            "detector": detection["tool"],
            "detector_json": str(DETECTION_PATH.relative_to(ROOT)).replace("\\", "/"),
            "source_image": detection["source_image"],
            "face_bbox_xyxy": face["bbox_xyxy_int_clamped"],
            "face_score": face["score"],
            "keypoint_count": face["keypoint_count"],
            "method": "Compare detector bbox and 28 landmarks against the reviewed manual placement. Detector output is diagnostic and cannot update the active lock.",
        },
        "eye_alignment": {
            "target_left_eye_center": [round(float(v), 3) for v in target_left_eye_center],
            "target_right_eye_center": [round(float(v), 3) for v in target_right_eye_center],
            "target_eye_distance": round(target_eye_distance, 3),
            "source_left_eye_center": [round(float(v), 3) for v in source_left_eye_center],
            "source_right_eye_center": [round(float(v), 3) for v in source_right_eye_center],
            "source_eye_distance": round(source_eye_distance, 3),
        },
        "computed_face_lock": {
            "mode": "per_feature_box",
            "representative_eye_scale": round(representative_scale, 6),
            "art_scale_multiplier": FACE_ART_SCALE_MULTIPLIER,
            "eye_art_scale_multiplier": EYE_ART_SCALE_MULTIPLIER,
            "brow_art_scale_multiplier": BROW_ART_SCALE_MULTIPLIER,
            "head_core_scale_multiplier": 1.0,
            "horizontal_spread_multiplier": round(horizontal_spread_multiplier, 6),
        },
        "head_ratio_report": ratio_report,
        "candidate_transforms": locked_layers,
        "target_boxes": {name: [round(float(v), 3) for v in box] for name, box in target_boxes.items()},
        "placed_boxes_from_lock": placed_boxes,
        "notes": [
            "This detector result is a diagnostic comparison and does not replace the reviewed manual source guide.",
            "Detector landmarks are not accepted placement anchors and cannot update USER_LOCKED_PLACEMENT.json.",
        ],
    }


def render_anchor_preview(anchor: dict, placement: dict) -> None:
    source = Image.open(SOURCE_PATH).convert("RGBA")
    bg = Image.blend(Image.new("RGBA", source.size, (246, 246, 242, 255)), source, 0.42)
    draw = ImageDraw.Draw(bg)
    font = ImageFont.load_default()

    face_box = anchor["basis"]["face_bbox_xyxy"]
    draw.rectangle(tuple(face_box), outline=(0, 188, 212, 255), width=3)
    draw.text((24, 24), "detector diagnostic only - active manual placement unchanged", fill=(0, 105, 125, 255), font=font)

    colors = {
        "face_brow_viewer_left": (255, 120, 0, 255),
        "face_brow_viewer_right": (255, 120, 0, 255),
        "face_eye_viewer_left": (60, 120, 255, 255),
        "face_eye_viewer_right": (60, 120, 255, 255),
        "face_nose": (255, 170, 0, 255),
        "face_mouth": (255, 70, 120, 255),
    }
    for name in FACE_LAYER_NAMES:
        target = anchor["target_boxes"][name]
        placed = anchor["placed_boxes_from_lock"][name]
        color = colors[name]
        draw.rectangle(tuple(target), outline=color, width=2)
        draw.rectangle(tuple(placed), outline=(230, 0, 170, 255), width=2)
        draw.text((placed[0], placed[1] - 10), name.replace("face_", ""), fill=color, font=font)

    # Composite detector-proposed transforms in translucent magenta for comparison only.
    for layer in placement["layers"]:
        if layer["name"] not in FACE_LAYER_NAMES:
            continue
        lock = anchor["candidate_transforms"][layer["name"]]
        img = Image.open(GPT_DIR / layer["file"]).convert("RGBA")
        scale = lock["scale"]
        size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
        img = img.resize(size, Image.Resampling.LANCZOS)
        arr = np.array(img)
        arr[:, :, 0] = 255
        arr[:, :, 1] = np.minimum(arr[:, :, 1], 60)
        arr[:, :, 2] = 190
        arr[:, :, 3] = np.minimum(arr[:, :, 3].astype(np.float32) * 0.72, 210).astype(np.uint8)
        bg.alpha_composite(Image.fromarray(arr, "RGBA"), (round(lock["left"]), round(lock["top"])))

    bg.save(ANCHOR_PREVIEW_PATH)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-lock", action="store_true", help="Disabled legacy option; detector output cannot update the active lock.")
    args = parser.parse_args()
    if args.write_lock:
        parser.error(
            "--write-lock is disabled by active rig rules; review the diagnostic preview and update the manual source guide instead."
        )

    detection = read_json(DETECTION_PATH)
    placement = apply_current_manual_lock(read_json(PLACEMENT_PATH))
    anchor = compute_anchor_lock(detection, placement)
    write_json(ANCHOR_PATH, anchor)
    render_anchor_preview(anchor, placement)
    print(
        json.dumps(
            {
                "anchor": str(ANCHOR_PATH.relative_to(ROOT)).replace("\\", "/"),
                "preview": str(ANCHOR_PREVIEW_PATH.relative_to(ROOT)).replace("\\", "/"),
                "computed_face_lock": anchor["computed_face_lock"],
                "detector_role": "diagnostic_only",
                "user_lock_updated": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
