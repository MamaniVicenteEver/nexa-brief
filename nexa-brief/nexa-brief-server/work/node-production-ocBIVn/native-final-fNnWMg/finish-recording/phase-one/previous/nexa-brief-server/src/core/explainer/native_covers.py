"""Native editorial cover renderer; pure Pillow, no video capture."""

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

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
