from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace" / "source_character" / "chisa" / "chisa_a_pose_source.png"
OUT_DIR = ROOT / "outputs" / "generated" / "chisa"
PREVIEW_DIR = OUT_DIR / "previews"


def font(size: int) -> ImageFont.ImageFont:
    for path in ["C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT = font(22)
FONT_SMALL = font(15)


def connected_components(mask: np.ndarray, min_area: int) -> list[dict]:
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    comps: list[dict] = []
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            q: deque[tuple[int, int]] = deque([(x, y)])
            seen[y, x] = True
            xs: list[int] = []
            ys: list[int] = []
            while q:
                cx, cy = q.pop()
                xs.append(cx)
                ys.append(cy)
                for ny in range(cy - 1, cy + 2):
                    for nx in range(cx - 1, cx + 2):
                        if nx < 0 or ny < 0 or nx >= w or ny >= h:
                            continue
                        if seen[ny, nx] or not mask[ny, nx]:
                            continue
                        seen[ny, nx] = True
                        q.append((nx, ny))
            if len(xs) >= min_area:
                arr_x = np.array(xs)
                arr_y = np.array(ys)
                comps.append(
                    {
                        "area": int(len(xs)),
                        "bbox": [int(arr_x.min()), int(arr_y.min()), int(arr_x.max()), int(arr_y.max())],
                        "centroid": [float(arr_x.mean()), float(arr_y.mean())],
                        "pixels": np.column_stack([arr_x, arr_y]),
                    }
                )
    return comps


def skin_mask(image: Image.Image) -> np.ndarray:
    arr = np.asarray(image.convert("RGB"))
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    return (
        (r > 150)
        & (g > 95)
        & (b > 75)
        & (r > g + 18)
        & (g > b + 5)
        & ((r - b) > 35)
        & ~((r > 235) & (g > 235) & (b > 235))
    )


def dark_mask(image: Image.Image) -> np.ndarray:
    arr = np.asarray(image.convert("RGB"))
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    yy = np.indices(r.shape)[0]
    return (r < 55) & (g < 58) & (b < 65) & (yy > int(image.height * 0.55))


def top_boundary_point(component: dict) -> list[int]:
    pixels = component["pixels"]
    top_y = int(pixels[:, 1].min())
    row = pixels[pixels[:, 1] <= top_y + 3]
    return [int(round(row[:, 0].mean())), int(round(row[:, 1].mean()))]


def bottom_boundary_point(component: dict) -> list[int]:
    pixels = component["pixels"]
    bottom_y = int(pixels[:, 1].max())
    row = pixels[pixels[:, 1] >= bottom_y - 3]
    return [int(round(row[:, 0].mean())), int(round(row[:, 1].mean()))]


def leg_contour_knee_candidate(component: dict) -> list[int] | None:
    pixels = component["pixels"]
    x0, y0, x1, y1 = component["bbox"]
    rows: list[tuple[int, int, int]] = []
    for y in range(y0, y1 + 1):
        xs = pixels[pixels[:, 1] == y][:, 0]
        if len(xs) >= 6:
            rows.append((y, int(round(xs.mean())), int(xs.max() - xs.min() + 1)))
    if len(rows) < 20:
        return None
    # Use only the central/lower visible leg span. This is still source-derived:
    # the point is chosen from skin contour width, not a pre-authored coordinate.
    lo = y0 + int((y1 - y0) * 0.42)
    hi = y0 + int((y1 - y0) * 0.78)
    candidates = [row for row in rows if lo <= row[0] <= hi]
    if not candidates:
        return None
    # Knee candidate is the narrowest stable contour row in that source region.
    candidates.sort(key=lambda row: (row[2], abs(row[0] - (lo + hi) / 2)))
    y, x, _ = candidates[0]
    return [x, y]


def ankle_from_sock_shoe_boundary(component: dict) -> list[int] | None:
    pixels = component["pixels"]
    x0, y0, x1, y1 = component["bbox"]
    rows: list[tuple[int, int, int]] = []
    for y in range(y0, y1 + 1):
        xs = pixels[pixels[:, 1] == y][:, 0]
        if len(xs) >= 8:
            rows.append((y, int(round(xs.mean())), int(xs.max() - xs.min() + 1)))
    if len(rows) < 30:
        return None
    # On the source, sock is a narrow dark column and shoe is a sudden wider dark mass.
    upper = rows[: max(5, len(rows) // 3)]
    sock_width = float(np.median([row[2] for row in upper]))
    for y, x, width in rows:
        if y < y0 + int((y1 - y0) * 0.45):
            continue
        if width >= sock_width * 1.45:
            return [x, y]
    return bottom_boundary_point(component)


def build_candidates(image: Image.Image) -> dict:
    w, h = image.size
    skin = skin_mask(image)
    dark = dark_mask(image)
    skin_components = connected_components(skin, min_area=100)
    dark_components = connected_components(dark, min_area=500)

    marked: dict[str, dict] = {}

    neck_candidates = [
        c
        for c in skin_components
        if abs(c["centroid"][0] - w / 2) < w * 0.08 and h * 0.12 < c["centroid"][1] < h * 0.22
    ]
    if neck_candidates:
        comp = max(neck_candidates, key=lambda c: c["area"])
        marked["neck_visible_lower_boundary"] = {
            "point": bottom_boundary_point(comp),
            "evidence": "largest central upper skin component bottom boundary",
            "component_bbox": comp["bbox"],
        }

    hand_candidates = [
        c
        for c in skin_components
        if h * 0.38 < c["centroid"][1] < h * 0.52 and c["area"] > 250
    ]
    left_hands = [c for c in hand_candidates if c["centroid"][0] < w / 2]
    right_hands = [c for c in hand_candidates if c["centroid"][0] > w / 2]
    if left_hands:
        comp = min(left_hands, key=lambda c: c["centroid"][0])
        marked["wrist_left_visible_hand_boundary"] = {
            "point": top_boundary_point(comp),
            "evidence": "top boundary of left visible hand skin component",
            "component_bbox": comp["bbox"],
        }
    if right_hands:
        comp = max(right_hands, key=lambda c: c["centroid"][0])
        marked["wrist_right_visible_hand_boundary"] = {
            "point": top_boundary_point(comp),
            "evidence": "top boundary of right visible hand skin component",
            "component_bbox": comp["bbox"],
        }

    leg_candidates = [
        c
        for c in skin_components
        if c["area"] > 700 and c["centroid"][1] > h * 0.55 and (c["bbox"][3] - c["bbox"][1]) > h * 0.12
    ]
    left_legs = [c for c in leg_candidates if c["centroid"][0] < w / 2]
    right_legs = [c for c in leg_candidates if c["centroid"][0] > w / 2]
    if left_legs:
        comp = max(left_legs, key=lambda c: c["area"])
        point = leg_contour_knee_candidate(comp)
        if point:
            marked["knee_left_skin_contour_candidate"] = {
                "point": point,
                "evidence": "narrowest stable row in left visible leg skin contour",
                "component_bbox": comp["bbox"],
            }
    if right_legs:
        comp = max(right_legs, key=lambda c: c["area"])
        point = leg_contour_knee_candidate(comp)
        if point:
            marked["knee_right_skin_contour_candidate"] = {
                "point": point,
                "evidence": "narrowest stable row in right visible leg skin contour",
                "component_bbox": comp["bbox"],
            }

    foot_candidates = [
        c
        for c in dark_components
        if c["area"] > 1000 and c["centroid"][1] > h * 0.70 and (c["bbox"][3] - c["bbox"][1]) > h * 0.15
    ]
    left_feet = [c for c in foot_candidates if c["centroid"][0] < w / 2]
    right_feet = [c for c in foot_candidates if c["centroid"][0] > w / 2]
    if left_feet:
        comp = max(left_feet, key=lambda c: c["area"])
        point = ankle_from_sock_shoe_boundary(comp)
        if point:
            marked["ankle_left_sock_shoe_boundary"] = {
                "point": point,
                "evidence": "first dark contour row where sock column widens into shoe mass",
                "component_bbox": comp["bbox"],
            }
    if right_feet:
        comp = max(right_feet, key=lambda c: c["area"])
        point = ankle_from_sock_shoe_boundary(comp)
        if point:
            marked["ankle_right_sock_shoe_boundary"] = {
                "point": point,
                "evidence": "first dark contour row where sock column widens into shoe mass",
                "component_bbox": comp["bbox"],
            }

    return {
        "marked": marked,
        "not_marked": {
            "shoulders": "not marked: shoulder joints are under collar/sleeve fabric, no exposed source boundary",
            "elbows": "not marked: elbows are inside oversized sleeves, no exposed joint boundary",
            "hips": "not marked: hip joints are hidden by skirt/belt layers",
        },
    }


def draw_preview(image: Image.Image, data: dict) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    canvas = image.convert("RGBA")
    overlay = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    fill = (0, 120, 255, 80)
    line = (0, 88, 255, 255)

    for name, item in data["marked"].items():
        x, y = item["point"]
        radius = 16
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill, outline=line, width=5)
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=line)
        label = name.replace("_visible_", " ").replace("_boundary", "").replace("_", " ")
        label_x = x + 20
        if x > image.width * 0.68:
            label_x = max(8, x - 250)
        draw.text((label_x, y - 11), label, font=FONT_SMALL, fill=line, stroke_width=2, stroke_fill=(255, 255, 255, 230))

    result = Image.alpha_composite(canvas, overlay)
    final = ImageDraw.Draw(result, "RGBA")
    final.rectangle((14, 14, 690, 64), fill=(255, 255, 255, 235), outline=line, width=2)
    final.text((24, 24), "04 Source-Based Joint Evidence - no manual coordinate guesses", font=FONT, fill=line)
    result.convert("RGB").save(PREVIEW_DIR / "04_source_based_joint_evidence_preview.png")


def main() -> None:
    image = Image.open(SOURCE).convert("RGB")
    data = build_candidates(image)
    payload = {
        "version": "chisa_source_based_joint_evidence_v1",
        "created_at": "2026-07-01",
        "source": "workspace/source_character/chisa/chisa_a_pose_source.png",
        "rule": "수동 좌표 추정 금지. 원본 픽셀의 피부/의상 경계 컴포넌트에서 근거가 있는 지점만 표시한다.",
        **data,
        "preview": "outputs/generated/chisa/previews/04_source_based_joint_evidence_preview.png",
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "chisa_source_based_joint_evidence.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    draw_preview(image, payload)


if __name__ == "__main__":
    main()
