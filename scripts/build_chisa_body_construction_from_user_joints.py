from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
JOINTS = ROOT / "outputs" / "generated" / "chisa" / "chisa_user_joint_coordinates.json"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
PREVIEW = OUT_DIR / "previews" / "05_body_construction_from_user_joints.png"
DATA_OUT = OUT_DIR / "chisa_body_construction_from_user_joints.json"


def load_font(size: int) -> ImageFont.ImageFont:
    for path in ["C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT = load_font(24)
FONT_SMALL = load_font(16)


def p(points: dict, name: str) -> tuple[float, float]:
    x, y = points[name]
    return float(x), float(y)


def mid(a: tuple[float, float], b: tuple[float, float], t: float = 0.5) -> tuple[float, float]:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def unit(v: tuple[float, float]) -> tuple[float, float]:
    length = math.hypot(v[0], v[1])
    if length == 0:
        return 0.0, 0.0
    return v[0] / length, v[1] / length


def perp(v: tuple[float, float]) -> tuple[float, float]:
    return -v[1], v[0]


def capsule_polygon(a: tuple[float, float], b: tuple[float, float], width_a: float, width_b: float) -> list[list[int]]:
    axis = unit((b[0] - a[0], b[1] - a[1]))
    normal = perp(axis)
    return [
        [round(a[0] + normal[0] * width_a / 2), round(a[1] + normal[1] * width_a / 2)],
        [round(a[0] - normal[0] * width_a / 2), round(a[1] - normal[1] * width_a / 2)],
        [round(b[0] - normal[0] * width_b / 2), round(b[1] - normal[1] * width_b / 2)],
        [round(b[0] + normal[0] * width_b / 2), round(b[1] + normal[1] * width_b / 2)],
    ]


def polygon(draw: ImageDraw.ImageDraw, pts: list[list[int]], fill: tuple[int, int, int, int], outline=(20, 40, 55, 240)) -> None:
    xy = [tuple(pt) for pt in pts]
    draw.polygon(xy, fill=fill, outline=outline)
    draw.line(xy + [xy[0]], fill=outline, width=4)


def ellipse(draw: ImageDraw.ImageDraw, center: tuple[float, float], rx: float, ry: float, fill: tuple[int, int, int, int], outline=(20, 40, 55, 240)) -> list[int]:
    box = [round(center[0] - rx), round(center[1] - ry), round(center[0] + rx), round(center[1] + ry)]
    draw.ellipse(box, fill=fill, outline=outline, width=4)
    return box


def draw_joint(draw: ImageDraw.ImageDraw, xy: tuple[float, float], label: str) -> None:
    x, y = xy
    r = 11
    draw.ellipse((x - r, y - r, x + r, y + r), fill=(0, 122, 255, 220), outline=(255, 255, 255, 245), width=3)
    draw.text((x + 14, y - 10), label, font=FONT_SMALL, fill=(0, 70, 210, 255), stroke_width=2, stroke_fill=(255, 255, 255, 230))


def build_shapes(points: dict) -> dict:
    neck = p(points, "neck")
    sh_l = p(points, "shoulder_left")
    sh_r = p(points, "shoulder_right")
    hip_l = p(points, "hip_left")
    hip_r = p(points, "hip_right")
    shoulder_width = dist(sh_l, sh_r)
    hip_width = dist(hip_l, hip_r)
    torso_center_top = mid(sh_l, sh_r)
    torso_center_bottom = mid(hip_l, hip_r)
    torso_height = dist(torso_center_top, torso_center_bottom)

    head_center = (neck[0], neck[1] - shoulder_width * 0.50)
    head_rx = shoulder_width * 0.28
    head_ry = shoulder_width * 0.36

    rib_bottom = mid(torso_center_top, torso_center_bottom, 0.58)
    waist_width = max(hip_width * 0.82, shoulder_width * 0.44)
    ribcage = [
        [round(sh_r[0] + 12), round(sh_r[1] + 12)],
        [round(sh_l[0] - 12), round(sh_l[1] + 12)],
        [round(rib_bottom[0] + waist_width / 2), round(rib_bottom[1])],
        [round(rib_bottom[0] - waist_width / 2), round(rib_bottom[1])],
    ]

    pelvis_top_width = hip_width * 1.45
    pelvis_bottom = (torso_center_bottom[0], torso_center_bottom[1] + torso_height * 0.23)
    pelvis = [
        [round(torso_center_bottom[0] - pelvis_top_width / 2), round(torso_center_bottom[1] - 18)],
        [round(torso_center_bottom[0] + pelvis_top_width / 2), round(torso_center_bottom[1] - 18)],
        [round(hip_l[0] + 20), round(hip_l[1] + 24)],
        [round(pelvis_bottom[0]), round(pelvis_bottom[1])],
        [round(hip_r[0] - 20), round(hip_r[1] + 24)],
    ]

    abdomen = [
        [round(rib_bottom[0] - waist_width / 2), round(rib_bottom[1])],
        [round(rib_bottom[0] + waist_width / 2), round(rib_bottom[1])],
        [round(torso_center_bottom[0] + hip_width * 0.62), round(torso_center_bottom[1] - 20)],
        [round(torso_center_bottom[0] - hip_width * 0.62), round(torso_center_bottom[1] - 20)],
    ]

    limb_specs = {
        "upper_arm_left": ("shoulder_left", "elbow_left", shoulder_width * 0.16, shoulder_width * 0.12),
        "forearm_left": ("elbow_left", "wrist_left", shoulder_width * 0.12, shoulder_width * 0.09),
        "upper_arm_right": ("shoulder_right", "elbow_right", shoulder_width * 0.16, shoulder_width * 0.12),
        "forearm_right": ("elbow_right", "wrist_right", shoulder_width * 0.12, shoulder_width * 0.09),
        "thigh_left": ("hip_left", "knee_left", hip_width * 0.38, hip_width * 0.26),
        "shin_left": ("knee_left", "ankle_left", hip_width * 0.24, hip_width * 0.18),
        "thigh_right": ("hip_right", "knee_right", hip_width * 0.38, hip_width * 0.26),
        "shin_right": ("knee_right", "ankle_right", hip_width * 0.24, hip_width * 0.18),
    }

    shapes: dict[str, dict] = {
        "head": {"type": "ellipse", "center": [round(head_center[0]), round(head_center[1])], "rx": round(head_rx), "ry": round(head_ry)},
        "neck": {
            "type": "polygon",
            "points": capsule_polygon((neck[0], neck[1] - shoulder_width * 0.08), neck, shoulder_width * 0.17, shoulder_width * 0.22),
        },
        "ribcage": {"type": "polygon", "points": ribcage},
        "abdomen": {"type": "polygon", "points": abdomen},
        "pelvis": {"type": "polygon", "points": pelvis},
    }

    for name, (a, b, width_a, width_b) in limb_specs.items():
        shapes[name] = {"type": "polygon", "points": capsule_polygon(p(points, a), p(points, b), width_a, width_b)}

    for side in ("left", "right"):
        ankle = p(points, f"ankle_{side}")
        knee = p(points, f"knee_{side}")
        axis = unit((ankle[0] - knee[0], ankle[1] - knee[1]))
        forward = (axis[0] * hip_width * 0.35, axis[1] * hip_width * 0.35)
        foot_end = (ankle[0] + forward[0], ankle[1] + forward[1])
        shapes[f"foot_{side}"] = {"type": "polygon", "points": capsule_polygon(ankle, foot_end, hip_width * 0.22, hip_width * 0.34)}

    return shapes


def render() -> None:
    payload = json.loads(JOINTS.read_text(encoding="utf-8"))
    points = payload["points"]
    shapes = build_shapes(points)
    img = Image.open(SOURCE).convert("RGBA")
    veil = Image.new("RGBA", img.size, (255, 255, 255, 72))
    canvas = Image.alpha_composite(img, veil)
    draw = ImageDraw.Draw(canvas, "RGBA")

    colors = {
        "head": (90, 190, 220, 115),
        "neck": (240, 145, 145, 125),
        "ribcage": (170, 225, 110, 115),
        "abdomen": (95, 210, 220, 110),
        "pelvis": (65, 130, 225, 120),
        "upper_arm": (245, 185, 65, 125),
        "forearm": (70, 200, 95, 125),
        "thigh": (240, 145, 75, 125),
        "shin": (245, 205, 85, 125),
        "foot": (205, 90, 205, 125),
    }

    order = [
        "head",
        "neck",
        "ribcage",
        "abdomen",
        "pelvis",
        "upper_arm_left",
        "forearm_left",
        "upper_arm_right",
        "forearm_right",
        "thigh_left",
        "shin_left",
        "foot_left",
        "thigh_right",
        "shin_right",
        "foot_right",
    ]

    for name in order:
        shape = shapes[name]
        key = next((prefix for prefix in colors if name.startswith(prefix)), name)
        fill = colors[key]
        if shape["type"] == "ellipse":
            ellipse(draw, tuple(shape["center"]), shape["rx"], shape["ry"], fill)
        else:
            polygon(draw, shape["points"], fill)

    # Draw user-provided joint skeleton on top.
    lines = [
        ("neck", "shoulder_left"),
        ("neck", "shoulder_right"),
        ("shoulder_left", "elbow_left"),
        ("elbow_left", "wrist_left"),
        ("shoulder_right", "elbow_right"),
        ("elbow_right", "wrist_right"),
        ("shoulder_left", "hip_left"),
        ("shoulder_right", "hip_right"),
        ("hip_left", "hip_right"),
        ("hip_left", "knee_left"),
        ("knee_left", "ankle_left"),
        ("hip_right", "knee_right"),
        ("knee_right", "ankle_right"),
    ]
    for a, b in lines:
        draw.line([tuple(points[a]), tuple(points[b])], fill=(0, 105, 255, 170), width=4)

    labels = {
        "neck": "neck",
        "shoulder_left": "char L shoulder",
        "shoulder_right": "char R shoulder",
        "elbow_left": "char L elbow",
        "elbow_right": "char R elbow",
        "wrist_left": "char L wrist",
        "wrist_right": "char R wrist",
        "hip_left": "char L hip",
        "hip_right": "char R hip",
        "knee_left": "char L knee",
        "knee_right": "char R knee",
        "ankle_left": "char L ankle",
        "ankle_right": "char R ankle",
    }
    for name, point in points.items():
        draw_joint(draw, tuple(point), labels.get(name, name))

    draw.rectangle((14, 14, 760, 66), fill=(255, 255, 255, 235), outline=(0, 80, 255, 255), width=2)
    draw.text((24, 24), "05 Body Construction From User Joint Coordinates", font=FONT, fill=(0, 70, 210, 255))

    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(PREVIEW)

    data = {
        "version": "chisa_body_construction_from_user_joints_v1",
        "source": payload["source"],
        "coordinate_basis": payload.get("coordinate_basis", "character_left_right"),
        "basis": "All body construction anchors are derived from user-provided joint coordinates.",
        "user_joint_coordinates": points,
        "construction_shapes": shapes,
        "preview": "outputs/generated/chisa/previews/05_body_construction_from_user_joints.png",
        "status": "needs_user_review",
    }
    DATA_OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    render()
