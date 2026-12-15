"""Editorial compositions for NodeAtlas, built on the approved cover elements."""

from dataclasses import dataclass
from itertools import combinations
import math
import re

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

from .native_covers import (
    _cap_height, _tactical_arrow, _tactical_background, _tactical_block,
    _tactical_brand, _tactical_card, _tactical_finish, _tactical_font,
    _tactical_grade, _tactical_grid, _tactical_halftone, _tactical_lines,
    _tactical_over, _tactical_shade, photo,
)

RED = "#d81e34"
SIZE = (1280, 720)


@dataclass(frozen=True)
class Treatment:
    contrast: float
    saturation: float
    brightness: float
    b_zoom: float
    b_diagonal: tuple[int, int]
    c_ink: str
    grain: int
    texture: str


TREATMENTS = {
    "cinematic": Treatment(1.17, 1.19, 1.12, 1.16, (772, 642), "#ffcb63", 8, "contours"),
    "satellite": Treatment(1.17, 1.32, 1.24, 1.10, (809, 659), "#ffdb3c", 5, "survey"),
    "neon": Treatment(1.15, 1.32, 1.14, 1.11, (811, 634), "#a9f5ff", 4, "coasts"),
    "news": Treatment(1.12, 1.20, 1.15, 1.15, (752, 650), "#f7faff", 4, "broadcast"),
    "imperial": Treatment(1.10, .85, 1.14, 1.12, (788, 647), "#ffe6ad", 10, "archive"),
}


def _typeface(fonts, spec):
    layout = spec["layout"]
    font = fonts / ("Archivo-900.ttf" if spec["params"].get("atlas_style") == "dynamic" else layout["font"])
    return spec.get("title_font") or font


def _quiet_texture(image, kind, accent):
    width, height = image.size
    tint = ImageColor.getrgb(accent)
    if kind == "survey":
        _tactical_grid(image, step=64, alpha=26)
    layer = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(layer)
    if kind == "contours":
        for pad in range(0, 145, 24):
            draw.arc((703 + pad, -157 + pad, 1400 - pad, 620 - pad), 25, 260,
                     fill=(*tint, 42), width=2)
        draw.line((0, 17, width, 17), fill=(*tint, 125), width=3)
    elif kind in {"survey", "coasts"}:
        for x, y in ((26, 26), (width - 27, 26), (width - 27, height - 27)):
            draw.line((x - 13, y, x + 13, y), fill=(*tint, 161), width=2)
            draw.line((x, y - 13, x, y + 13), fill=(*tint, 161), width=2)
        if kind == "coasts":
            draw.line((20, 18, width - 20, 18), fill=(*tint, 120), width=2)
    elif kind == "broadcast":
        for y in (24, 40, 56):
            draw.line((width - 220, y, width - 28, y), fill=(*tint, 110), width=2)
        draw.rectangle((0, 0, width, 7), fill=(*tint, 184))
    else:
        draw.rectangle((13, 13, width - 14, height - 14), outline=(*tint, 120), width=2)
        draw.rectangle((23, 23, width - 24, height - 24), outline=(*tint, 61), width=1)
    _tactical_over(image, layer)


def _kicker(image, fonts, text, x, y, color, ink):
    if not text:
        return
    draw = ImageDraw.Draw(image)
    face = _tactical_font(fonts, "Oswald-700.ttf", 25)
    label = text.upper()
    while face.getlength(label) > 480:
        label = label.rsplit(" ", 1)[0] if " " in label else label[:-1]
    draw.line((x, y, x + 41, y), fill=color, width=6)
    draw.text((x + 55, y), label, font=face, fill=ink, anchor="lm",
              stroke_width=1, stroke_fill="#121820" if ink != "#202925" else "#e9e2cf")


