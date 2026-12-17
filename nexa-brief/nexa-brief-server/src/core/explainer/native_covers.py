"""Native editorial cover renderer; pure Pillow, no video capture."""

import argparse
import io
import json
import math
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from src.core.explainer.publishing.store import load_package


@dataclass(frozen=True)
class CoverTheme:
    background: str
    ink: str
    accent: str
    font: str


THEMES = {
    'vida': CoverTheme('#f8dfaf', '#312239', '#d6573a', 'fredoka-normal-700.ttf'),
    'silhouette': CoverTheme('#e4e2d6', '#111013', '#b22629', 'oswald-normal-700.ttf'),
    'sovereign': CoverTheme('#242521', '#f3dfb1', '#bd531e', 'oswald-normal-700.ttf'),
}


def line_wrap(text, font, width):
    lines = []
    for part in text.splitlines():
        words = part.split()
        if not words:
            continue
        line = words[0]
        for word in words[1:]:
            candidate = f'{line} {word}'
            if font.getlength(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


def title_block(draw, text, theme, font_path, region):
    x, y, width, height = region
    low, high, best = 22, 156, None
    while low <= high:
        size = (low + high) // 2
        font = ImageFont.truetype(str(font_path), size)
        lines = line_wrap(text, font, width)
        step = int(size * 1.16)
        if lines and max(font.getlength(line) for line in lines) <= width and step * len(lines) <= height:
            best = (font, lines, step)
            low = size + 1
        else:
            high = size - 1
    if best is None:
        raise ValueError('El título no cabe en la región de composición')
    font, lines, step = best
    for index, line in enumerate(lines):
        draw.text((x, y + step * index), line, font=font, fill=theme.ink, anchor='lt')


def photo(folder, name):
    home = (folder / 'assets/media').resolve()
    source = home / name
    if source.parent != home or source.is_symlink() or not source.is_file():
        raise ValueError(f'Falta el medio editorial registrado: {name}')
    with Image.open(source) as image:
        return ImageOps.exif_transpose(image).convert('RGB')


def cover(folder, fonts, theme, text, label, filename, version, portrait):
    size = (1080, 1920) if portrait else (1280, 720)
    width, height = size
    image = Image.new('RGB', size, theme.background)
    draw = ImageDraw.Draw(image)
    if portrait:
        photo_box = (84, 972, 996, 1484) if version == 'B' else (84, 958, 996, 1484)
        text_region = (100, 644, 872, 300) if filename else (100, 668, 872, 532)
        cap = (100, 554)
        line = (100, 1090 if not filename else 605, 292, 1110 if not filename else 625)
    else:
        photo_box = (565, 92, 1228, 628) if version == 'B' else (590, 56, 1228, 664)
        text_region = (74, 217, 438 if filename else 1120, 365)
        cap = (74, 124)
        line = (74, 174, 226, 186)
    if filename:
        left, top, right, bottom = photo_box
        original = photo(folder, filename)
        if theme == THEMES['silhouette'] and filename == 'portada-fotograma.jpg' and original.size == (1280, 720):
            original = original.crop((0, 92, 1280, 628))
        inset = ImageOps.fit(original, (right-left, bottom-top), centering=(0.5, 0.40))
        draw.rectangle((left-5, top-5, right+5, bottom+5), fill=theme.ink)
        image.paste(inset, (left, top))
    else:
        offset = 155 if portrait else 70
        draw.arc((width * .48, height * .19, width + offset, height * .85), 274, 75, fill=theme.accent, width=20)
        draw.arc((width * .57, height * .26, width + offset, height * .78), 269, 74, fill=theme.accent, width=5)
    font_path = fonts / theme.font
    label_font = ImageFont.truetype(str(fonts / 'oswald-normal-700.ttf'), 29 if portrait else 28)
    draw.text(cap, label, font=label_font, fill=theme.ink, anchor='lt')
    if not portrait or filename:
        draw.rectangle(line, fill=theme.accent)
    title_block(draw, text, theme, font_path, text_region)
    return image


def render(folder, destination, fonts, design):
    package = load_package(folder)
    if package is None or not package.preserve_opening:
        raise ValueError('Se requiere un paquete editorial que conserve la apertura nativa')
    thumb = package.thumbnail
    if thumb.tabloid is None or not thumb.with_image.image:
        raise ValueError('No hay tres propuestas con fuentes suficientes')
    label = thumb.kicker
    if folder.name == 'promo-silhouette-campana':
        label = 'FICCIÓN · ' + label
    variants = {
        'A': ('\n'.join(thumb.text_only.lines), None),
        'B': (thumb.with_image.text, thumb.with_image.image),
        'C': (thumb.tabloid.text or thumb.text_only.text, thumb.tabloid.image or thumb.with_image.image),
    }
    for version, (title, filename) in variants.items():
        for orientation in ('16x9', '9x16'):
            image = cover(folder, fonts, THEMES[design], title, label, filename, version, orientation == '9x16')
            stem = f'{folder.name}-{version}-{orientation}'
            image.save(destination / f'{stem}.jpg', 'JPEG', quality=92, optimize=True)
            image.save(destination / f'{stem}.webp', 'WEBP', quality=84, method=5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('fonts', type=Path)
    parser.add_argument('theme', choices=THEMES)
    options = parser.parse_args()
    render(options.folder, options.destination, options.fonts, options.theme)


def theme_for(video):
    design = video.design
    return {'sovereign-reel': 'sovereign', 'promo-silhouette': 'silhouette',
            'vida-en-escena': 'vida'}.get(design)


def native_specs(video, package):
    theme = theme_for(video)
    if not theme or not package.preserve_opening:
        return {}
    thumb = package.thumbnail
    label = thumb.kicker
    if video.video_id == 'promo-silhouette-campana':
        label = 'FICCIÓN · ' + label
    variants = {'A': ('\n'.join(thumb.text_only.lines), None),
                'B': (thumb.with_image.text, thumb.with_image.image)}
    if thumb.tabloid:
        variants['C'] = (thumb.tabloid.text or thumb.text_only.text,
                         thumb.tabloid.image or thumb.with_image.image)
    result = {}
    for option, (title, filename) in variants.items():
        if option != 'A' and not filename:
            continue
        if filename:
            source = video.path / 'assets/media' / filename
            if Path(filename).name != filename or source.is_symlink() or not source.is_file():
                continue
        result[option] = {'component': 'native-cover', 'params': {
            'theme': theme, 'text': title, 'label': label, 'image': filename, 'option': option}}
    return result


def render_one(video, spec, destination, orientation):
    from src.core.explainer.catalog import TEMPLATES_DIR
    if orientation not in ('16x9', '9x16'):
        raise ValueError('Orientación inválida')
    fonts = TEMPLATES_DIR / 'nodemotion/assets/fonts'
    p = spec['params']
    image = cover(video.path, fonts, THEMES[p['theme']], p['text'], p['label'],
                  p['image'], p['option'], orientation == '9x16')
    image.save(destination, 'JPEG', quality=92, optimize=True)
    image.save(destination.with_suffix('.webp'), 'WEBP', quality=84, method=5)


def _fit_cover_text(text, fonts, box, max_size, max_lines, *, typeface="Inter-900.ttf"):
    _, _, width, height = box
    chinese = bool(re.search(r"[\u3400-\u9fff]", text))
    font_path = fonts / ("Nexa-CJK-SC-700.woff2" if chinese else typeface)
    if not font_path.is_file():
        font_path = fonts / typeface
    low, high, best = 14, max_size, None
    while low <= high:
        size = (low + high) // 2
        font = ImageFont.truetype(str(font_path), size)
        if chinese:
            # Chinese headlines can wrap without spaces. Keep manual line breaks.
            lines = []
            for part in text.splitlines():
                line = ""
                for char in part.strip():
                    if line and font.getlength(line + char) > width:
                        lines.append(line.rstrip())
                        line = ""
                    line += char
                if line:
                    lines.append(line.rstrip())
        else:
            lines = line_wrap(text, font, width)
        step = round(size * 1.09)
        if lines and len(lines) <= max_lines and step * len(lines) <= height and all(
            font.getlength(line) <= width for line in lines
        ):
            best = font, lines, step
            low = size + 1
        else:
            high = size - 1
    if best is None:
        raise ValueError("El texto no cabe en la miniatura")
    return best


def _draw_cover_text(draw, text, fonts, box, max_size, max_lines, ink, *,
                     accent="", accent_ink="", centered=False, typeface="Inter-900.ttf",
                     stroke_width=0):
    font, lines, step = _fit_cover_text(text, fonts, box, max_size, max_lines, typeface=typeface)
    left, top, width, height = box
    y = top + (height - len(lines) * step) // 2 + round(font.size * 0.83)
    stroke = {"stroke_width": stroke_width, "stroke_fill": "#111318"} if stroke_width else {}
    for line in lines:
        x = left + (width - font.getlength(line)) / 2 if centered else left
        before, highlighted, after = line.partition(accent) if accent else (line, "", "")
        draw.text((x, y), before, font=font, fill=ink, anchor="ls", **stroke)
        if highlighted:
            x += font.getlength(before)
            draw.text((x, y), highlighted, font=font, fill=accent_ink, anchor="ls", **stroke)
            draw.text((x + font.getlength(highlighted), y), after, font=font, fill=ink, anchor="ls", **stroke)
        y += step


@lru_cache(maxsize=4)
def _atlas_world(path, stamp):
    """Decode the existing Natural Earth topology into country outlines."""
    source = path.read_text(encoding="utf-8")
    topology = json.loads(source[source.index("={") + 1:].strip().removesuffix(";"))
    scale = topology["transform"]["scale"]
    translate = topology["transform"]["translate"]
    arcs = []
    for arc in topology["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x += dx
            y += dy
            lon, lat = x * scale[0] + translate[0], y * scale[1] + translate[1]
            points.append((round((lon + 180) * 1280 / 360), round((90 - lat) * 720 / 180)))
        arcs.append(points)
    countries = []
    for country in topology["objects"]["countries"]["geometries"]:
        polygons = [country["arcs"]] if country["type"] == "Polygon" else country["arcs"]
        for polygon in polygons:
            if not polygon:
                continue
            points = []
            for index in polygon[0]:
                segment = arcs[index] if index >= 0 else reversed(arcs[~index])
                points.extend(segment)
            if len(points) > 2:
                countries.append((str(country.get("id", "")), country.get("properties", {}).get("name"), points))
    return countries


def _draw_atlas_world(image, fonts, region_id=None):
    map_path = fonts.parent / "geo/countries-110m.js"
    stat = map_path.stat()
    layer = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(layer)
    for country_id, _, points in _atlas_world(map_path, (stat.st_mtime_ns, stat.st_size)):
        selected = region_id is not None and str(region_id) == country_id
        draw.polygon(points, fill=(245, 197, 87, 175) if selected else (94, 145, 150, 85),
                     outline=(246, 219, 164, 160) if selected else (156, 196, 196, 95))
    image.paste(layer, (0, 0), layer)


# --- Atlas en Movimiento: tactical poster covers -------------------------------
# A: headline on the episode's own cartography (graticule, routes, places).
# B: full-bleed photograph with a monumental headline.
# C: engine map + photo card + tabloid headline.
# All three carry the NODE ATLAS corner and keep the duration corner free.

_TACTICAL_RED = "#d81e34"
_TACTICAL_RED_DARK = "#8e0f20"
_TACTICAL_YELLOW = "#ffd23a"
_TACTICAL_TEXT = ("statement.", "header.", "year.", "intro.", "outro.", "caption.",
                  "editorial.", "callout.", "portrait.", "legend.")


def _tactical_font(fonts, name, size):
    return ImageFont.truetype(str(fonts / name), max(8, round(size)))


def _cap_height(font):
    return -font.getbbox("H", anchor="ls")[1]


def _tactical_lines(text, font_path, width, height, max_size, max_lines, leading):
    """Largest size with balanced lines; explicit line breaks are kept."""
    probe = ImageFont.truetype(str(font_path), 100)
    cap = _cap_height(probe) / 100
    fixed = [line.split() for line in text.splitlines() if line.split()]
    words = [word for line in fixed for word in line]
    options = []
    if len(fixed) > 1:
        options.append([" ".join(line) for line in fixed])
    else:
        for count in range(1, min(max_lines, len(words)) + 1):
            best = None
            for cuts in combinations(range(1, len(words)), count - 1):
                bounds = (0, *cuts, len(words))
                lines = [" ".join(words[a:b]) for a, b in zip(bounds, bounds[1:])]
                widest = max(probe.getlength(line) for line in lines)
                if best is None or widest < best[0]:
                    best = widest, lines
            options.append(best[1])
    chosen = None
    for lines in options:
        widest = max(probe.getlength(line) for line in lines) / 100
        size = min(max_size, width / widest, height / (cap * (1 + (len(lines) - 1) * leading)))
        if chosen is None or size > chosen[0] * 1.04:
            chosen = size, lines
    size, lines = chosen
    font = ImageFont.truetype(str(font_path), max(10, int(size)))
    return font, lines, round(_cap_height(font) * leading)


def _tactical_block(canvas, font, lines, step, origin, *, ink, accent="", accent_ink="white",
                    slab=_TACTICAL_RED, stroke=0, stroke_ink="#07090b", align="left", width=0,
                    shadow=(7, 7, 0, 150), soft=(0, 10, 18, 120), rotate=0):
    """Draw headline lines on a transparent layer, with slab, shadows and optional tilt."""
    layer = Image.new("RGBA", canvas, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cap = _cap_height(font)
    x0, y = origin
    y += cap
    boxes = []
    accent_words = set(re.findall(r"[^\W_]+", accent.upper())) if accent else set()
    for line in lines:
        x = x0 + ((width - font.getlength(line)) / 2 if align == "center" else 0)
        tokens = re.split(r"(\s+)", line)
        for token in tokens:
            if not token:
                continue
            advance = font.getlength(token)
            marked = bool(set(re.findall(r"[^\W_]+", token.upper())) & accent_words)
            if marked and token.strip():
                pad_x, pad_y, skew = cap * .13, cap * .15, cap * .10
                draw.polygon([(x - pad_x + skew, y - cap - pad_y), (x + advance + pad_x + skew, y - cap - pad_y),
                              (x + advance + pad_x - skew, y + pad_y), (x - pad_x - skew, y + pad_y)], fill=slab)
            boxes.append((token, x, y, marked))
            x += advance
        y += step
    for token, x, base, marked in boxes:
        if token.strip():
            fill = accent_ink if marked else ink
            draw.text((x, base), token, font=font, fill=fill, anchor="ls",
                      stroke_width=0 if marked else stroke, stroke_fill=stroke_ink)
    if rotate:
        cx = x0 + (width or font.getlength(max(lines, key=font.getlength))) / 2
        cy = origin[1] + (step * (len(lines) - 1) + cap) / 2
        layer = layer.rotate(rotate, resample=Image.Resampling.BICUBIC, center=(cx, cy))
    result = Image.new("RGBA", canvas, (0, 0, 0, 0))
    alpha = layer.getchannel("A")
    for dx, dy, blur, opacity in (soft, shadow):
        if not opacity:
            continue
        mask = ImageChops.offset(alpha, round(dx), round(dy))
        if blur:
            mask = mask.filter(ImageFilter.GaussianBlur(blur))
        mask = mask.point(lambda value, o=opacity: value * o // 255)
        result.paste((0, 0, 0, 255), (0, 0), mask)
    result.alpha_composite(layer)
    return result


def _tactical_over(image, layer):
    image.paste(layer, (0, 0), layer)


def _tactical_grade(image, *, contrast=1.12, color=0.92, brightness=1.0):
    image = ImageEnhance.Contrast(image).enhance(contrast)
    image = ImageEnhance.Color(image).enhance(color)
    return ImageEnhance.Brightness(image).enhance(brightness) if brightness != 1 else image


@lru_cache(maxsize=4)
def _tactical_noise(size):
    """Film grain with a fixed seed: the preview and the exported JPG stay identical."""
    generator = random.Random(20261213)
    data = bytes(max(0, min(255, round(generator.gauss(128, 40)))) for _ in range(size[0] * size[1]))
    return Image.frombytes("L", size, data)


def _tactical_finish(image, *, vignette=150, grain=10):
    width, height = image.size
    if vignette:
        mask = Image.radial_gradient("L").resize((width, height), Image.Resampling.BICUBIC)
        mask = mask.point(lambda value: max(0, value - 70) * vignette // 185)
        image.paste("#000000", (0, 0), mask)
    if grain:
        noise = _tactical_noise((width // 2, height // 2)).resize((width, height))
        noise = Image.merge("RGB", (noise, noise, noise))
        image = Image.blend(image, ImageChops.overlay(image, noise), grain / 100)
    return image


def _tactical_shade(image, color, *, side="left", reach=0.62, strength=225, power=1.5, vertical=False):
    width, height = image.size
    span = height if vertical else width
    ramp = bytes(round(strength * max(0, 1 - position / (span * reach)) ** power) for position in range(span))
    if vertical:
        mask = Image.frombytes("L", (1, span), ramp).resize((width, height))
        if side == "top":
            pass
        else:
            mask = ImageOps.flip(mask)
    else:
        mask = Image.frombytes("L", (span, 1), ramp).resize((width, height))
        if side == "right":
            mask = ImageOps.mirror(mask)
    image.paste(color, (0, 0), mask)


def _torn_path(start, end, seed, roughness=5.0, shift=0.0, bow=0.0, wave=0.0):
    """Points along start->end displaced like a ripped paper edge (fixed seed, deterministic)."""
    generator = random.Random(seed)
    length = math.dist(start, end)
    nx, ny = end[1] - start[1], start[0] - end[0]
    nx, ny = nx / length, ny / length
    steps = max(8, round(length / 5))
    offset, points = 0.0, []
    for step in range(steps + 1):
        t = step / steps
        offset = offset * .62 + generator.gauss(0, roughness)
        if step % 9 == 0:
            offset += generator.gauss(0, roughness * 1.6)
        taper = min(1, t * 12, (1 - t) * 12)
        push = shift + offset * taper + (bow * math.sin(math.pi * t) + wave * math.sin(2.7 * math.pi * t + 1.1)) * taper
        points.append((start[0] + (end[0] - start[0]) * t + nx * push,
                       start[1] + (end[1] - start[1]) * t + ny * push))
    return points


def _tactical_brand(image, fonts, corner="bottom-left", style="plate"):
    """Ripped red paper in any corner; NODE in white on the red, ATLAS on a white plate."""
    width, height = image.size
    top, left = corner.startswith("top"), corner.endswith("left")
    ox, oy = (0 if left else width), (0 if top else height)
    dx, dy = (1 if left else -1), (1 if top else -1)

    def at(point):
        return ox + dx * point[0], oy + dy * point[1]

    reach_u, reach_v = 301, 190
    edge = _torn_path((reach_u, -12), (-12, reach_v), 41, 2.4, bow=30, wave=17)
    fiber = _torn_path((reach_u, -12), (-12, reach_v), 41, 2.4, shift=4.5, bow=30, wave=17)
    corner_point = (-12, -12)
    sheet = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    draw.polygon([at(p) for p in [corner_point, *fiber, corner_point]], fill=(255, 74, 90, 255))
    draw.polygon([at(p) for p in [corner_point, *edge, corner_point]], fill=(236, 20, 44, 255))
    mask = _tactical_alpha([at(p) for p in [corner_point, *fiber, corner_point]], image.size)
    grain = _tactical_noise((width // 2, height // 2)).resize(image.size)
    tinted = ImageChops.overlay(sheet.convert("RGB"), Image.merge("RGB", (grain, grain, grain)))
    sheet = Image.blend(sheet.convert("RGB"), tinted, .28).convert("RGBA")
    sheet.putalpha(mask)
    shadow = mask.filter(ImageFilter.GaussianBlur(9)).point(lambda value: value * 120 // 255)
    image.paste("#000000", (0, 0), shadow)
    image.paste(sheet, (0, 0), sheet)

    # Logo: NODE straight on the red, ATLAS in a white plate of the same width.
    big = _tactical_font(fonts, "Anton-Regular.ttf", 69)
    small = _tactical_font(fonts, "Oswald-700.ttf", 20)
    node_width = round(big.getlength("NODE"))
    cap, gap, plate_h, margin = _cap_height(big), 10, 29, 27
    block_h = cap + gap + plate_h
    x = margin if left else width - margin - node_width
    y = height - margin - block_h if not top else margin + 8
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    word, letters = "ATLAS", sum(small.getlength(char) for char in "ATLAS")
    plate_y = y + cap + gap
    if style == "black":
        # NODE and the ATLAS plate in black; ATLAS reads white inside the plate.
        ld.text((x, y + cap), "NODE", font=big, fill="#0b0b0d", anchor="ls")
        ld.rectangle((x, plate_y, x + node_width, plate_y + plate_h), fill="#0b0b0d")
        text_fill, stroke = "white", 0
        tracking, cursor = (node_width - 22 - letters) / (len(word) - 1), x + 11
    elif style == "red":
        # NODE white, ATLAS in intense red with no plate; a white edge lifts it off the red paper.
        ld.text((x, y + cap), "NODE", font=big, fill="white", anchor="ls")
        small = _tactical_font(fonts, "Oswald-700.ttf", 33)
        letters = sum(small.getlength(char) for char in word)
        text_fill, stroke = (255, 14, 44, 255), 4
        tracking, cursor = (node_width - 8 - letters) / (len(word) - 1), x + 4
    else:
        ld.text((x, y + cap), "NODE", font=big, fill="white", anchor="ls")
        ld.rectangle((x, plate_y, x + node_width, plate_y + plate_h), fill="white")
        text_fill, stroke = (236, 20, 44, 255), 0
        tracking, cursor = (node_width - 22 - letters) / (len(word) - 1), x + 11
    for char in word:
        ld.text((cursor, plate_y + plate_h / 2 + 1), char, font=small, fill=text_fill, anchor="lm",
                stroke_width=stroke, stroke_fill="white")
        cursor += small.getlength(char) + tracking
    drop = layer.getchannel("A").filter(ImageFilter.GaussianBlur(3)).point(lambda value: value * 120 // 255)
    image.paste("#5a0a16", (3, 4), drop)
    image.paste(layer, (0, 0), layer)


def _tactical_alpha(draw_polygons, size):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(draw_polygons, fill=255)
    return mask


def _tactical_kicker(image, fonts, text, origin, *, ink="#f8f0e2", size=25):
    if not text:
        return
    draw = ImageDraw.Draw(image)
    font = _tactical_font(fonts, "Oswald-700.ttf", size)
    x, y = origin
    draw.rectangle((x, y, x + 46, y + 7), fill=_TACTICAL_RED)
    tracking = size * .12
    x += 60
    for char in text.upper():
        draw.text((x, y + 4), char, font=font, fill=ink, anchor="lm")
        x += font.getlength(char) + tracking


@lru_cache(maxsize=2)
def _tactical_world(path, stamp):
    source = path.read_text(encoding="utf-8")
    topology = json.loads(source[source.index("={") + 1:].strip().removesuffix(";"))
    scale, translate = topology["transform"]["scale"], topology["transform"]["translate"]
    arcs = []
    for arc in topology["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x += dx
            y += dy
            points.append((x * scale[0] + translate[0], y * scale[1] + translate[1]))
        arcs.append(points)
    rings = []
    for country in topology["objects"]["countries"]["geometries"]:
        polygons = [country.get("arcs") or []] if country["type"] == "Polygon" else country.get("arcs") or []
        for polygon in polygons:
            for ring in polygon[:1]:
                points = []
                for index in ring:
                    points.extend(arcs[index] if index >= 0 else reversed(arcs[~index]))
                if len(points) > 2:
                    rings.append(points)
    return rings


def _tactical_scene(folder):
    path = folder / "assets/scene.json"
    try:
        stat = path.stat()
    except OSError:
        return {}
    scene = _tactical_scene_cached(path, (stat.st_mtime_ns, stat.st_size))
    return scene if isinstance(scene, dict) else {}


@lru_cache(maxsize=8)
def _tactical_scene_cached(path, stamp):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _tactical_view(scene, width, height):
    """Episode region: places and tactical paths, padded, in an equirectangular frame."""
    places = scene.get("places") if isinstance(scene.get("places"), dict) else {}

    def point(value):
        value = places.get(value) if isinstance(value, str) else value
        if (isinstance(value, (list, tuple)) and len(value) >= 2
                and all(isinstance(number, (int, float)) for number in value[:2])
                and -180 <= value[0] <= 180 and -85 <= value[1] <= 85):
            return float(value[0]), float(value[1])
        return None

    routes, sites = [], []
    for item in scene.get("items") or ():
        if not isinstance(item, dict) or str(item.get("type", "")).startswith(_TACTICAL_TEXT):
            continue
        path = item.get("via")
        if path is None and isinstance(item.get("path"), dict):
            path = item["path"].get("via")
        points = [p for p in (point(value) for value in path or ()) if p]
        if len(points) >= 2:
            routes.append(points)
    for name, value in places.items():
        if (location := point(value)) is not None:
            sites.append((name, location))
    cloud = [p for route in routes for p in route] + [location for _, location in sites]
    if not cloud:
        geo = None
        for key in scene.get("camera") or ():
            if isinstance(key, dict) and (geo := point(key.get("center") or key.get("focus"))):
                break
        if geo is None:
            return None
        cloud = [geo]
    lons, lats = [p[0] for p in cloud], [p[1] for p in cloud]
    center_lon, center_lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    squeeze = math.cos(math.radians(center_lat))
    span_lon = max(max(lons) - min(lons), (max(lats) - min(lats)) * width / height / squeeze, 6) * 1.3
    pixels = width / span_lon

    def project(lon, lat):
        return (width * .64 + (lon - center_lon) * pixels,
                height / 2 - (lat - center_lat) * pixels / squeeze)

    return project, routes, sites, (center_lon, center_lat, span_lon, squeeze, pixels)


def _tactical_arrow(draw, points, color, width):
    if len(points) < 2:
        return
    draw.line(points, fill=color, width=width, joint="curve")
    (x1, y1), (x2, y2) = points[-2], points[-1]
    angle = math.atan2(y2 - y1, x2 - x1)
    head = width * (2.6 if width < 30 else 1.9)
    tip = (x2 + math.cos(angle) * head * .55, y2 + math.sin(angle) * head * .55)
    left = (x2 + math.cos(angle + 2.45) * head, y2 + math.sin(angle + 2.45) * head)
    right = (x2 + math.cos(angle - 2.45) * head, y2 + math.sin(angle - 2.45) * head)
    draw.polygon([tip, left, right], fill=color)


def _tactical_chart(folder, fonts, colors, size, labels=True):
    """Dark tactical chart of the episode region drawn from Natural Earth and scene data."""
    width, height = size
    water = ImageColor.getrgb(colors.get("bg", "#10161b"))
    image = Image.new("RGB", size, tuple(round(value * .72) for value in water))
    scene = _tactical_scene(folder)
    view = _tactical_view(scene, width, height)
    draw = ImageDraw.Draw(image, "RGBA")
    # Sea texture: fine horizontal hatching.
    for y in range(0, height, 6):
        draw.line((0, y, width, y), fill=(255, 255, 255, 7))
    if view is None:
        return image
    project, routes, sites, (center_lon, center_lat, span_lon, squeeze, pixels) = view
    world = fonts.parent / "geo/countries-50m.js"
    stat = world.stat()
    land = (46, 62, 64, 255)
    lon_min, lon_max = center_lon - span_lon, center_lon + span_lon
    lat_span = span_lon * height / width * squeeze * 1.2
    for ring in _tactical_world(world, (stat.st_mtime_ns, stat.st_size)):
        if all(lon < lon_min or lon > lon_max for lon, _ in ring[::4]) or all(
                abs(lat - center_lat) > lat_span * 1.6 for _, lat in ring[::4]):
            continue
        points = [project(lon, lat) for lon, lat in ring]
        draw.polygon(points, fill=land)
    for ring in _tactical_world(world, (stat.st_mtime_ns, stat.st_size)):
        if all(lon < lon_min or lon > lon_max for lon, _ in ring[::4]):
            continue
        draw.line([project(lon, lat) for lon, lat in ring] + [project(*ring[0])], fill=(170, 198, 198, 150), width=2)
    # Graticule with real coordinates.
    label = _tactical_font(fonts, "Oswald-700.ttf", 15)
    if not labels:
        label = None
    for lon in range(math.floor(lon_min / 5) * 5, math.ceil(lon_max) + 5, 5):
        x = project(lon, center_lat)[0]
        if 40 < x < width - 30:
            draw.line((x, 0, x, height), fill=(200, 220, 222, 22), width=1)
            if label:
                draw.text((x + 5, 22), f"{abs(lon)}°{'E' if lon >= 0 else 'O'}", font=label,
                          fill=(190, 208, 210, 110), anchor="lm")
    for lat in range(-85, 90, 5):
        y = project(center_lon, lat)[1]
        if 40 < y < height - 40:
            draw.line((0, y, width, y), fill=(200, 220, 222, 22), width=1)
            if label:
                draw.text((width - 22, y - 9), f"{abs(lat)}°{'N' if lat >= 0 else 'S'}", font=label,
                          fill=(190, 208, 210, 110), anchor="rm")
    # Routes from the episode's own movements.
    accent = ImageColor.getrgb(colors.get("accent", "#f17c65"))
    longest = sorted(routes, key=lambda route: -sum(math.dist(a, b) for a, b in zip(route, route[1:])))[:7]
    for route in longest:
        points = [project(*point) for point in route]
        if math.dist(points[0], points[-1]) < 20:
            continue
        scale = 1 if labels else .5
        _tactical_arrow(draw, points, (8, 10, 12, 160), round(11 * scale))
        _tactical_arrow(draw, points, (*accent, 235), round(6 * scale))
    place_font = _tactical_font(fonts, "Oswald-700.ttf", 16)
    drawn = []
    for name, location in sites if labels else ():
        x, y = project(*location)
        if 30 < x < width - 140 and 40 < y < height - 40 and all(math.dist((x, y), other) > 64 for other in drawn):
            drawn.append((x, y))
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(248, 240, 226, 150), width=2)
            draw.text((x + 9, y), name.upper(), font=place_font, fill=(248, 240, 226, 105), anchor="lm")
    return image


def _tactical_neatline(image):
    """Cartographic border with alternating segments."""
    draw = ImageDraw.Draw(image)
    width, height = image.size
    inset, thick, piece = 0, 6, 48  # flush with the canvas edges
    ink = (248, 240, 226)
    right, bottom = width - 1 - inset, height - 1 - inset
    draw.rectangle((inset, inset, right, bottom), outline=ink, width=1)
    for x in range(inset, right, piece):
        if (x // piece) % 2 == 0:
            draw.rectangle((x, inset, min(x + piece, right), inset + thick - 1), fill=ink)
            draw.rectangle((x, bottom - thick + 1, min(x + piece, right), bottom), fill=ink)
    for y in range(inset, bottom, piece):
        if (y // piece) % 2 == 0:
            draw.rectangle((inset, y, inset + thick - 1, min(y + piece, bottom)), fill=ink)
            draw.rectangle((right - thick + 1, y, right, min(y + piece, bottom)), fill=ink)


def _tactical_halftone(image, box, color, step=16):
    draw = ImageDraw.Draw(image, "RGBA")
    left, top, right, bottom = box
    for row, y in enumerate(range(top, bottom, step)):
        for x in range(left + (step // 2 if row % 2 else 0), right, step):
            fade = 1 - ((x - left) / (right - left) * .6 + (y - top) / (bottom - top) * .4)
            radius = step * .48 * max(0, fade)
            if radius > .8:
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)


def _tactical_card(image, photo_image, box, angle):
    """Photograph as a tilted print with a white border and a drop shadow."""
    left, top, right, bottom = box
    border = 10
    inner = ImageOps.fit(photo_image, (right - left - 2 * border, bottom - top - 2 * border), centering=(0.5, 0.45))
    card = Image.new("RGBA", (right - left, bottom - top), (246, 242, 234, 255))
    card.paste(_tactical_grade(inner, contrast=1.1, color=.95), (border, border))
    card = card.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    shadow = Image.new("RGBA", card.size, (0, 0, 0, 0))
    shadow.putalpha(card.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda value: value * 170 // 255))
    x = left - (card.width - (right - left)) // 2
    y = top - (card.height - (bottom - top)) // 2
    image.paste(shadow, (x + 14, y + 18), shadow)
    image.paste(card, (x, y), card)


def _tactical_background(spec, folder, fonts, colors, size, *, zoom=1.0, center=(0.5, 0.5)):
    """The episode's own engine map when prepared; the drawn chart is only the fallback."""
    if source := spec.get("engine_map"):
        with Image.open(source) as image:
            image = image.convert("RGB")
        if zoom > 1:
            crop = (image.width / zoom, image.height / zoom)
            left = (image.width - crop[0]) * center[0]
            top = (image.height - crop[1]) * center[1]
            image = image.crop((round(left), round(top), round(left + crop[0]), round(top + crop[1])))
        return ImageOps.fit(image, size, Image.Resampling.LANCZOS)
    return _tactical_chart(folder, fonts, colors, size)


def _tactical_grid(image, step=64, alpha=16):
    """Fine survey grid and scan lines so the map reads as a chart, not a flat backdrop."""
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for x in range(step // 2, image.width, step):
        draw.line((x, 0, x, image.height), fill=(235, 245, 245, alpha), width=1)
    for y in range(step // 2, image.height, step):
        draw.line((0, y, image.width, y), fill=(235, 245, 245, alpha), width=1)
    for y in range(0, image.height, 4):
        draw.line((0, y, image.width, y), fill=(0, 0, 0, 22), width=1)
    image.paste(layer, (0, 0), layer)


def _tactical_cover(folder, fonts, spec):
    layout, params = spec["layout"], spec["params"]
    colors, option = layout["colors"], layout["option"]
    size = width, height = 1280, 720
    anton = fonts / "Anton-Regular.ttf"
    title = params["text"].replace("^", "").strip().upper()
    accent = str(params.get("accent") or "").replace("^", "").strip().upper()
    kicker = str(params.get("kicker") or "").strip()
    ink = colors.get("ink", "#f8f0e2")
    text_left = params.get("imageSide") != "left"

    if option == "A":
        image = _tactical_grade(_tactical_background(spec, folder, fonts, colors, size),
                                contrast=1.2, color=1.3, brightness=1.12)
        _tactical_grid(image)
        _tactical_shade(image, "#05080a", reach=.88, strength=244, power=1.0)
        image = _tactical_finish(image, vignette=170, grain=9)
        _tactical_neatline(image)
        _tactical_kicker(image, fonts, kicker, (72, 82))
        font, lines, step = _tactical_lines(title, anton, 820, 400, 210, 4, 1.16)
        _tactical_over(image, _tactical_block(size, font, lines, step, (70, 128), ink=ink, accent=accent,
                                              shadow=(8, 8, 0, 170), soft=(0, 12, 22, 140)))
    elif option == "B":
        image = _tactical_grade(_tactical_background(spec, folder, fonts, colors, size, zoom=1.3,
                                                     center=(0.15 if text_left else 0.85, 0.5)),
                                contrast=1.2, color=1.3, brightness=1.12)
        _tactical_grid(image, step=80)
        _tactical_shade(image, "#05080a", side="left" if text_left else "right", reach=.72, strength=205)
        if params.get("image"):
            # Photograph in a slanted panel; the red edge keeps the series' diagonal.
            top_x, bottom_x = 790, 650
            if not text_left:
                top_x, bottom_x = width - top_x, width - bottom_x
            edge = width if text_left else 0
            panel = [(top_x, 0), (edge, 0), (edge, height), (bottom_x, height)]
            mask = Image.new("L", size, 0)
            ImageDraw.Draw(mask).polygon(panel, fill=255)
            span = (min(p[0] for p in panel), max(p[0] for p in panel))
            fitted = ImageOps.fit(photo(folder, params["image"]), (span[1] - span[0], height),
                                  centering=tuple((params.get("focus") or (0.5, 0.45))[:2]))
            plate = Image.new("RGB", size)
            plate.paste(_tactical_grade(fitted, contrast=1.1, color=.95), (span[0], 0))
            drop = mask.filter(ImageFilter.GaussianBlur(20)).point(lambda value: value * 190 // 255)
            image.paste("#000000", (-14 if text_left else 14, 0), drop)
            image.paste(plate, (0, 0), mask)
            draw = ImageDraw.Draw(image)
            draw.line([(top_x, 0), (bottom_x, height)], fill="#f8f0e2", width=4)
            draw.line([(top_x + (9 if text_left else -9), 0), (bottom_x + (9 if text_left else -9), height)],
                      fill=_TACTICAL_RED, width=8)
        image = _tactical_finish(image, vignette=140, grain=8)
        reach = 540 if params.get("image") else 800
        font, lines, step = _tactical_lines(title, anton, reach, 430, 200, 4, 1.1)
        block_width = max(font.getlength(line) for line in lines)
        x = 66 if text_left else width - 66 - block_width
        top = 92 + (430 - (step * (len(lines) - 1) + _cap_height(font))) / 2
        _tactical_kicker(image, fonts, kicker, (x, top - 52))
        _tactical_over(image, _tactical_block(size, font, lines, step, (x, top), ink="white", accent=accent,
                                              stroke=3, shadow=(7, 7, 0, 200), soft=(0, 14, 26, 150)))
    else:
        background = _tactical_background(spec, folder, fonts, colors, size, zoom=1.0)
        image = _tactical_grade(background, contrast=1.18, color=1.3, brightness=1.04)
        image = _tactical_finish(image, vignette=150, grain=7)
        # Movement sweep: the series' signature arrow, drawn under the photo card.
        sweep = Image.new("RGBA", size, (0, 0, 0, 0))
        sweep_draw = ImageDraw.Draw(sweep)
        start, end = (470, 760), (850, 452)
        if not text_left:
            start, end = (width - start[0], start[1]), (width - end[0], end[1])
        bend = 70 if text_left else -70
        curve = [(start[0] + (end[0] - start[0]) * t + bend * math.sin(math.pi * t),
                  start[1] + (end[1] - start[1]) * t) for t in [i / 30 for i in range(31)]]
        _tactical_arrow(sweep_draw, curve, (0, 0, 0, 140), 58)
        _tactical_arrow(sweep_draw, curve, (*ImageColor.getrgb(_TACTICAL_RED), 245), 44)
        sweep = sweep.filter(ImageFilter.SMOOTH)
        image.paste(sweep, (0, 0), sweep)
        if params.get("image"):
            card = (742, 64, 1236, 404) if text_left else (44, 64, 538, 404)
            _tactical_card(image, photo(folder, params["image"]), card, -4 if text_left else 4)
        _tactical_halftone(image, (0, 0, 420, 260) if text_left else (860, 0, 1280, 260), (216, 30, 52, 150))
        stamp = None
        if match := re.match(r"^(\d{3,4})\s*[:·-]\s*(.+)$", title):
            stamp, title = match.group(1), match.group(2)
        # Dark slanted band keeps the yellow headline legible on any map.
        band = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(band).polygon([(0, 200), (1010, 150), (1010, 480), (0, 530)], fill=(4, 6, 8, 150))
        band = band.filter(ImageFilter.GaussianBlur(28))
        image.paste(band, (0, 0), band)
        font, lines, step = _tactical_lines(title, anton, 820, 310, 200, 3, 1.1)
        top = 168 + (310 - (step * (len(lines) - 1) + _cap_height(font))) / 2
        if stamp:
            stamp_font = _tactical_font(fonts, "Anton-Regular.ttf", 74)
            stamp_layer = Image.new("RGBA", size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(stamp_layer)
            stamp_width = stamp_font.getlength(stamp)
            draw.rectangle((64, top - 118, 64 + stamp_width + 34, top - 22), fill=_TACTICAL_RED)
            draw.text((81, top - 34), stamp, font=stamp_font, fill="white", anchor="ls")
            stamp_layer = stamp_layer.rotate(-4, resample=Image.Resampling.BICUBIC, center=(140, top - 70))
            image.paste(stamp_layer, (0, 0), stamp_layer)
        _tactical_over(image, _tactical_block(size, font, lines, step, (70, top), ink=_TACTICAL_YELLOW, accent=accent,
                                    accent_ink="white", stroke=6, shadow=(10, 10, 0, 230),
                                    soft=(0, 16, 28, 160), rotate=4))
        image = image.convert("RGB")
    image = image.convert("RGB")
    _tactical_brand(image, fonts, layout.get("brand_corner", "bottom-left"),
                    layout.get("brand_style", "plate"))
    return image


def _nodeatlas_background(folder, spec):
    option = spec["layout"]["option"]
    params = spec["params"]
    if option in {"B", "C"} and (source := spec.get("engine_map")):
        with Image.open(source) as image:
            return image.convert("RGB")
    if option == "B" and (name := params.get("image")):
        focus = params.get("focus") or (0.5, 0.45)
        return ImageOps.fit(photo(folder, name), (1280, 720), centering=tuple(focus[:2]))
    return None


def _nodeatlas_cover(folder, fonts, spec):
    layout, params = spec["layout"], spec["params"]
    style = layout.get("cover_style")
    if style == "tactical":
        return _tactical_cover(folder, fonts, spec)
    if style:
        from .atlas_editorial_covers import TREATMENTS, compose

        if style in TREATMENTS:
            return compose(folder, fonts, spec)
        raise ValueError(f"Estilo de miniatura Atlas desconocido: {style}")
    colors = layout["colors"]
    option, motif = layout["option"], layout["motif"]
    bg, ink, accent = colors["bg"], colors["ink"], colors["accent"]
    width, height = 1280, 720
    background = _nodeatlas_background(folder, spec)
    title = params["text"].replace("^", "").strip().upper()
    emphasis = str(params.get("accent") or "").replace("^", "").strip().upper()
    font = spec.get("title_font") or layout["font"]
    if motif == "scan" and params.get("atlas_style") == "dynamic":
        font = "Archivo-900.ttf"

    if background is None:
        image = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(image)
        quiet = tuple(round(bg_value * 0.9 + accent_value * 0.1)
                      for bg_value, accent_value in zip(ImageColor.getrgb(bg), ImageColor.getrgb(accent)))
        if option == "A":
            if motif in {"grid", "scan", "broadcast"}:
                for y in range(48, height, 82):
                    draw.line((0, y, width, y), fill=quiet, width=1)
                if motif == "grid":
                    for x in range(48, width, 82):
                        draw.line((x, 0, x, height), fill=quiet, width=1)
            else:
                for offset in range(4):
                    margin = offset * 35
                    draw.arc((675 + margin, -310 + margin, 1720 - margin, 720 - margin),
                             start=40, end=250, fill=quiet, width=2)
        _draw_cover_text(draw, title, fonts, (72, 94, 1136, 470), 225, 5, ink,
                         accent=emphasis, accent_ink=accent, centered=motif in {"contour", "paper"},
                         typeface=font)
    else:
        image = ImageOps.fit(background, (width, height))
        right = option == "B" and params.get("imageSide") == "left"
        box = (633 if right else 62, 265, 585, 305)
        # Local shading follows the text and fades smoothly into the image.
        # The photo or map remains visible underneath, across the entire canvas.
        shade = Image.new("L", (160, 90))
        shade.putdata([
            round(195 * (1 - min(1, (159 - x if right else x) / 113)) ** 1.35
                  * min(1, max(0, (y - 6) / 40)))
            for y in range(90) for x in range(160)
        ])
        image.paste("#090b0e", (0, 0), shade.resize(image.size, Image.Resampling.BICUBIC))
        draw = ImageDraw.Draw(image)
        if option == "C":
            words = re.findall(r"[^\W_]+", emphasis or title)
            candidates = [word for word in words if word in title]
            emphasis = max(candidates or re.findall(r"[^\W_]+", title), key=len, default="")
        _draw_cover_text(draw, title, fonts, box, 156, 5, "#fff8ee",
                         accent=emphasis if option == "C" else "",
                         accent_ink=colors["headline_red"] if motif != "paper" else "#ff6375",
                         centered=False, typeface=font, stroke_width=2)

    draw = ImageDraw.Draw(image)
    draw.rectangle((48, 610, 244, 670), fill="#b3172e")
    draw.rectangle((48, 610, 55, 670), fill="#ef4a54")
    brand = ImageFont.truetype(str(fonts / "Archivo-900.ttf"), 28)
    draw.text((68, 641), "NODEATLAS", font=brand, fill="white", anchor="lm")
    return image


def compose_youtube_cover(folder, fonts, spec, *, image_loader=None):
    """Compose the 16:9 cover directly. Preview and export use this same canvas."""
    layout, params = spec["layout"], spec["params"]
    if layout.get("renderer") == "nodeatlas":
        return _nodeatlas_cover(folder, fonts, spec)
    width, height = 1280, 720
    bg, ink, accent = (layout["colors"][key] for key in ("bg", "ink", "accent"))
    if layout.get("renderer") == "atlas-map":
        image = (ImageOps.fit(photo(folder, params["image"]), (width, height), centering=(0.58, 0.5))
                 if params.get("image") else Image.new("RGB", (width, height), bg))
        shade = Image.frombytes(
            "L", (width, 1),
            bytes(round(235 - 180 * x / (width - 1)) for x in range(width)),
        ).resize((width, height))
        image.paste(bg, (0, 0), shade)
        _draw_atlas_world(image, fonts, params.get("region_id"))
        draw = ImageDraw.Draw(image)
        draw.rectangle((30, 30, width - 30, height - 30), outline=accent, width=3)
        draw.line((65, 112, 310, 112), fill=accent, width=6)
        label = (params.get("kicker") or params.get("strap") or "").strip().upper()
        if label:
            _draw_cover_text(draw, label, fonts, (67, 63, 750, 36), 26, 1, accent)
        _draw_cover_text(draw, params["text"].replace("^", "").upper(), fonts,
                         (70, 165, 875, 400), 118, 5, ink,
                         accent=(params.get("accent") or "").replace("^", "").upper(),
                         accent_ink=accent)
        return image
    image = Image.new("RGB", (width, height), bg)
    text_box = layout["text_box"].copy()
    left_photo = params.get("imageSide") == "left"
    if params.get("image"):
        load_image = image_loader or (lambda name: photo(folder, name))
        media = load_image(params["image"])
        if params.get("imageAfter"):
            after = load_image(params["imageAfter"])
            media = ImageOps.fit(media, (768, 720))
            media.paste(ImageOps.fit(after, (384, 720)), (384, 0))
        focus = params.get("focus") or [0.5, 0.42]
        photo_width = 804 if "badge_box" in layout else 760
        media = ImageOps.fit(media, (photo_width, height), centering=tuple(focus[:2]))
        if layout.get("monochrome"):
            media = ImageOps.grayscale(media).convert("RGB")
        image.paste(media, (0 if left_photo else width - photo_width, 0))
        # Blend the photograph into the text region at the inside edge.
        ramp = Image.frombytes(
            "L", (photo_width, 1),
            bytes(round(255 * (1 - min(1, x / 500)) ** 1.35) for x in range(photo_width)),
        ).resize((photo_width, height))
        if left_photo:
            ramp = ImageOps.mirror(ramp)
            text_box[0] = width - text_box[0] - text_box[2]
        image.paste(bg, (0 if left_photo else width - photo_width, 0), ramp)

    draw = ImageDraw.Draw(image)
    x, top, text_width, text_height = text_box
    if layout.get("decoration") == "hand":
        tint = tuple(round(a * 0.19 + b * 0.81)
                     for a, b in zip(ImageColor.getrgb(accent), ImageColor.getrgb(bg)))
        draw.line([(x, 63), (x + 107, 58), (x + 254, 68)], fill=tint, width=3)
        draw.line([(x, top + text_height + 10), (x + text_width // 3, top + text_height + 5),
                   (x + text_width - 16, top + text_height + 14)], fill=accent, width=3)

    badge = params.get("bullet", "").strip().upper()
    if badge and "badge_box" in layout:
        bx, by, bw, bh = layout["badge_box"]
        if left_photo:
            bx = width - bx - bw
        if (x < bx + bw and bx < x + text_width and top < by + bh):
            bottom = top + text_height
            text_box[1] = by + bh + 25
            text_box[3] = bottom - text_box[1]
        draw.rectangle((bx, by, bx + bw, by + bh), fill=layout["badge_color"], outline="#ffc628", width=4)
        badge_size = round(95 * params.get("bulletScale", 1))
        if match := re.fullmatch(r"([0-9][0-9.,]*) (.+)", badge):
            amount, label = match.groups()
            amount_height = round(bh * 0.58)
            _draw_cover_text(draw, amount, fonts, (bx + 12, by + 6, bw - 24, amount_height),
                             badge_size, 1, "#ffffff", centered=True, typeface="Anton-Regular.ttf")
            _draw_cover_text(draw, label, fonts, (bx + 12, by + amount_height, bw - 24, bh - amount_height - 8),
                             round(badge_size * 0.57), 1, "#ffffff", centered=True, typeface="Anton-Regular.ttf")
        else:
            _draw_cover_text(draw, badge, fonts, (bx + 12, by + 6, bw - 24, bh - 12),
                             badge_size, 2, "#ffffff", centered=True, typeface="Anton-Regular.ttf")

    label = (params.get("strap") or params.get("kicker") or "").strip().upper()
    if label:
        label_y = max(20, text_box[1] - 45)
        color = layout["colors"].get("accentInk", bg)
        label_width = min(text_width, 485)
        draw.rectangle((x, label_y, x + label_width, label_y + 28), fill=accent)
        _draw_cover_text(draw, label, fonts, (x + 8, label_y, label_width - 16, 27), 23, 1, color)
    _draw_cover_text(draw, params["text"].upper(), fonts, text_box, layout["max_size"],
                     layout["max_lines"], ink, accent=(params.get("accent") or "").upper(),
                     accent_ink=accent)
    return image


def youtube_cover_jpeg(folder, fonts, spec):
    with compose_youtube_cover(folder, fonts, spec) as image, io.BytesIO() as output:
        image.save(output, "JPEG", quality=92, optimize=True)
        return output.getvalue()
