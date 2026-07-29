from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


@dataclass(frozen=True)
class FaceRigLayer:
    name: str
    image: Image.Image
    role: str
    source_layer: str
    default_opacity: float = 1.0
    clipping_layer: str | None = None


def alpha_bbox(image: Image.Image) -> list[int]:
    bbox = image.getchannel("A").getbbox()
    if not bbox:
        return [0, 0, 0, 0]
    return [int(value) for value in bbox]


def median_color(
    rgba: np.ndarray,
    mask: np.ndarray,
    fallback: tuple[int, int, int],
) -> tuple[int, int, int]:
    valid = mask & (rgba[:, :, 3] > 8)
    if not np.any(valid):
        return fallback
    return tuple(int(value) for value in np.median(rgba[:, :, :3][valid], axis=0))


def masked_crop(rgba: np.ndarray, mask: np.ndarray) -> Image.Image:
    out = np.zeros_like(rgba)
    out[:, :, :3] = rgba[:, :, :3]
    out[:, :, 3] = np.where(mask, rgba[:, :, 3], 0).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def full_canvas(crop: Image.Image, bbox: list[int], canvas: tuple[int, int]) -> Image.Image:
    image = Image.new("RGBA", canvas, (0, 0, 0, 0))
    image.alpha_composite(crop, (bbox[0], bbox[1]))
    return image


def antialiased_layer(
    canvas: tuple[int, int],
    bbox: list[int],
    draw_fn,
    scale: int = 4,
) -> Image.Image:
    width = max(1, bbox[2] - bbox[0])
    height = max(1, bbox[3] - bbox[1])
    local = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(local), width * scale, height * scale, scale)
    local = local.resize((width, height), Image.Resampling.LANCZOS)
    return full_canvas(local, bbox, canvas)


def _eye_opening_mask(alpha: np.ndarray) -> np.ndarray:
    height, width = alpha.shape
    source = Image.fromarray(np.where(alpha, 255, 0).astype(np.uint8), "L")
    source = source.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))

    ellipse = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(ellipse)
    top = max(0, round(height * 0.12))
    bottom = max(top + 1, round(height * 0.96))
    draw.ellipse((1, top, max(2, width - 2), bottom), fill=255)
    return (np.array(source) > 8) & (np.array(ellipse) > 8)


def _largest_connected_component(mask: np.ndarray) -> np.ndarray:
    height, width = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    largest: list[tuple[int, int]] = []
    for start_y in range(height):
        for start_x in range(width):
            if not mask[start_y, start_x] or visited[start_y, start_x]:
                continue
            component: list[tuple[int, int]] = []
            stack = [(start_y, start_x)]
            visited[start_y, start_x] = True
            while stack:
                y, x = stack.pop()
                component.append((y, x))
                for ny in range(max(0, y - 1), min(height, y + 2)):
                    for nx in range(max(0, x - 1), min(width, x + 2)):
                        if not visited[ny, nx] and mask[ny, nx]:
                            visited[ny, nx] = True
                            stack.append((ny, nx))
            if len(component) > len(largest):
                largest = component

    result = np.zeros_like(mask, dtype=bool)
    for y, x in largest:
        result[y, x] = True
    return result