def _hero_fit(text, face, width, height, maximum):
    core = _tactical_lines(text, face, width, height, maximum, 4, 1.15)
    fixed = [line.split() for line in text.splitlines() if line.strip()]
    words = [word for line in fixed for word in line]
    if len(fixed) < 2 or not 3 < len(words) <= 18:
        return core
    # Favor the editorial line breaks and keep articles and prepositions
    # with their words when enlarging a cover headline.
    binds = {"A", "AL", "CON", "DE", "DEL", "EL", "EN", "LA", "LAS", "LOS", "O",
             "PARA", "POR", "QUE", "SIN", "UN", "UNA", "Y"}
    split_points = [
        index for index in range(1, len(words))
        if words[index - 1].strip(".,:;!?¡¿") not in binds
    ]
    original = set()
    offset = 0
    for line in fixed[:-1]:
        offset += len(line)
        original.add(offset)
    measure = ImageFont.truetype(str(face), 100)
    candidates = []
    for count in range(2, min(4, len(split_points) + 1) + 1):
        for cuts in combinations(split_points, count - 1):
            bounds = (0, *cuts, len(words))
            lines = [" ".join(words[a:b]) for a, b in zip(bounds, bounds[1:])]
            fit = _tactical_lines("\n".join(lines), face, width, height, maximum, 4, 1.15)
            lengths = [measure.getlength(line) for line in lines]
            balance = min(lengths) / max(lengths)
            score = fit[0].size * (.88 + .12 * balance) + 4 * len(original.intersection(cuts)) - 9 * (count - 2)
            candidates.append((score, fit))
    return max(candidates, key=lambda item: item[0])[1] if candidates else core


def _headline(image, face, text, accent, *, left, width, top, height, maximum,
              ink, pale=False, angle=0, hero=False):
    if hero:
        font, lines, step = _hero_fit(text, face, width, height, maximum)
    else:
        font, lines, step = _tactical_lines(text, face, width, height, maximum, 4, 1.15)
    widest = max(font.getlength(line) for line in lines)
    x = 70 if left else image.width - 74 - widest
    y = top + (height - (step * (len(lines) - 1) + _cap_height(font))) / 2
    layer = _tactical_block(
        image.size, font, lines, step, (x, y), ink=ink, accent=accent,
        slab=RED, stroke=1 if pale else (4 if angle else 2),
        stroke_ink="#f0e6d1" if pale else "#10151a",
        shadow=(4, 4, 0, 62) if pale else (8, 9, 0, 200),
        soft=(0, 7, 14, 52) if pale else (0, 12, 22, 145), rotate=angle,
    )
    _tactical_over(image, layer)


