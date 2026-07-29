from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

from chisa_model_rules import FACE_RIG_BOXES, HEAD_LAYERS, PREVIEW_RULES, parameter_defaults


ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "outputs" / "live2d" / "chisa_cubism_import"
MANIFEST_PATH = PACKAGE_DIR / "cubism_layer_manifest.json"
IDLE_MOTION_PATH = PACKAGE_DIR / "motions" / "idle_blink_sway.motion3.json"
HEAD_MOTION_PATH = PACKAGE_DIR / "motions" / "head_xy_test.motion3.json"
FACE_MOTION_PATH = PACKAGE_DIR / "motions" / "face_rig_test.motion3.json"
PREVIEW_DIR = PACKAGE_DIR / "previews"
IDLE_GIF = PREVIEW_DIR / "chisa_idle_blink_sway_preview.gif"
HEAD_GIF = PREVIEW_DIR / "chisa_head_xy_preview.gif"
FACE_GIF = PREVIEW_DIR / "chisa_face_rig_preview.gif"
CONTACT_SHEET = PREVIEW_DIR / "chisa_motion_preview_contact_sheet.png"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def parse_segments(segments: list[float]) -> list[tuple[float, float]]:
    if len(segments) < 2:
        return []
    keys = [(float(segments[0]), float(segments[1]))]
    index = 2
    while index + 2 < len(segments):
        keys.append((float(segments[index + 1]), float(segments[index + 2])))
        index += 3
    return keys


def motion_value(curve: dict, time: float, fallback: float) -> float:
    keys = parse_segments(curve.get("Segments", []))
    if not keys:
        return fallback
    if time <= keys[0][0]:
        return keys[0][1]
    for (time_a, value_a), (time_b, value_b) in zip(keys, keys[1:]):
        if time_a <= time <= time_b:
            span = max(0.0001, time_b - time_a)
            factor = (time - time_a) / span
            return value_a + (value_b - value_a) * factor
    return keys[-1][1]


def params_for_motion(motion: dict, time: float) -> dict[str, float]:
    defaults = parameter_defaults()
    params = dict(defaults)
    duration = float(motion["Meta"].get("Duration", 1))
    local_time = time % duration
    for curve in motion.get("Curves", []):
        if curve.get("Target") == "Parameter":
            params[curve["Id"]] = motion_value(curve, local_time, params.get(curve["Id"], 0))
    return params


def clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return max(minimum, min(maximum, value))


def mouth_state(params: dict[str, float]) -> dict[str, float]:
    rule = PREVIEW_RULES["mouth"]
    visemes = rule["visemes"]
    raw_weights = {name: clamp(params.get(name, 0)) for name in visemes}
    total = sum(raw_weights.values())
    weights = {
        name: value / total if total > 1 else value
        for name, value in raw_weights.items()
    }
    viseme_open = sum(weights[name] * visemes[name]["open"] for name in visemes)
    viseme_total = sum(weights.values())
    sx = 1 + (params.get("ParamMouthForm", 0) * rule["form_scale_x"])
    sy = 1.0
    for name, weight in weights.items():
        sx += weight * (visemes[name]["sx"] - 1)
        sy += weight * (visemes[name]["sy"] - 1)
    return {
        "open": clamp(max(params.get("ParamMouthOpenY", 0), viseme_open)),
        "sx": max(0.45, sx),
        "sy": max(0.25, sy),
        "form": params.get("ParamMouthForm", 0),
        "teeth": sum(weights[name] * visemes[name]["teeth"] for name in visemes) if viseme_total else 0.62,
        "tongue": sum(weights[name] * visemes[name]["tongue"] for name in visemes) if viseme_total else 0.55,
        "weights": weights,
        "viseme_total": viseme_total,
    }