def build_eye_parts(
    source: Image.Image,
    side: str,
    canvas: tuple[int, int],
    rig_box: list[int],
    closed_source: Image.Image | None = None,
    smile_source: Image.Image | None = None,
) -> list[FaceRigLayer]:
    source_layer = f"face_eye_{side}"
    bbox = alpha_bbox(source)
    if bbox == [0, 0, 0, 0]:
        raise ValueError(f"{source_layer} has no visible pixels")

    crop = source.crop(tuple(bbox)).convert("RGBA")
    rgba = np.array(crop)
    rgb = rgba[:, :, :3].astype(np.int16)
    alpha = rgba[:, :, 3] > 8
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    saturation = rgb.max(axis=2) - rgb.min(axis=2)
    height, width = alpha.shape

    yy, xx = np.mgrid[0:height, 0:width]
    red_signal = alpha & (rgb[:, :, 0] > rgb[:, :, 1] + 12) & (rgb[:, :, 0] > rgb[:, :, 2] + 4)
    if np.any(red_signal):
        weight = np.maximum(1, rgb[:, :, 0] - rgb[:, :, 1]) * red_signal
        center_x = float((xx * weight).sum() / max(1, weight.sum()))
        center_y = float((yy * weight).sum() / max(1, weight.sum()))
    else:
        center_x = (width - 1) / 2
        center_y = height * 0.58

    radius_x = max(3.0, width * 0.16)
    radius_y = max(3.0, height * 0.48)
    iris_region = (((xx - center_x) / radius_x) ** 2 + ((yy - center_y) / radius_y) ** 2) <= 1.0
    highlight_mask = alpha & iris_region & (lum > 185) & (saturation < 105)
    pupil_mask = alpha & iris_region & (lum < 72) & (np.abs(xx - center_x) <= radius_x * 0.62)
    pupil_mask = _largest_connected_component(pupil_mask)
    iris_mask = (
        alpha
        & iris_region
        & ~highlight_mask
        & ~pupil_mask
        & ((saturation > 28) | (rgb[:, :, 0] > rgb[:, :, 1] + 8))
        & (lum < 220)
    )
    iris_mask = _largest_connected_component(iris_mask)

    dark_line = alpha & (lum < 112) & ~pupil_mask
    upper_lash_mask = dark_line & (yy <= center_y + max(1, height * 0.06))
    lower_lash_mask = dark_line & ~upper_lash_mask
    detail_mask = highlight_mask | pupil_mask | iris_mask | upper_lash_mask | lower_lash_mask
    shadow_mask = alpha & ~detail_mask

    opening_mask = _eye_opening_mask(alpha)
    sclera_color = median_color(rgba, shadow_mask & (lum > 145), (246, 226, 232))
    sclera_rgba = np.zeros_like(rgba)
    sclera_rgba[:, :, :3] = sclera_color
    sclera_rgba[:, :, 3] = np.where(opening_mask, 255, 0).astype(np.uint8)

    prefix = f"face_eye_{side}"
    sclera_name = f"{prefix}_sclera"
    dark_color = median_color(rgba, upper_lash_mask | lower_lash_mask, (42, 18, 28))

    def closed_lid(draw: ImageDraw.ImageDraw, w: int, h: int, scale: int) -> None:
        line_width = max(scale, round(h * 0.07))
        draw.arc(
            (round(w * 0.06), round(-h * 0.18), round(w * 0.94), round(h * 1.12)),
            18,
            162,
            fill=(*dark_color, 245),
            width=line_width,
        )

    eyelid_image = closed_source.copy() if closed_source is not None else antialiased_layer(canvas, rig_box, closed_lid)
    smile_image = smile_source.copy() if smile_source is not None else eyelid_image.copy()

    return [
        FaceRigLayer(
            name=sclera_name,
            image=full_canvas(Image.fromarray(sclera_rgba, "RGBA"), bbox, canvas),
            role="eye clipping mask and white base",
            source_layer=source_layer,
        ),
        FaceRigLayer(
            name=f"{prefix}_shadow",
            image=full_canvas(masked_crop(rgba, shadow_mask), bbox, canvas),
            role="eye white shading and source-color residual",
            source_layer=source_layer,
            clipping_layer=sclera_name,
        ),
        FaceRigLayer(
            name=f"{prefix}_iris",
            image=full_canvas(masked_crop(rgba, iris_mask), bbox, canvas),
            role="independent iris texture",
            source_layer=source_layer,
            clipping_layer=sclera_name,
        ),
        FaceRigLayer(
            name=f"{prefix}_pupil",
            image=full_canvas(masked_crop(rgba, pupil_mask), bbox, canvas),
            role="independent pupil",
            source_layer=source_layer,
            clipping_layer=sclera_name,
        ),
        FaceRigLayer(
            name=f"{prefix}_highlight",
            image=full_canvas(masked_crop(rgba, highlight_mask), bbox, canvas),
            role="independent eye highlight",
            source_layer=source_layer,
            clipping_layer=sclera_name,
        ),
        FaceRigLayer(
            name=f"{prefix}_lower_lash",
            image=full_canvas(masked_crop(rgba, lower_lash_mask), bbox, canvas),
            role="lower eyelash contour",
            source_layer=source_layer,
        ),
        FaceRigLayer(
            name=f"{prefix}_upper_lash",
            image=full_canvas(masked_crop(rgba, upper_lash_mask), bbox, canvas),
            role="upper eyelash contour",
            source_layer=source_layer,
        ),
        FaceRigLayer(
            name=f"{prefix}_eyelid",
            image=eyelid_image,
            role="closed eyelid line",
            source_layer=source_layer,
            default_opacity=0.0,
        ),
        FaceRigLayer(
            name=f"{prefix}_smile",
            image=smile_image,
            role="dedicated smiling eye artwork",
            source_layer=source_layer,
            default_opacity=0.0,
        ),
    ]


