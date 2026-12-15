"""Render a portable HTML review sheet with the same images as Showcase.

Run in the API environment with the active content profile. Writes HTML to stdout.
"""

import argparse
import io
from base64 import b64encode
from html import escape

from PIL import Image

from src.core.explainer.native_covers import youtube_cover_jpeg
from src.core.explainer.static_thumbnails import FONTS, showcase_covers


DESIGNS = (
    "atlas-en-movimiento",
    "atlas-cinematico",
    "mapas-satelitales",
    "atlas",
    "sandbox-a476d9552a6cf43f01c78eb8",
    "imperio",
)
VARIANTS = {"A": "Titular sobre escena", "B": "Escena y fotografía", "C": "Escena de impacto"}

HEADER = """<!doctype html>
<html lang="es">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NodeAtlas · Revisión de miniaturas</title>
<style>
:root{color-scheme:dark;--bg:#111417;--panel:#1a2025;--line:#353d44;--muted:#aab5bf;--ink:#f7f5f0;--red:#d82f45}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{width:min(1450px,100%);margin:auto;padding:clamp(18px,4vw,54px)}
header{margin:0 0 30px;border-bottom:1px solid var(--line);padding-bottom:26px}
.brand{display:inline-block;padding:4px 11px;background:#b3172e;border-left:4px solid #ef4a54;font-weight:900;letter-spacing:.08em}
h1{font-size:clamp(32px,5vw,58px);letter-spacing:-.05em;line-height:1;margin:15px 0}
h2{font-size:clamp(22px,3vw,31px);letter-spacing:-.03em;margin:0 0 12px}
h3{font-size:15px;margin:0 0 8px}p{color:var(--muted);margin:0}.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:20px}
button,select{font:inherit;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:7px;padding:8px 12px;cursor:pointer}
button:hover,select:hover,button:focus-visible{border-color:#ff636d}button[aria-pressed=true]{background:#63303c;border-color:#ff636d}
.design{margin:0 0 34px}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.small .grid{grid-template-columns:repeat(3,minmax(0,344px))}
article{min-width:0;padding:11px;background:var(--panel);border:1px solid var(--line);border-radius:9px}
h3 b{color:#ff929b;margin-right:7px} .media{display:block;width:100%;padding:0;overflow:hidden;border:1px solid var(--line);background:#0c0e10}
img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:contain}.id{display:block;color:var(--muted);font:12px/1.3 ui-monospace,monospace;overflow-wrap:anywhere;margin:9px 0}
textarea{resize:vertical;min-height:61px;width:100%;padding:7px 9px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:5px;font:inherit}
textarea::placeholder{color:var(--muted)}[hidden]{display:none!important}
a.nav{font:inherit;color:var(--ink);text-decoration:none;background:var(--panel);border:1px solid var(--line);border-radius:7px;padding:8px 12px}
a.nav:hover,a.nav:focus-visible{border-color:#ff636d}
.brand-note{max-width:78ch;margin:0 0 14px}.brand-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.crop img{aspect-ratio:50/27}.full{margin-top:9px}.full img{aspect-ratio:16/9}
.brand-section{scroll-margin-top:18px;border-top:1px solid var(--line);padding-top:30px}
dialog{color:var(--ink);background:var(--panel);border:1px solid var(--line);padding:14px;border-radius:9px;width:min(96vw,1320px)}
dialog::backdrop{background:#000c}.dialog-head{display:flex;justify-content:space-between;align-items:center;margin:0 0 10px;gap:10px}
@media(max-width:760px){.grid,.small .grid{grid-template-columns:1fr}.small article{width:min(100%,344px)}}
</style>
<main id="gallery">
<header>
<span class="brand">NODEATLAS</span>
<h1>Revisión de miniaturas</h1>
<p>A abre con una escena. B combina el mapa y la foto. C amplifica el momento de impacto.</p>
<div class="tools">
<label for="design-filter">Diseño</label><select id="design-filter"><option value="">Todos los diseños</option>DESIGN_OPTIONS</select>
<button id="scale" type="button" aria-pressed="false">Ver a 320 px</button>
<button id="download" type="button">Descargar observaciones</button>
NAV_LINKS
</div>
</header>
"""

FOOTER = """</main>
<dialog id="preview"><div class="dialog-head"><strong id="preview-title"></strong>
<form method="dialog"><button type="submit">Cerrar</button></form></div>
<img id="preview-image" alt=""></dialog>
<script>
const filter = document.querySelector('#design-filter');
const gallery = document.querySelector('#gallery');
const dialog = document.querySelector('#preview');
filter.addEventListener('change', () => {
  for (const section of document.querySelectorAll('.design'))
    section.hidden = Boolean(filter.value && filter.value !== section.id);
});
document.querySelector('#scale').addEventListener('click', event => {
  const small = gallery.classList.toggle('small');
  event.currentTarget.setAttribute('aria-pressed', small);
  event.currentTarget.textContent = small ? 'Ver tamaño normal' : 'Ver a 320 px';
});
for (const button of document.querySelectorAll('.media')) button.addEventListener('click', () => {
  const image = button.querySelector('img');
  const preview = document.querySelector('#preview-image');
  document.querySelector('#preview-title').textContent = image.alt;
  preview.src = image.src;
  preview.alt = image.alt;
  dialog.showModal();
});
const notes = [...document.querySelectorAll('textarea')];
for (const note of notes) {
  const key = 'nodeatlas-cover-review-v1-' + note.id;
  try { note.value = localStorage.getItem(key) || ''; } catch {}
  note.addEventListener('input', () => {
    try { localStorage.setItem(key, note.value); } catch {}
  });
}
document.querySelector('#download').addEventListener('click', () => {
  const lines = notes.filter(note => note.value.trim()).map(note =>
    '## ' + note.getAttribute('aria-label') + '\\n\\n' + note.value.trim() + '\\n');
  const url = URL.createObjectURL(new Blob(['# Revisión de miniaturas de NodeAtlas\\n\\n' +
    lines.join('\\n')], {type:'text/markdown;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'observaciones-nodeatlas.md';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
</script>
</html>"""