def transform_for(
    layer_name: str,
    params: dict[str, float],
    head_pivot: tuple[float, float],
    body_pivot: tuple[float, float],
    canvas_scale: float,
) -> dict[str, float]:
    tx_head = params.get("ParamAngleX", 0) / 30
    ty_head = params.get("ParamAngleY", 0) / 30
    breath = params.get("ParamBreath", 0)
    transform = {"x": 0.0, "y": 0.0, "r": 0.0, "sx": 1.0, "sy": 1.0, "alpha": 1.0, "parents": []}
    body_rule = PREVIEW_RULES["body"]
    head_rule = PREVIEW_RULES["head"]
    head_group = set(HEAD_LAYERS)
    hair_common_group = {"hair_back", "hair_crown", "hair_front", "accessory_hair_ribbon"}

    if layer_name == "body_merged" or layer_name == "accessory_necktie" or layer_name in head_group:
        angle_y = params.get("ParamBodyAngleY", 0)
        transform["parents"].append(
            {
                "pivot": body_pivot,
                "x": params.get("ParamBodyAngleX", 0) * body_rule["angle_x_px_per_unit"] * canvas_scale,
                "y": (angle_y * body_rule["angle_y_px_per_unit"] + breath * body_rule["breath_y_px"]) * canvas_scale,
                "r": params.get("ParamBodyAngleZ", 0) * body_rule["angle_z_rad_per_unit"],
                "sx": 1.0,
                "sy": 1.0 + angle_y * body_rule["angle_y_scale_per_unit"] + breath * body_rule["breath_scale_y"],
                "alpha": 1.0,
            }
        )
    if layer_name in head_group:
        transform["parents"].append(
            {
            "pivot": head_pivot,
            "x": tx_head * head_rule["angle_x_px"] * canvas_scale,
            "y": (ty_head * head_rule["angle_y_px"] + breath * head_rule["breath_secondary_y_px"]) * canvas_scale,
            "r": (params.get("ParamAngleZ", 0) / 30) * head_rule["angle_z_rad"],
            "sx": 1.0,
            "sy": 1.0 - ty_head * head_rule["angle_y_scale"],
            "alpha": 1.0,
            }
        )
    if layer_name in hair_common_group:
        rule = PREVIEW_RULES["hair_common"]
        sway = params.get("ParamHairCommonSway", 0)
        transform["parents"].append(
            {
                "pivot": head_pivot,
                "x": sway * rule["sway_x_px"] * canvas_scale,
                "y": abs(sway) * rule["sway_y_px"] * canvas_scale,
                "r": sway * rule["sway_rotation_rad"],
                "sx": 1.0,
                "sy": 1.0,
                "alpha": 1.0,
            }
        )
    if layer_name.startswith("face_"):
        transform["x"] += tx_head * PREVIEW_RULES["face"]["angle_x_parallax_px"] * canvas_scale
        transform["y"] += ty_head * PREVIEW_RULES["face"]["angle_y_parallax_px"] * canvas_scale
    if layer_name == "hair_front":
        rule = PREVIEW_RULES["hair_front"]
        transform["x"] += params.get("ParamHairFrontSway", 0) * rule["sway_x_px"] * canvas_scale
        transform["r"] += params.get("ParamHairFrontSway", 0) * rule["sway_rotation_rad"]
        transform["y"] += ty_head * rule["angle_y_counter_px"] * canvas_scale
        transform["y"] += breath * rule["breath_lag_y_px"] * canvas_scale
    if layer_name == "hair_back":
        rule = PREVIEW_RULES["hair_back"]
        transform["x"] += params.get("ParamHairBackSway", 0) * rule["sway_x_px"] * canvas_scale
        transform["r"] += params.get("ParamHairBackSway", 0) * rule["sway_rotation_rad"]
        transform["r"] += params.get("ParamBodyAngleZ", 0) * rule["body_angle_z_counter_rad_per_unit"]
    if layer_name == "accessory_hair_ribbon":
        rule = PREVIEW_RULES["ribbon"]
        transform["x"] += params.get("ParamRibbonSway", 0) * rule["sway_x_px"] * canvas_scale
        transform["r"] += params.get("ParamRibbonSway", 0) * rule["sway_rotation_rad"]
    if layer_name == "accessory_necktie":
        rule = PREVIEW_RULES["necktie"]
        transform["x"] += params.get("ParamNecktieSway", 0) * rule["sway_x_px"] * canvas_scale
        transform["r"] += params.get("ParamNecktieSway", 0) * rule["sway_rotation_rad"]
    if layer_name.startswith("face_eye_viewer_left_") or layer_name.startswith("face_eye_viewer_right_"):
        rule = PREVIEW_RULES["eye"]
        is_left = layer_name.startswith("face_eye_viewer_left_")
        prefix = "face_eye_viewer_left_" if is_left else "face_eye_viewer_right_"
        component = layer_name.removeprefix(prefix)
        open_id = "ParamEyeLOpen" if is_left else "ParamEyeROpen"
        smile_id = "ParamEyeLSmile" if is_left else "ParamEyeRSmile"
        base_eye_open = clamp(params.get(open_id, 1))
        smile = clamp(params.get(smile_id, 0))
        eye_open = clamp(base_eye_open * (1 - smile * rule["smile_close_bias"]))
        close_amount = 1 - base_eye_open
        if component in {"sclera", "shadow"}:
            transform["sy"] *= rule["closed_scale_y"] + (1 - rule["closed_scale_y"]) * eye_open
            transform["alpha"] = clamp(eye_open * 1.5)
        elif component in {"iris", "pupil", "highlight"}:
            transform["x"] += params.get("ParamEyeBallX", 0) * rule["gaze_x_px"] * canvas_scale
            transform["y"] += params.get("ParamEyeBallY", 0) * rule["gaze_y_px"] * canvas_scale
            form_scale = 1 + params.get("ParamEyeBallForm", 0) * rule["ball_form_scale"]
            transform["sx"] *= form_scale
            transform["sy"] *= form_scale
            transform["alpha"] = clamp(eye_open * 1.35)
        elif component == "upper_lash":
            transform["y"] += close_amount * rule["upper_lid_close_y_px"] * canvas_scale
            transform["alpha"] = clamp(eye_open * 1.5)
        elif component == "lower_lash":
            transform["y"] += close_amount * rule["lower_lid_close_y_px"] * canvas_scale
            transform["alpha"] = clamp(eye_open * 1.5)
        elif component == "eyelid":
            transform["alpha"] = clamp(close_amount * (1 - smile))
        elif component == "smile":
            transform["alpha"] = smile
    if layer_name == "face_brow_viewer_left":
        rule = PREVIEW_RULES["brow"]
        transform["y"] += params.get("ParamBrowLY", 0) * rule["move_y_px"] * canvas_scale
        transform["r"] += params.get("ParamBrowLY", 0) * rule["rotation_rad"]
    if layer_name == "face_brow_viewer_right":
        rule = PREVIEW_RULES["brow"]
        transform["y"] += params.get("ParamBrowRY", 0) * rule["move_y_px"] * canvas_scale
        transform["r"] -= params.get("ParamBrowRY", 0) * rule["rotation_rad"]
    if layer_name.startswith("face_mouth_"):
        rule = PREVIEW_RULES["mouth"]
        state = mouth_state(params)
        component = layer_name.removeprefix("face_mouth_")
        neutral_weight = clamp(1 - state["viseme_total"])
        if component.startswith("viseme_"):
            parameter_id = f"ParamMouth{component[-1].upper()}"
            transform["alpha"] = state["weights"].get(parameter_id, 0)
            return transform
        transform["sx"] *= state["sx"]
        if component in {"cavity", "teeth", "tongue"}:
            transform["sy"] *= state["sy"] * max(0.08, state["open"])
            visibility = 1.0 if component == "cavity" else state[component]
            transform["alpha"] = clamp(state["open"] * visibility * 1.5) * neutral_weight
        elif component == "upper_lip":
            transform["y"] -= state["open"] * rule["lip_open_y_px"] * canvas_scale
            transform["alpha"] *= neutral_weight
        elif component == "lower_lip":
            transform["y"] += state["open"] * rule["lip_open_y_px"] * canvas_scale
            transform["alpha"] *= neutral_weight
        elif component.startswith("corner_"):
            transform["y"] += state["form"] * rule["corner_smile_y_px"] * canvas_scale
            transform["alpha"] *= neutral_weight
    return transform