def build_mouth_parts(
    source: Image.Image,
    canvas: tuple[int, int],
    closed_box: list[int],
    open_box: list[int],
    open_source: Image.Image | None = None,
) -> list[FaceRigLayer]:
    bbox = alpha_bbox(source)
    if bbox == [0, 0, 0, 0]:
        raise ValueError("face_mouth has no visible pixels")

    crop = source.crop(tuple(bbox)).convert("RGBA")
    rgba = np.array(crop)
    alpha = rgba[:, :, 3] > 8
    height, width = alpha.shape
    yy, xx = np.mgrid[0:height, 0:width]
    corner_width = max(1, round(width * 0.18))
    corner_left = alpha & (xx < corner_width)
    corner_right = alpha & (xx >= width - corner_width)
    center_mask = alpha & ~corner_left & ~corner_right
    upper_lip = center_mask & (yy <= (height - 1) / 2)
    lower_lip = center_mask & ~upper_lip
    lip_color = median_color(rgba, alpha, (104, 43, 50))
    if max(lip_color) - min(lip_color) < 24:
        lip_color = (118, 47, 60)
    cavity_color = (58, 16, 29)

    def cavity(draw: ImageDraw.ImageDraw, w: int, h: int, scale: int) -> None:
        draw.ellipse(
            (round(w * 0.05), round(h * 0.06), round(w * 0.95), round(h * 0.96)),
            fill=(*cavity_color, 255),
        )

    def teeth(draw: ImageDraw.ImageDraw, w: int, h: int, scale: int) -> None:
        draw.rounded_rectangle(
            (round(w * 0.18), round(h * 0.14), round(w * 0.82), round(h * 0.48)),
            radius=max(scale, round(h * 0.1)),
            fill=(255, 242, 239, 250),
        )

    def tongue(draw: ImageDraw.ImageDraw, w: int, h: int, scale: int) -> None:
        draw.ellipse(
            (round(w * 0.19), round(h * 0.55), round(w * 0.81), round(h * 1.08)),
            fill=(181, 60, 82, 245),
        )
        draw.arc(
            (round(w * 0.28), round(h * 0.58), round(w * 0.72), round(h * 1.0)),
            190,
            350,
            fill=(117, 42, 58, 180),
            width=max(scale, round(h * 0.035)),
        )

    if open_source is not None:
        generated_bbox = alpha_bbox(open_source)
        if generated_bbox == [0, 0, 0, 0]:
            raise ValueError("Generated mouth_A source has no visible pixels")
        generated_crop = open_source.crop(tuple(generated_bbox)).convert("RGBA")
        generated_rgba = np.array(generated_crop)
        generated_rgb = generated_rgba[:, :, :3].astype(np.int16)
        generated_alpha = generated_rgba[:, :, 3] > 8
        generated_lum = 0.299 * generated_rgb[:, :, 0] + 0.587 * generated_rgb[:, :, 1] + 0.114 * generated_rgb[:, :, 2]
        generated_sat = generated_rgb.max(axis=2) - generated_rgb.min(axis=2)
        generated_h, _ = generated_alpha.shape
        generated_yy = np.arange(generated_h)[:, None]
        teeth_mask = generated_alpha & (generated_lum > 186) & (generated_sat < 72) & (generated_yy < generated_h * 0.64)
        tongue_mask = (
            generated_alpha
            & ~teeth_mask
            & (generated_yy > generated_h * 0.42)
            & (generated_rgb[:, :, 0] > generated_rgb[:, :, 1] + 22)
            & (generated_lum > 55)
        )
        dark_mask = generated_alpha & ~teeth_mask & ~tongue_mask & (generated_lum < 115)
        generated_cavity_color = median_color(generated_rgba, dark_mask, cavity_color)
        cavity_rgba = np.zeros_like(generated_rgba)
        cavity_rgba[:, :, :3] = generated_cavity_color
        cavity_rgba[:, :, 3] = np.where(generated_alpha, generated_rgba[:, :, 3], 0).astype(np.uint8)
        cavity_image = full_canvas(Image.fromarray(cavity_rgba, "RGBA"), generated_bbox, canvas)
        teeth_image = full_canvas(masked_crop(generated_rgba, teeth_mask), generated_bbox, canvas)
        tongue_image = full_canvas(masked_crop(generated_rgba, tongue_mask), generated_bbox, canvas)
    else:
        cavity_image = antialiased_layer(canvas, open_box, cavity)
        teeth_image = antialiased_layer(canvas, open_box, teeth)
        tongue_image = antialiased_layer(canvas, open_box, tongue)

    return [
        FaceRigLayer(
            name="face_mouth_cavity",
            image=cavity_image,
            role="mouth interior and clipping mask",
            source_layer="face_mouth",
            default_opacity=0.0,
        ),
        FaceRigLayer(
            name="face_mouth_teeth",
            image=teeth_image,
            role="upper teeth clipped by mouth cavity",
            source_layer="face_mouth",
            default_opacity=0.0,
            clipping_layer="face_mouth_cavity",
        ),
        FaceRigLayer(
            name="face_mouth_tongue",
            image=tongue_image,
            role="tongue clipped by mouth cavity",
            source_layer="face_mouth",
            default_opacity=0.0,
            clipping_layer="face_mouth_cavity",
        ),
        FaceRigLayer(
            name="face_mouth_upper_lip",
            image=full_canvas(masked_crop(rgba, upper_lip), bbox, canvas),
            role="upper lip line",
            source_layer="face_mouth",
        ),
        FaceRigLayer(
            name="face_mouth_lower_lip",
            image=full_canvas(masked_crop(rgba, lower_lip), bbox, canvas),
            role="lower lip line",
            source_layer="face_mouth",
        ),
        FaceRigLayer(
            name="face_mouth_corner_left",
            image=full_canvas(masked_crop(rgba, corner_left), bbox, canvas),
            role="viewer-left mouth corner",
            source_layer="face_mouth",
        ),
        FaceRigLayer(
            name="face_mouth_corner_right",
            image=full_canvas(masked_crop(rgba, corner_right), bbox, canvas),
            role="viewer-right mouth corner",
            source_layer="face_mouth",
        ),
    ]