BRAND_STYLES = (
    ("plate", "Actual", "NODE blanco, placa blanca y ATLAS en el rojo del papel"),
    ("black", "Negro", "NODE negro, placa negra y ATLAS en blanco"),
)


def brand_section(folder, spec):
    """Corner seal options, rendered by the same compositor as the covers."""
    cards = []
    for style, name, detail in BRAND_STYLES:
        variant = {**spec, "layout": {**spec["layout"], "brand_style": style}}
        data = youtube_cover_jpeg(folder, FONTS, variant)
        with Image.open(io.BytesIO(data)) as image, io.BytesIO() as output:
            image.crop((0, 450, 500, 720)).resize((1000, 540), Image.Resampling.LANCZOS).save(output, "JPEG", quality=92)
            crop = b64encode(output.getvalue()).decode("ascii")
        full = b64encode(data).decode("ascii")
        label = escape(f"Sello NODE ATLAS · {name}", quote=True)
        cards.append(
            f'<article><h3><b>{escape(style)}</b>{escape(name)} · {escape(detail)}</h3>'
            f'<button type="button" class="media crop" aria-label="Ampliar {label}">'
            f'<img width="1000" height="540" loading="lazy" src="data:image/jpeg;base64,{crop}" alt="{label}"></button>'
            f'<button type="button" class="media full" aria-label="Ampliar {label} en la miniatura completa">'
            f'<img width="1280" height="720" loading="lazy" src="data:image/jpeg;base64,{full}" alt="{label} · miniatura completa"></button>'
            f'<span class="id">brand_style: "{escape(style)}"</span>'
            f'<textarea id="sello-{escape(style)}" aria-label="{label}" placeholder="Anotar un cambio…"></textarea></article>'
        )
    return (
        '<section class="brand-section" id="sello"><h2>Sello NODE ATLAS</h2>'
        '<p class="brand-note">Elige uno con <b>brand_style</b> en el bloque youtube_thumbnails.profile del design.json '
        'de la plantilla. La esquina se cambia con <b>brand_corner</b>.</p>'
        f'<div class="brand-grid">{"".join(cards)}</div></section>'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", action="append", choices=DESIGNS,
                        help="Limita la galería a uno o varios diseños")
    parser.add_argument("--brand-style", choices=("plate", "red", "black"),
                        help="Estilo del sello en la esquina, solo para esta muestra")
    options = parser.parse_args()
    designs = options.design or DESIGNS
    groups = []
    seal_sample = None
    for design in designs:
        folder, covers = showcase_covers(design, "node_atlas")
        if folder is None or len(covers) != 3:
            raise RuntimeError(f"Faltan muestras A, B y C de {design}")
        title = next(iter(covers.values()))["layout"]["name"]
        cards = []
        for component, spec in covers.items():
            option = spec["layout"]["option"]
            if option == "C" and not spec.get("engine_map"):
                raise RuntimeError(f"Falta preparar el mapa original de {design}")
            variant = spec["layout"].get("label", "").partition(" · ")[2] or VARIANTS[option]
            label = escape(f"{title} · {option} · {variant}", quote=True)
            if option == "A" and spec["layout"].get("cover_style") and seal_sample is None:
                seal_sample = (folder, spec)
            if options.brand_style:
                spec = {**spec, "layout": {**spec["layout"], "brand_style": options.brand_style}}
            image = b64encode(youtube_cover_jpeg(folder, FONTS, spec)).decode("ascii")
            cards.append(
                f'<article><h3><b>{option}</b>{escape(variant)}</h3>'
                f'<button type="button" class="media" aria-label="Ampliar {label}">'
                f'<img width="1280" height="720" loading="lazy" '
                f'src="data:image/jpeg;base64,{image}" alt="{label}"></button>'
                f'<span class="id">{escape(component)}</span>'
                f'<textarea id="{escape(component)}" aria-label="{label}" '
                f'placeholder="Anotar un cambio…"></textarea></article>'
            )
        groups.append((design, title, "".join(cards)))
    options = "".join(f'<option value="{name}">{escape(title)}</option>' for name, title, _ in groups)
    nav = '<a class="nav" href="#sello">Sello NODE ATLAS</a>' if seal_sample else ""
    print(HEADER.replace("DESIGN_OPTIONS", options).replace("NAV_LINKS", nav))
    for name, title, cards in groups:
        print(f'<section class="design" id="{name}"><h2>{escape(title)}</h2><div class="grid">{cards}</div></section>')
    if seal_sample:
        print(brand_section(*seal_sample))
    print(FOOTER)


if __name__ == "__main__":
    main()