def checker(size: tuple[int, int]) -> Image.Image:
    width, height = size
    tile = 24
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for y in range(0, height, tile):
        for x in range(0, width, tile):
            color = (238, 238, 238, 255) if ((x // tile) + (y // tile)) % 2 == 0 else (214, 214, 214, 255)
            draw.rectangle((x, y, x + tile, y + tile), fill=color)
    return image


def transform_layer(image: Image.Image, pivot: tuple[float, float], transform: dict[str, float]) -> Image.Image:
    center = (float(pivot[0]), float(pivot[1]))
    scaled = image
    if abs(transform["sx"] - 1) > 0.001 or abs(transform["sy"] - 1) > 0.001:
        width, height = image.size
        affine = (
            1 / max(0.001, transform["sx"]),
            0,
            center[0] - center[0] / max(0.001, transform["sx"]),
            0,
            1 / max(0.001, transform["sy"]),
            center[1] - center[1] / max(0.001, transform["sy"]),
        )
        scaled = image.transform((width, height), Image.Transform.AFFINE, affine, Image.Resampling.BICUBIC)
    rotated = scaled.rotate(math.degrees(transform["r"]), resample=Image.Resampling.BICUBIC, center=center)
    if transform.get("alpha", 1) < 1:
        rotated = rotated.copy()
        rotated.putalpha(
            rotated.getchannel("A").point(
                lambda value: round(value * max(0.0, transform.get("alpha", 1)))
            )
        )
    output = Image.new("RGBA", image.size, (0, 0, 0, 0))
    output.alpha_composite(rotated, (round(transform["x"]), round(transform["y"])))
    return output


def shared_pivot_for(layer: dict, by_name: dict[str, dict], canvas_scale: float) -> tuple[float, float]:
    name = layer["name"]
    for prefix in ("face_eye_viewer_left_", "face_eye_viewer_right_"):
        if not name.startswith(prefix):
            continue
        component = name.removeprefix(prefix)
        pivot_component = "iris" if component in {"iris", "pupil", "highlight"} else "sclera"
        pivot_layer = by_name.get(f"{prefix}{pivot_component}")
        if pivot_layer:
            return tuple(pivot_layer["pivot_canvas"])
    if name.startswith("face_mouth_"):
        left, top, right, bottom = FACE_RIG_BOXES["mouth_closed"]
        return ((left + right) * 0.5 * canvas_scale, (top + bottom) * 0.5 * canvas_scale)
    if name in {"hair_front", "hair_back", "accessory_hair_ribbon"}:
        rule_name = "ribbon" if name == "accessory_hair_ribbon" else name
        pivot = PREVIEW_RULES[rule_name].get("pivot_canvas")
        if pivot:
            return (float(pivot[0]) * canvas_scale, float(pivot[1]) * canvas_scale)
    return tuple(layer["pivot_canvas"])


def render_frame(manifest: dict, layer_images: dict[str, Image.Image], motion: dict, time: float) -> Image.Image:
    canvas_size = tuple(manifest["canvas"])
    params = params_for_motion(motion, time)
    frame = checker(canvas_size)
    head_layer = next((layer for layer in manifest["layers"] if layer["name"] == "head_face_base"), None)
    body_layer = next((layer for layer in manifest["layers"] if layer["name"] == "body_merged"), None)
    canvas_scale = canvas_size[0] / 1024.0
    if head_layer:
        head_pivot = (
            float(head_layer["pivot_canvas"][0]),
            float(head_layer["placed_bbox"][3]) + PREVIEW_RULES["head"]["attachment_y_from_head_bottom_px"] * canvas_scale,
        )
    else:
        head_pivot = (canvas_size[0] / 2, canvas_size[1] / 9)
    body_pivot = tuple(body_layer["pivot_canvas"]) if body_layer else (canvas_size[0] / 2, canvas_size[1] / 2)
    by_name = {layer["name"]: layer for layer in manifest["layers"]}
    clipping_groups: dict[str, dict] = {}
    for layer in manifest["layers"]:
        mask_name = layer.get("clipping_layer")
        if not mask_name:
            continue
        group = clipping_groups.setdefault(mask_name, {"layers": [], "flush_order": layer["order"]})
        group["layers"].append(layer)
        group["flush_order"] = max(group["flush_order"], layer["order"])
    clipping_groups_by_order: dict[int, list[tuple[str, dict]]] = {}
    for mask_name, group in clipping_groups.items():
        clipping_groups_by_order.setdefault(group["flush_order"], []).append((mask_name, group))
    clipping_buffers = {
        mask_name: Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        for mask_name in clipping_groups
    }

    def render_layer(layer: dict, alpha_override: float | None = None) -> Image.Image:
        source = layer_images[layer["name"]]
        transform = transform_for(layer["name"], params, head_pivot, body_pivot, canvas_scale)
        local_transform = {key: transform[key] for key in ("x", "y", "r", "sx", "sy", "alpha")}
        if alpha_override is not None:
            local_transform["alpha"] = alpha_override
        pivot = shared_pivot_for(layer, by_name, canvas_scale)
        transformed = transform_layer(source, pivot, local_transform)
        for parent in reversed(transform["parents"]):
            parent_transform = {key: parent[key] for key in ("x", "y", "r", "sx", "sy", "alpha")}
            transformed = transform_layer(transformed, tuple(parent["pivot"]), parent_transform)
        return transformed

    for layer in manifest["layers"]:
        mask_name = layer.get("clipping_layer")
        if mask_name:
            clipping_buffers[mask_name].alpha_composite(render_layer(layer))
        else:
            frame.alpha_composite(render_layer(layer))
        for flush_mask_name, _ in clipping_groups_by_order.get(layer["order"], []):
            mask_layer = by_name.get(flush_mask_name)
            if not mask_layer:
                continue
            content = clipping_buffers[flush_mask_name]
            mask = render_layer(mask_layer, alpha_override=1.0)
            clipped = content.copy()
            clipped.putalpha(ImageChops.multiply(content.getchannel("A"), mask.getchannel("A")))
            frame.alpha_composite(clipped)
    return frame.convert("P", palette=Image.Palette.ADAPTIVE)


def save_gif(
    manifest: dict,
    layer_images: dict[str, Image.Image],
    motion: dict,
    path: Path,
    fps: int = 6,
    crop_box: tuple[int, int, int, int] | None = None,
    output_size: tuple[int, int] | None = None,
) -> list[Image.Image]:
    duration = float(motion["Meta"].get("Duration", 4))
    frame_count = max(8, round(duration * fps))
    frames = [render_frame(manifest, layer_images, motion, index / fps) for index in range(frame_count)]
    if crop_box:
        frames = [frame.convert("RGBA").crop(crop_box) for frame in frames]
    if output_size:
        fitted_frames = []
        for frame in frames:
            fitted = ImageOps.contain(frame.convert("RGBA"), output_size, Image.Resampling.NEAREST)
            background = Image.new("RGBA", output_size, (32, 35, 39, 255))
            background.alpha_composite(
                fitted,
                ((output_size[0] - fitted.width) // 2, (output_size[1] - fitted.height) // 2),
            )
            fitted_frames.append(background.convert("P", palette=Image.Palette.ADAPTIVE))
        frames = fitted_frames
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, optimize=True)
    return frames


def save_contact_sheet(
    idle_frames: list[Image.Image],
    head_frames: list[Image.Image],
    face_frames: list[Image.Image],
) -> None:
    samples = [
        idle_frames[0],
        idle_frames[len(idle_frames) // 3],
        idle_frames[(len(idle_frames) * 2) // 3],
        head_frames[0],
        head_frames[len(head_frames) // 3],
        head_frames[(len(head_frames) * 2) // 3],
        face_frames[0],
        face_frames[len(face_frames) // 3],
        face_frames[(len(face_frames) * 2) // 3],
    ]
    rgb_samples = [frame.convert("RGBA") for frame in samples]
    width, height = rgb_samples[0].size
    sheet = Image.new("RGBA", (width * 3, height * 3), (24, 24, 24, 255))
    labels = ["idle 0", "idle 1", "idle 2", "head 0", "head 1", "head 2", "face 0", "face 1", "face 2"]
    draw = ImageDraw.Draw(sheet)
    for index, frame in enumerate(rgb_samples):
        x = (index % 3) * width
        y = (index // 3) * height
        sheet.alpha_composite(frame, (x, y))
        draw.rectangle((x, y, x + 96, y + 24), fill=(0, 0, 0, 180))
        draw.text((x + 8, y + 6), labels[index], fill=(255, 255, 255, 255))
    sheet.save(CONTACT_SHEET)


def main() -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = read_json(MANIFEST_PATH)
    idle_motion = read_json(IDLE_MOTION_PATH)
    head_motion = read_json(HEAD_MOTION_PATH)
    face_motion = read_json(FACE_MOTION_PATH)
    scale = 0.28
    preview_manifest = {
        **manifest,
        "canvas": [round(manifest["canvas"][0] * scale), round(manifest["canvas"][1] * scale)],
        "layers": [],
    }
    layer_images = {
        layer["name"]: Image.open(PACKAGE_DIR / layer["full_canvas_png"]).convert("RGBA").resize(
            (round(manifest["canvas"][0] * scale), round(manifest["canvas"][1] * scale)),
            Image.Resampling.LANCZOS,
        )
        for layer in manifest["layers"]
    }
    for layer in manifest["layers"]:
        preview_layer = dict(layer)
        preview_layer["pivot_canvas"] = [layer["pivot_canvas"][0] * scale, layer["pivot_canvas"][1] * scale]
        preview_layer["placed_bbox"] = [round(value * scale, 3) for value in layer["placed_bbox"]]
        preview_manifest["layers"].append(preview_layer)
    idle_frames = save_gif(preview_manifest, layer_images, idle_motion, IDLE_GIF)
    head_frames = save_gif(preview_manifest, layer_images, head_motion, HEAD_GIF)
    face_crop = tuple(round(value * scale) for value in (420, 70, 610, 270))
    face_frames = save_gif(
        preview_manifest,
        layer_images,
        face_motion,
        FACE_GIF,
        fps=8,
        crop_box=face_crop,
        output_size=idle_frames[0].size,
    )
    save_contact_sheet(idle_frames, head_frames, face_frames)
    print(
        json.dumps(
            {
                "idle_gif": str(IDLE_GIF),
                "head_gif": str(HEAD_GIF),
                "face_gif": str(FACE_GIF),
                "contact_sheet": str(CONTACT_SHEET),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