def build_detailed_face_layers(
    source_layers: dict[str, Image.Image],
    canvas: tuple[int, int],
    rig_boxes: dict[str, list[int]],
    closed_eye_sources: dict[str, Image.Image] | None = None,
    smile_eye_sources: dict[str, Image.Image] | None = None,
    mouth_open_source: Image.Image | None = None,
    viseme_sources: dict[str, Image.Image] | None = None,
) -> list[FaceRigLayer]:
    layers = []
    for side in ("viewer_left", "viewer_right"):
        source_name = f"face_eye_{side}"
        layers.extend(
            build_eye_parts(
                source_layers[source_name],
                side,
                canvas,
                rig_boxes[f"eye_{side}"],
                (closed_eye_sources or {}).get(side),
                (smile_eye_sources or {}).get(side),
            )
        )
    layers.extend(
        build_mouth_parts(
            source_layers["face_mouth"],
            canvas,
            rig_boxes["mouth_closed"],
            rig_boxes["mouth_open"],
            mouth_open_source,
        )
    )
    for parameter_id, image in (viseme_sources or {}).items():
        suffix = parameter_id.removeprefix("ParamMouth").lower()
        layers.append(
            FaceRigLayer(
                name=f"face_mouth_viseme_{suffix}",
                image=image.copy(),
                role=f"dedicated {suffix.upper()} viseme artwork",
                source_layer="face_mouth",
                default_opacity=0.0,
            )
        )
    names = [layer.name for layer in layers]
    if len(names) != len(set(names)):
        raise ValueError("Detailed face layer names must be unique")
    return layers


def _load_font(size: int) -> ImageFont.ImageFont:
    for font_path in (
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ):
        if font_path.exists():
            return ImageFont.truetype(str(font_path), size)
    return ImageFont.load_default()


def save_contact_sheet(layers: list[FaceRigLayer], path: Path) -> None:
    columns = 4
    tile_width = 280
    tile_height = 150
    rows = (len(layers) + columns - 1) // columns
    sheet = Image.new("RGBA", (columns * tile_width, rows * tile_height), (25, 27, 30, 255))
    draw = ImageDraw.Draw(sheet)
    font = _load_font(15)
    small_font = _load_font(12)

    for index, layer in enumerate(layers):
        x = (index % columns) * tile_width
        y = (index // columns) * tile_height
        draw.rectangle((x + 6, y + 6, x + tile_width - 6, y + tile_height - 6), fill=(36, 39, 44, 255), outline=(74, 80, 88, 255))
        bbox = alpha_bbox(layer.image)
        if bbox != [0, 0, 0, 0]:
            crop = layer.image.crop(tuple(bbox))
            max_w = tile_width - 28
            max_h = 86
            scale = min(max_w / max(1, crop.width), max_h / max(1, crop.height))
            display = crop.resize(
                (max(1, round(crop.width * scale)), max(1, round(crop.height * scale))),
                Image.Resampling.NEAREST if scale > 5 else Image.Resampling.LANCZOS,
            )
            px = x + (tile_width - display.width) // 2
            py = y + 16 + (max_h - display.height) // 2
            sheet.alpha_composite(display, (px, py))
        draw.text((x + 12, y + 108), layer.name, fill=(242, 244, 246, 255), font=font)
        state = "neutral" if layer.default_opacity > 0 else "hidden at neutral"
        draw.text((x + 12, y + 130), state, fill=(170, 181, 192, 255), font=small_font)

    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