def _photo_panel(image, still, treatment, accent, left, focus):
    width, height = image.size
    top, bottom = treatment.b_diagonal
    if not left:
        top, bottom = width - top, width - bottom
    edge = width if left else 0
    points = ((top, 0), (edge, 0), (edge, height), (bottom, height))
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    x0, x1 = sorted((edge, min(top, bottom) if left else max(top, bottom)))
    fitted = ImageOps.fit(still, (x1 - x0, height), Image.Resampling.LANCZOS, centering=focus)
    plate = Image.new("RGB", image.size)
    plate.paste(_tactical_grade(fitted, contrast=1.10, color=.96), (x0, 0))
    shade = mask.filter(ImageFilter.GaussianBlur(25)).point(lambda v: v * 173 // 255)
    image.paste("#080a0d", (-15 if left else 15, 0), shade)
    image.paste(plate, (0, 0), mask)
    draw = ImageDraw.Draw(image)
    draw.line((top, 0, bottom, height), fill="#fff2df", width=4)
    offset = 8 if left else -8
    draw.line((top + offset, 0, bottom + offset, height), fill=accent, width=8)


def _impact_sweep(image, accent, left, news):
    layer = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(layer)
    start, end = (481, 748), (915, 414)
    if not left:
        start = (image.width - start[0], start[1])
        end = (image.width - end[0], end[1])
    bow = 44 if left else -44
    path = [
        (start[0] + (end[0] - start[0]) * p + bow * math.sin(math.pi * p),
         start[1] + (end[1] - start[1]) * p)
        for p in (i / 30 for i in range(31))
    ]
    _tactical_arrow(draw, path, (10, 14, 19, 160), 45 if news else 51)
    _tactical_arrow(draw, path, (*ImageColor.getrgb(accent), 235), 27 if news else 37)
    _tactical_over(image, layer)


def compose(folder, fonts, spec):
    layout, params = spec["layout"], spec["params"]
    treatment = TREATMENTS[layout["cover_style"]]
    option = layout["option"]
    colors = layout["colors"]
    pale = treatment.texture == "archive"
    news = treatment.texture == "broadcast"
    title = params["text"].replace("^", "").strip().upper()
    highlighted = str(params.get("accent") or "").replace("^", "").strip().upper()
    kicker = str(params.get("kicker") or params.get("strap") or "").strip()
    face = _typeface(fonts, spec)
    if re.search(r"[㐀-鿿]", title):
        cjk = fonts / "Nexa-CJK-SC-700.woff2"
        if cjk.is_file():
            face = cjk
    left = option == "A" or params.get("imageSide") != "left"
    side = "left" if left else "right"
    accent = colors["accent"]
    still = photo(folder, params["image"]) if option != "A" and params.get("image") else None
    focus = tuple((params.get("focus") or (0.5, 0.45))[:2])
    if not highlighted and option == "C":
        candidates = re.findall(r"[^\W_]+", title)
        highlighted = max(candidates, key=len, default="")

    image = _tactical_background(spec, folder, fonts, colors, SIZE,
                                 zoom=treatment.b_zoom if option == "B" else 1,
                                 center=(.22 if left else .78, .49))
    image = _tactical_grade(image, contrast=treatment.contrast,
                            color=treatment.saturation + (.10 if option == "C" else 0),
                            brightness=treatment.brightness)
    image = Image.blend(image, Image.new("RGB", SIZE, colors["bg"]), .11)
    _quiet_texture(image, treatment.texture, accent)

    if option == "A":
        image = _tactical_finish(image, vignette=45 if pale else 116, grain=treatment.grain)
        _tactical_shade(image, colors["bg"], reach=.88, strength=230 if pale else 220, power=1.12)
        _kicker(image, fonts, kicker, 72, 86, accent, colors["ink"])
        _headline(image, face, title, highlighted, left=True, width=909, top=111, height=412,
                  maximum=240, ink=colors["ink"], pale=pale, hero=True)
    elif option == "B":
        _tactical_shade(image, "#080d13", side=side, reach=.70, strength=211)
        if still is not None:
            _photo_panel(image, still, treatment, accent, left, focus)
        image = _tactical_finish(image, vignette=105, grain=treatment.grain)
        _kicker(image, fonts, kicker, 72 if left else 673, 88, accent, "#fff8ed")
        _headline(image, face, title, highlighted, left=left, width=526 if still else 780,
                  top=135, height=387, maximum=176, ink="#fff8ed")
    else:
        image = _tactical_finish(image, vignette=108, grain=treatment.grain)
        _tactical_shade(image, "#090e16", side=side, reach=.85, strength=222)
        _tactical_halftone(image, (0, 0, 370, 192) if left else (910, 0, 1280, 192),
                           (*ImageColor.getrgb(accent), 105), step=19)
        if still is not None:
            _impact_sweep(image, RED if not news else accent, left, news)
            box = (775, 67, 1226, 381) if left else (54, 67, 505, 381)
            _tactical_card(image, still, box, (-5 if left else 5) if not news else 0)
        if match := re.match(r"^(\d{3,4})\s*[:·-]\s*(.+)$", title):
            year, title = match.groups()
            face_year = _tactical_font(fonts, "Anton-Regular.ttf", 55)
            x = 72 if left else 672
            draw = ImageDraw.Draw(image)
            plate_width = face_year.getlength(year) + 34
            draw.polygon([(x + 9, 58), (x + plate_width + 9, 53),
                          (x + plate_width, 120), (x, 125)], fill=RED)
            draw.text((x + 16, 91), year, font=face_year, fill="white", anchor="lm")
        else:
            _kicker(image, fonts, kicker, 73 if left else 655, 96, RED, "#fff8ed")
        _headline(image, face, title, highlighted, left=left, width=675 if still else 814,
                  top=122, height=397, maximum=203, ink=treatment.c_ink,
                  angle=(2.5 if left else -2.5) if not news else 0)
    _tactical_brand(image, fonts, layout.get("brand_corner", "bottom-left"), layout.get("brand_style", "plate"))
    return image
