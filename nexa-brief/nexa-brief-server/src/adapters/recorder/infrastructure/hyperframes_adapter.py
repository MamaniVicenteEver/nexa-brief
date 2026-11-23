"""HyperFrames adapter — renderiza vía el CLI `hyperframes` (Node), como
subproceso, mismo patrón que RemotionAdapter (ver remotion_adapter.py).

Motor alternativo seleccionable por niche (ver factory.py). Por ahora solo
"01-image-bg" (niche image_bg_portrait) tiene una composición HyperFrames
real portada — nexa-brief-hyperframes/src/image-bg-portrait/, a partir de
src/templates/image/01-image-bg/index.html. Cualquier otro niche sigue sin
soporte: supports_niche() devuelve False y el router rechaza con 400 antes
de llegar a record(), igual que ya hace con Remotion para un niche sin
portar (ver _COMPOSITION_BY_TEMPLATE_ID).

El mecanismo de contenido dinámico está validado con un render real (spike
2026-09-17, ver docs/investigaciones/hyperframes-en-nichos-y-selector-ui.md
sección 3) y también con el pipeline completo (config real + imagen de fondo
real + audio real + ecualizador precalculado, todo vía el CLI instalado —
hyperframes v0.8.3): el CLI soporta `--variables-file` en `render` LOCAL (no
solo en `lambda render`), leído en la composición vía
`window.__hyperframes.getVariables()`. record() arma un directorio efímero
por job (copia de la composición + assets reales + duración sustituida en el
HTML estático — `data-duration` NO se puede mutar en runtime, confirmado con
spike) antes de invocar el CLI, mismo espíritu que RemotionAdapter con
_remotion_props.json pero con un paso extra porque HyperFrames resuelve
rutas relativas contra su propio directorio, no contra output_dir.

Dónde corre el render es seleccionable vía settings.hyperframes_render_target
("local" | "aws"), sin tocar código — "local" invoca `hyperframes render`
como subproceso en esta máquina; "aws" invoca `hyperframes lambda render`
contra el stack ya desplegado (ver nexa-brief-hyperframes/aws/README.md) y
descarga el resultado con `aws s3 cp` (shell-out, igual que el resto de este
adapter — este backend no tiene un SDK de AWS nativo en Python, ver
remotion_adapter.py: ese motor tampoco lo usa, delega todo a Node).
"""

from __future__ import annotations

import asyncio
import html
import json
import re
import os
import posixpath
import shutil
import time
import zipfile
from contextlib import nullcontext
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4
from urllib.parse import parse_qs, urlsplit

import structlog

from src.adapters.recorder.infrastructure.hyperframes_audio import compute_equalizer_magnitudes
from src.config.exceptions import RecordingError
from src.config.settings import settings
from src.adapters.recorder.infrastructure.render_workspace import render_workspace
from src.adapters.recorder.infrastructure.subprocess_progress import parse_percent, run_with_progress
from src.config.template_manifest import get_template_paths
from src.core.heavy_work import finish_thread
from src.core.ports.recorder_port import RecorderPort, RecordingResult
from src.core.progress import report_step_progress

if TYPE_CHECKING:
    from src.config.niche_config import NicheConfig

logger = structlog.get_logger(__name__)

# Frame rate fijo de las composiciones portadas (declarado también como
# data-fps en su HTML) — sin variante configurable todavía, ver settings.py.
_FPS = 30

# template_id (niche_cfg.template.template_id) -> directorio de la composición
# HyperFrames, relativo a settings.hyperframes_project_dir. "01-image-bg" ->
# src/image-bg-portrait, portado y probado 2026-09-17 (ver
# docs/investigaciones/hyperframes-en-nichos-y-selector-ui.md) a partir de
# src/templates/image/01-image-bg/index.html (nexa-brief-server) — mismo
# motor de layout, ecualizador reemplazado por magnitudes precalculadas
# (ver hyperframes_audio.py). Agregar acá cuando se porte otra composición.
_COMPOSITION_BY_TEMPLATE_ID: dict[str, str] = {
    "01-image-bg": "src/image-bg-portrait",
}

# Límite de renders HyperFrames simultáneos en todo el servidor — separado del
# semáforo de Remotion y del de Playwright (ver settings.hyperframes_max_concurrent_renders).
_semaphore: asyncio.Semaphore | None = None


def _get_render_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(settings.hyperframes_max_concurrent_renders)
    return _semaphore


def render_timeout_seconds(duration_seconds: float | None) -> int:
    """Límite de un render: el fijo de settings o, si el video es largo, proporcional a su duración."""
    base = settings.hyperframes_render_timeout_seconds
    if not duration_seconds:
        return base
    return max(base, int(duration_seconds * settings.hyperframes_timeout_seconds_per_video_second))


def _local_workers() -> int:
    # Reserve CPU capacity for the API. More workers do not force a fixed CPU
    # percentage; capture and encoding have different bottlenecks.
    budget = max(1, int((os.cpu_count() or 1) * 0.8))
    try:
        available = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))
        # Keep 1 GiB available beyond an allowance of 512 MiB per worker.
        budget = min(budget, max(1, (available - 1024 * 1024) // (512 * 1024)))
    except (OSError, ValueError, StopIteration):
        pass
    return max(1, min(settings.hyperframes_workers, budget))


def _resolve_composition_dir(niche_cfg: "NicheConfig") -> Path | None:
    """`None` si el niche todavía no tiene una composición HyperFrames portada."""
    rel = _COMPOSITION_BY_TEMPLATE_ID.get(niche_cfg.template.template_id)
    if rel is None:
        return None
    return settings.hyperframes_project_dir / rel


def _resolve_template_dir(niche_cfg: "NicheConfig") -> Path | None:
    """Directorio de la plantilla HTML cruda (src/templates/<folder>/).
    Fallback genérico cuando no hay composición portada en _COMPOSITION_BY_TEMPLATE_ID."""
    paths = get_template_paths(niche_cfg.template.template_id)
    index_html = paths.get("index_html")
    return index_html.parent if index_html and index_html.exists() else None


# Plantillas de letras validadas en el path genérico con el reloj
# determinístico nb-hf-clock (src/templates/_tools/hyperframes/): cada una se
# renderizó en 16:9 y 9:16 y se comparó cuadro a cuadro contra el navegador
# (Playwright) al mismo t — ver docs/investigaciones/hyperframes-optimizacion-2026-10.md.
# Una plantilla de letras que NO está acá sigue sin HyperFrames: su letra
# depende del reloj de la página y sin validar no se sabe si sale en sincronía.
# Para sumar una: `python src/templates/_tools/hyperframes/optimize.py <id>`,
# validar (mismo doc, sección "Cómo validar una plantilla nueva") y agregarla.
# lyrics-neon: validada 2026-10-03 con su contenido por defecto, 30 s, 16:9 y
# 9:16 (output/hf-demo-lyrics-neon/): letra en sincronía en 5/12/20/28 s.
# 2026-10-04 (render_demo.py, 30 s, 16:9 y 9:16, cuadros vs lyrics.json):
# amor-impredecible, caution, collage, cristal, expediente — ver output/hf-demo-<id>/.
# 2026-10-05: lyrics-mixtas — 30 s, 16:9 y 9:16, letra sincronizada y fondo en movimiento.
# 2026-10-05: ceniza, lluvia-gris, memoria, vacio — 30 s, 16:9 y 9:16,
# letra sincronizada, audio y fondo en movimiento.
# 2026-10-05: promo-sports, promo-trendy, promo-urban — 30 s, 16:9 y 9:16,
# CTA/letra legible y fondo en movimiento.
# 2026-11-16: promo-breaking y promo-pulse — 30 s, 16:9 y 9:16, imagen y audio.
# 2026-10-05: promo-editorial — aprobada por revisión manual del usuario; 30 s,
# 16:9 y 9:16, con el corte editorial del título aceptado.
HF_VALIDATED_LYRICS_TEMPLATE_IDS: frozenset[str] = frozenset({
    "lyrics-neon",
    "lyrics-amor-impredecible",
    "lyrics-caution",
    "lyrics-collage",
    "lyrics-cristal",
    "lyrics-expediente",
    "lyrics-grunge",
    "lyrics-ceniza",
    "lyrics-lluvia-gris",
    "lyrics-memoria",
    "lyrics-vacio",
    "lyrics-mixtas",
    "lyrics-impact",
    "lyrics-latido",
    "lyrics-calado",
    "lyrics-manifiesto",
    "lyrics-mirada",
    "lyrics-night-journey",
    "lyrics-resaltado",
    "lyrics-romantic",
    "lyrics-stylish-kinetic",
    "lyrics-suave",
    "lyrics-triste",
    "lyrics-trazo",
    "lyrics-decadas",
    "lyrics-grunge-rojo",
    "lyrics-grunge-montage",
    "lyrics-hologram-worlds",
    "lyrics-rasgado",
    "lyrics-hologram",
    # commercial/ con guion sincronizado (requires_lyrics): misma regla.
    "promo-kinetic",
    "promo-dynamic",
    "promo-editorial",
    "promo-sports",
    "promo-trendy",
    "promo-urban",
    "promo-breaking",
    "promo-pulse",
})

# Marca que optimize.py deja en el <script> del reloj (data-nb-hf-clock="<hash>").
_HF_CLOCK_MARKER = "data-nb-hf-clock"


def supports_niche(niche_cfg: "NicheConfig") -> bool:
    """Niches con composición portada (_COMPOSITION_BY_TEMPLATE_ID) → path optimizado.

    El path genérico (index.html de la plantilla directo) se ofrece para
    plantillas SIN letra sincronizada y para las de letras de la whitelist
    HF_VALIDATED_LYRICS_TEMPLATE_IDS: las de letras animan con su propio reloj
    (audio.currentTime / requestAnimationFrame / timers), que la captura cuadro
    a cuadro de HyperFrames no controla — probado 2026-09-25 con
    lyrics-romantic: la letra salía varios segundos atrasada. Las de la
    whitelist llevan el reloj nb-hf-clock (optimize.py) que ata todo eso al
    tiempo del cuadro, y fueron validadas una por una."""
    if _resolve_composition_dir(niche_cfg) is not None:
        return True
    if niche_cfg.template.requires_lyrics and niche_cfg.template.template_id not in HF_VALIDATED_LYRICS_TEMPLATE_IDS:
        return False
    return _resolve_template_dir(niche_cfg) is not None


def _hyperframes_bin() -> Path:
    # node_modules/.bin/hyperframes directo, nunca `npx` — mismo motivo que
    # documenta nexa-render (overhead medido ~170s en su POC con npx).
    return settings.hyperframes_project_dir / "node_modules" / ".bin" / "hyperframes"


_EXTERNAL_URL = re.compile(r"^(?:https?:)?//", re.IGNORECASE)
_EXTERNAL_CSS = re.compile(r"(?:url\(\s*['\"]?|@import\s+(?:url\(\s*)?['\"]?)(?:https?:)?//", re.IGNORECASE)
_EXTERNAL_SCRIPT = re.compile(r"\b(?:fetch|importScripts|WebSocket|EventSource)\s*\(\s*['\"](?:https?:)?//", re.IGNORECASE)
_HTML_ASSET_TAG = re.compile(r"<(?P<tag>script|link)\b(?P<attrs>[^>]*?)>", re.IGNORECASE)
_HTML_URL_ATTR = re.compile(r"\b(?P<name>src|href)\s*=\s*(?P<quote>['\"])(?P<url>.*?)(?P=quote)", re.IGNORECASE)


def _reject_source_symlinks(root: Path) -> None:
    """Prevent copytree from dereferencing unintended files into a VPS job."""
    if root.is_symlink():
        raise RecordingError("El proyecto HyperFrames contiene enlaces simbólicos.")
    for parent, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            if (Path(parent) / name).is_symlink():
                raise RecordingError("El proyecto HyperFrames contiene enlaces simbólicos.")


def _font_requests(url: str) -> set[tuple[str, str, int]]:
    """Resolve supported Google Fonts css2 family requests to exact local faces."""
    parsed = urlsplit(url)
    if parsed.hostname != "fonts.googleapis.com" or parsed.path not in {"/css", "/css2"}:
        raise RecordingError("La hoja de fuentes externa no se puede incluir localmente.")
    families = parse_qs(parsed.query).get("family", [])
    if not families:
        raise RecordingError("La hoja de fuentes no declara una familia válida.")
    requests: set[tuple[str, str, int]] = set()
    for value in families:
        family, separator, variation = value.partition(":")
        if not separator:
            requests.add((family, "normal", 400))
            continue
        axis, marker, variants = variation.partition("@")
        if not marker or axis not in {"wght", "ital,wght"}:
            raise RecordingError("La variante de fuentes solicitada no está disponible localmente.")
        for variant in variants.split(";"):
            parts = variant.split(",")
            if axis == "wght" and len(parts) == 1 and parts[0].isdigit():
                requests.add((family, "normal", int(parts[0])))
            elif axis == "ital,wght" and len(parts) == 2 and parts[0] in {"0", "1"} and parts[1].isdigit():
                requests.add((family, "italic" if parts[0] == "1" else "normal", int(parts[1])))
            else:
                raise RecordingError("La variante de fuentes solicitada no está disponible localmente.")
    return requests


def _localize_known_assets(site_dir: Path) -> None:
    """Stage known JS/font dependencies beside the private composition."""
    dependency_dir = site_dir / "_nexa_dependencies"
    if dependency_dir.exists():
        raise RecordingError("El nombre de recursos temporales de HyperFrames ya está en uso.")
    requested_fonts: set[tuple[str, str, int]] = set()
    requires_gsap = False
    replacements: list[tuple[Path, str]] = []

    for path in site_dir.rglob("*"):
        if path.is_symlink():
            raise RecordingError("El proyecto HyperFrames contiene un enlace simbólico.")
        if not path.is_file() or path.suffix.lower() not in {".html", ".htm"}:
            continue
        original = path.read_text(encoding="utf-8", errors="replace")
        relative_root = posixpath.relpath(dependency_dir.as_posix(), path.parent.as_posix())

        def replace_tag(match: re.Match[str]) -> str:
            nonlocal requires_gsap
            attribute = _HTML_URL_ATTR.search(match.group("attrs"))
            if not attribute:
                return match.group(0)
            tag = match.group("tag").lower()
            url = html.unescape(attribute.group("url"))
            parsed = urlsplit(url if not url.startswith("//") else "https:" + url)
            replacement: str | None = None
            if tag == "link" and attribute.group("name").lower() == "href" and parsed.hostname == "fonts.googleapis.com":
                if parsed.path in {"", "/"} and re.search(r"\b(?:preconnect|dns-prefetch)\b", match.group("attrs"), re.I):
                    return ""
                requested_fonts.update(_font_requests(parsed.geturl()))
                replacement = f"{relative_root}/fonts.css"
            elif tag == "script" and attribute.group("name").lower() == "src" and parsed.hostname == "cdn.jsdelivr.net" and parsed.path in {
                "/npm/gsap@3/dist/gsap.min.js", "/npm/gsap@3.15.0/dist/gsap.min.js",
            }:
                requires_gsap = True
                replacement = f"{relative_root}/gsap.min.js"
            if replacement is None:
                return match.group(0)
            attrs = match.group("attrs")
            attrs = attrs[:attribute.start("url")] + replacement + attrs[attribute.end("url"):]
            return f"<{match.group('tag')}{attrs}>"

        rewritten = _HTML_ASSET_TAG.sub(replace_tag, original)
        if rewritten != original:
            replacements.append((path, rewritten))

    if requested_fonts:
        # A config may override the font families in the HTML link at runtime.
        # Include those explicitly requested faces as well, or fail early.
        for config_file in site_dir.rglob("config.json"):
            try:
                config = json.loads(config_file.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            def inspect(value: object) -> None:
                if isinstance(value, dict):
                    for key, item in value.items():
                        if key == "googleUrl" and isinstance(item, str) and item:
                            requested_fonts.update(_font_requests(item))
                        else:
                            inspect(item)
                elif isinstance(value, list):
                    for item in value:
                        inspect(item)
            inspect(config)

    if not requested_fonts and not requires_gsap:
        return
    dependency_dir.mkdir(mode=0o700)
    if requires_gsap:
        source = settings.hyperframes_project_dir / "vendor" / "gsap.min.js"
        if not source.is_file():
            raise RecordingError("Falta GSAP local para este proyecto HyperFrames.")
        shutil.copyfile(source, dependency_dir / "gsap.min.js")

    if requested_fonts:
        font_dir = settings.templates_dir / "nodemotion" / "assets" / "fonts"
        try:
            index = json.loads((font_dir / "index.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RecordingError("Falta el catálogo local de fuentes para HyperFrames.") from exc
        fonts_dest = dependency_dir / "fonts"
        fonts_dest.mkdir(mode=0o700)
        rules = []
        for family, style, weight in sorted(requested_fonts):
            match = next((entry for entry in index.values() if entry.get("family") == family and entry.get("style") == style and entry.get("weight") == weight), None)
            if match is None:
                raise RecordingError(f"Falta la fuente local solicitada: {family} {style} {weight}.")
            filename = match.get("file", "")
            license_name = Path(urlsplit(match.get("license", "")).path).parent.name + "-LICENSE.txt"
            if not filename or Path(filename).name != filename or Path(license_name).name != license_name:
                raise RecordingError("El catálogo local contiene una ruta de fuente inválida.")
            source, license_path = font_dir / filename, font_dir / license_name
            if not source.is_file() or not license_path.is_file():
                raise RecordingError(f"Faltan los archivos o la licencia de la fuente local: {family}.")
            shutil.copyfile(source, fonts_dest / filename)
            shutil.copyfile(license_path, fonts_dest / license_name)
            safe_family = family.replace("\\", "\\\\").replace("'", "\\'")
            rules.append(f"@font-face {{ font-family: '{safe_family}'; font-style: {style}; font-weight: {weight}; src: url('fonts/{filename}') format('truetype'); font-display: block; }}")
        (dependency_dir / "fonts.css").write_text("\n".join(rules) + "\n", encoding="utf-8")
    for path, content in replacements:
        path.write_text(content, encoding="utf-8")


class _StaticAssetCheck(HTMLParser):
    """Detect common literal network dependencies in HTML; JS may be dynamic."""

    def __init__(self) -> None:
        super().__init__()
        self.in_style = False
        self.external = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self.in_style = tag == "style" or self.in_style
        for name, value in attrs:
            if not value:
                continue
            name = name.lower()
            is_resource = (
                (name == "src" and tag in {"script", "img", "video", "audio", "source", "iframe", "embed"})
                or (name == "href" and tag == "link")
                or (name == "poster" and tag == "video")
                or (name == "data" and tag == "object")
            )
            if (is_resource and _EXTERNAL_URL.match(value.strip())) or (name == "style" and _EXTERNAL_CSS.search(value)):
                self.external = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style":
            self.in_style = False

    def handle_data(self, data: str) -> None:
        if (self.in_style and _EXTERNAL_CSS.search(data)) or _EXTERNAL_SCRIPT.search(data):
            self.external = True


def _package_site(site_dir: Path, package_path: Path) -> None:
    """Pack only this render's staged files, without following symbolic links."""
    if not (site_dir / "index.html").is_file():
        raise RecordingError("El proyecto HyperFrames no contiene index.html.")
    _localize_known_assets(site_dir)
    # ZIP_STORED avoids a large CPU spike and avoids triggering the worker's
    # compression-ratio guard for legitimate, repetitive JSON or media data.
    fd = os.open(package_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "wb") as output, zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
            for parent, directories, files in os.walk(site_dir, followlinks=False):
                parent_path = Path(parent)
                directories.sort()
                for name in directories:
                    if (parent_path / name).is_symlink():
                        raise RecordingError("El proyecto HyperFrames contiene un enlace simbólico.")
                for name in sorted(files):
                    path = parent_path / name
                    if path.is_symlink() or not path.is_file():
                        raise RecordingError("El proyecto HyperFrames contiene un archivo no admitido.")
                    if path.suffix.lower() in {".html", ".htm", ".css", ".js", ".mjs"}:
                        text = path.read_text(encoding="utf-8", errors="replace")
                        if path.suffix.lower() in {".html", ".htm"}:
                            check = _StaticAssetCheck()
                            check.feed(text)
                            external = check.external
                        else:
                            external = bool(_EXTERNAL_CSS.search(text) or _EXTERNAL_SCRIPT.search(text))
                        if external:
                            raise RecordingError(
                                "El proyecto HyperFrames necesita recursos externos. "
                                "Agrégalos al proyecto antes de renderizar en el VPS privado."
                            )
                    archive.write(path, arcname=path.relative_to(site_dir).as_posix())
    except BaseException:
        package_path.unlink(missing_ok=True)
        raise


@dataclass(frozen=True)
class _RenderPass:
    """Una pasada del CLI: un tamaño de salida, uno o más formatos que la comparten."""

    width: int  # tamaño de SALIDA (píxeles del mp4)
    height: int
    scale: int  # deviceScaleFactor: la composición mide width/scale × height/scale en CSS px
    filenames: tuple[str, ...]  # el primero se renderiza, el resto son hardlinks

    @property
    def css_width(self) -> int:
        return self.width // self.scale

    @property
    def css_height(self) -> int:
        return self.height // self.scale

    @property
    def resolution_flag(self) -> str | None:
        return _RESOLUTION_PRESETS.get((self.width, self.height)) if self.scale > 1 else None


# Presets de `hyperframes render --resolution` (supersampling con
# deviceScaleFactor entero; el CLI no acepta tamaños arbitrarios).
_RESOLUTION_PRESETS: dict[tuple[int, int], str] = {(1080, 1920): "portrait", (1920, 1080): "landscape"}


def _render_passes(niche_cfg: "NicheConfig", *, supersample: bool = True) -> list[_RenderPass]:
    """Path genérico: una pasada por tamaño de formato declarado en niches.json.

    Cada formato se renderiza a su propio tamaño (el layout de la plantilla es
    responsive: un 9:16 recortado o reusado del 16:9 corta la letra). Un 9:16
    con use_device_viewport (todos los de letras) se compone en un viewport de
    celular — la mitad del tamaño de salida en CSS px, capturado a
    deviceScaleFactor 2 —: así los detalles en px (glow, trazos, grano) guardan
    la proporción de un celular real como en la grabación Playwright, pero sin
    su reescalado: la imagen se rasteriza nativa a 1080×1920. `supersample=False`
    (render en AWS Lambda, cuyo CLI no tiene --resolution) compone a tamaño de
    salida con deviceScaleFactor 1."""
    groups: dict[tuple[int, int, int], list[str]] = {}
    for fmt in niche_cfg.video.formats:
        scale = (
            2
            if supersample
            and fmt.use_device_viewport and fmt.aspect_ratio == "9:16" and (fmt.width, fmt.height) in _RESOLUTION_PRESETS
            else 1
        )
        groups.setdefault((fmt.width, fmt.height, scale), []).append(fmt.output_filename)
    if not groups:
        groups[(1920, 1080, 1)] = ["youtube_video.mp4"]
    # 16:9 primero: es el formato obligatorio (RecordingResult.youtube_path)
    ordered = sorted(groups.items(), key=lambda kv: kv[0][0] < kv[0][1])
    return [_RenderPass(w, h, sc, tuple(names)) for (w, h, sc), names in ordered]


def _prepare_generic_html(html: str, rp: _RenderPass, duration_seconds: int, audio_filename: str) -> str:
    """index.html de la plantilla → composición HyperFrames (raíz = <body>)."""
    # HyperFrames toma tamaño/duración del elemento raíz con
    # data-composition-id + data-width/height (ver htmlBundler de
    # @hyperframes/core); sin eso renderiza en su default vertical.
    # Se usa <body> como raíz: la plantilla ocupa toda la ventana.
    # data-no-timeline: la plantilla no registra window.__timelines (anima con
    # rAF/CSS); sin la marca el engine espera 45 s por un timeline que nunca
    # llega, en cada worker, antes del primer cuadro (medido 2026-10-01).
    root_attrs = (
        f' data-composition-id="root" data-start="0" data-width="{rp.css_width}" '
        f'data-height="{rp.css_height}" data-duration="{duration_seconds}" data-fps="{_FPS}" data-no-timeline'
    )
    mix = ""
    if _HF_CLOCK_MARKER in html:
        # Plantilla optimizada: su propio <audio> queda bajo el reloj virtual
        # (nb-hf-clock le quita los data-start que inyecta el compilador, para
        # que el runtime no lo pause ni lo mezcle). La pista que HyperFrames
        # mezcla con ffmpeg es esta, estática y alineada a t=0 — el mismo
        # instante en que el reloj arranca la canción de la plantilla.
        mix = (
            f'\n<audio id="nb-hf-mix" data-nb-hf-mix src="{audio_filename}" data-start="0" '
            f'data-duration="{duration_seconds}" data-volume="1" preload="auto"></audio>'
        )
    html = re.sub(r"(<body\b[^>]*?)>", lambda m: m.group(1) + root_attrs + ">" + mix, html, count=1)
    # Ajustar src de audio (la plantilla declara song.mp3)
    return html.replace('src="song.mp3"', f'src="{audio_filename}"')


class HyperframesAdapter(RecorderPort):
    """Invoca el CLI `hyperframes` (nexa-brief-hyperframes) como subproceso Node."""

    async def record(
        self,
        html_path: Path,
        audio_path: Path,
        output_dir: Path,
        duration_seconds: int,
        niche_cfg: "NicheConfig | None" = None,
        render_target: str | None = None,
    ) -> RecordingResult:
        effective_render_target = settings.effective_hyperframes_target(render_target)
        if niche_cfg is None:
            raise RecordingError("HyperframesAdapter requiere niche_cfg (necesita template.template_id).")
        if effective_render_target not in {"local", "aws", "vps"}:
            raise RecordingError(f"Destino HyperFrames no admitido: {effective_render_target!r}.")

        composition_dir = _resolve_composition_dir(niche_cfg)
        if effective_render_target == "vps" and composition_dir is not None:
            _reject_source_symlinks(composition_dir)

        bin_path = _hyperframes_bin()
        if effective_render_target != "vps" and not bin_path.exists():
            raise RecordingError(
                f"HyperframesAdapter: no se encontró el binario en {bin_path} — "
                "¿corrió `npm install` en nexa-brief-hyperframes?"
            )

        video_format = niche_cfg.get_16x9_format()
        output_filename = video_format.output_filename if video_format else "youtube_video.mp4"
        youtube_path = output_dir / output_filename

        if effective_render_target == "aws":
            if not settings.hyperframes_aws_stack_name:
                raise RecordingError(
                    "HyperframesAdapter: render_target='aws' pero falta "
                    "HYPERFRAMES_AWS_STACK_NAME — correr `hyperframes lambda deploy` primero "
                    "(ver nexa-brief-hyperframes/aws/README.md)."
                )
            if not settings.hyperframes_aws_bucket:
                raise RecordingError(
                    "HyperframesAdapter: render_target='aws' pero falta HYPERFRAMES_AWS_BUCKET "
                    "(nombre del bucket S3 del stack, ver Outputs de `hyperframes lambda deploy`)."
                )

        # El audio acompaña a config/lyrics en assets/ para jobs v2 nuevos.
        input_dir = audio_path.parent if (audio_path.parent / "config.json").is_file() else html_path.parent
        marker_path = html_path.parent / ".nodemotion-render.json"
        marker = json.loads(marker_path.read_text(encoding="utf-8")) if marker_path.is_file() else {}
        native_urls = marker.get("data_urls") or {}
        if native_urls:
            input_dir = (html_path.parent / native_urls["config"]).parent
        config_path = input_dir / "config.json"
        bg_source = (html_path.parent / native_urls["background"] if native_urls.get("background")
                     else input_dir / niche_cfg.template.media_src_filename)
        needs_media = niche_cfg.template.requires_image or niche_cfg.template.requires_video
        if native_urls.get("background") and not bg_source.is_file():
            raise RecordingError(f"HyperframesAdapter: falta el fondo del proyecto {bg_source}.")
        # Native NodeMotion assets were already validated and materialized from
        # their exact URLs; a generic bg.jpg filename is not necessarily used.
        if not bg_source.exists() and (composition_dir is not None or (needs_media and not native_urls)):
            raise RecordingError(f"HyperframesAdapter: falta la imagen de fondo {bg_source}.")

        logger.info(
            "hyperframes_render_start",
            engine_target=effective_render_target,
            composition_dir=str(composition_dir),
            output=str(youtube_path),
            duration_seconds=duration_seconds,
        )

        if composition_dir is None:
            # ── Path genérico: usa el index.html de src/templates/ directo ──────
            # Funciona para TODAS las plantillas sin necesidad de portarlas a una
            # composición HyperFrames dedicada; las de letras además necesitan el
            # reloj nb-hf-clock (ver supports_niche). Una pasada por tamaño de
            # formato (ver _render_passes). El EQ en vivo de las plantillas sin
            # reloj usa WebAudio (headless = barras silenciosas); para EQ
            # precalculado hay que portar la composición.
            template_dir = (html_path.parent if (html_path.parent / ".nodemotion-render.json").is_file()
                            else _resolve_template_dir(niche_cfg))
            if template_dir is None:
                raise RecordingError(
                    f"HyperframesAdapter: no hay index.html para "
                    f"template_id={niche_cfg.template.template_id!r}."
                )
            if effective_render_target == "vps":
                _reject_source_symlinks(template_dir)
            passes = _render_passes(niche_cfg, supersample=effective_render_target != "aws")
            pass_seconds: list[float] = []
            report_step_progress(0.0)  # waiting for the render slot is not progress
            with render_workspace(output_dir, "hyperframes") as workspace:
                staged = []
                async with (nullcontext() if effective_render_target == "vps" else _get_render_semaphore()):
                    for i, rp in enumerate(passes):
                        pass_dir = workspace / str(i)
                        pass_dir.mkdir()
                        site_dir = pass_dir / "site"
                        self._stage_generic_site(
                            site_dir, template_dir, input_dir, audio_path, bg_source, rp, duration_seconds
                        )
                        t0 = time.monotonic()
                        staged_output = pass_dir / Path(rp.filenames[0]).name
                        await self._render(
                            bin_path, site_dir, staged_output, effective_render_target,
                            output_dir.name, resolution=rp.resolution_flag, progress_span=(i, len(passes)),
                            duration_seconds=duration_seconds,
                        )
                        staged.append((rp, staged_output))
                        pass_seconds.append(round(time.monotonic() - t0, 1))
                # Publish only once every render pass succeeded.
                for rp, staged_output in staged:
                    os.replace(staged_output, output_dir / rp.filenames[0])
                    for alias in rp.filenames[1:]:
                        alias_path = output_dir / alias
                        alias_path.unlink(missing_ok=True)
                        alias_path.hardlink_to(output_dir / rp.filenames[0])
            if not youtube_path.exists():
                # el nicho no declara 16:9: el primer formato hace de "youtube"
                youtube_path = output_dir / passes[0].filenames[0]
            stats_extra: dict = {"passes": [f"{rp.width}x{rp.height}@{rp.scale}x" for rp in passes],
                                 "pass_seconds": pass_seconds}
        else:
            # ── Path portado: composición HyperFrames dedicada ───────────────────
            # data-duration y los src de <img>/<audio> se sustituyen como texto
            # plano en el HTML estático, NO vía variables en runtime — confirmado
            # con spikes (ver docstring del módulo): el "compile" del CLI (fonts,
            # descubrimiento de assets de media) lee el HTML tal cual está en
            # disco, antes de que corra ningún script. `getVariables()` en
            # runtime sí funciona para CONTENIDO (texto/colores/arrays — no
            # requieren pre-extracción), pero no para qué archivo es cada media.
            if not config_path.exists():
                raise RecordingError(
                    f"HyperframesAdapter: falta config.json en {output_dir} "
                    "(¿corrió html_generator antes de este stage?)."
                )
            with render_workspace(output_dir, "hyperframes") as workspace:
                site_dir = workspace / "site"
                shutil.copytree(composition_dir, site_dir)
                shutil.copy(bg_source, site_dir / bg_source.name)
                shutil.copy(audio_path, site_dir / audio_path.name)

                index_path = site_dir / "index.html"
                index_path.write_text(
                    index_path.read_text(encoding="utf-8")
                    .replace("{{DURATION}}", str(duration_seconds))
                    .replace("{{BG_SRC}}", bg_source.name)
                    .replace("{{AUDIO_SRC}}", audio_path.name),
                    encoding="utf-8",
                )

                # Ecualizador: magnitudes precalculadas por frame en vez de
                # AnalyserNode en vivo (ver hyperframes_audio.py) — mismo problema
                # que ya resolvió la versión Remotion de este template con
                # @remotion/media-utils, sin equivalente JS instalado acá.
                eq_magnitudes = compute_equalizer_magnitudes(audio_path, duration_seconds, fps=_FPS)
                variables = {
                    "config": json.loads(config_path.read_text(encoding="utf-8")),
                    "eqMagnitudes": eq_magnitudes,
                }
                (site_dir / "_hyperframes_variables.json").write_text(json.dumps(variables), encoding="utf-8")

                report_step_progress(0.0)  # waiting for the render slot is not progress
                async with (nullcontext() if effective_render_target == "vps" else _get_render_semaphore()):
                    await self._render(
                        bin_path, site_dir, workspace / youtube_path.name, effective_render_target, output_dir.name,
                        duration_seconds=duration_seconds,
                    )
                os.replace(workspace / youtube_path.name, youtube_path)
            stats_extra = {}

        logger.info("hyperframes_render_done", output=str(youtube_path))

        # Formatos que no salieron de una pasada propia (path portado: solo
        # produce 16:9) publican el mismo archivo vía hardlink — packager exige
        # un archivo físico por VideoFormat.output_filename.
        for fmt in niche_cfg.video.formats:
            fmt_path = output_dir / fmt.output_filename
            if fmt_path == youtube_path or fmt_path.exists():
                continue
            fmt_path.hardlink_to(youtube_path)

        reels_format = niche_cfg.get_9x16_format()
        reels_path = (output_dir / reels_format.output_filename) if reels_format else youtube_path
        tiktok_path = reels_path if niche_cfg.video.generate_tiktok_clip else None

        return RecordingResult(
            youtube_path=youtube_path,
            reels_path=reels_path,
            tiktok_path=tiktok_path,
            stats={
                "engine": "hyperframes",
                "engine_target": effective_render_target,
                "composition_dir": str(composition_dir),
                "duration_seconds": duration_seconds,
                **stats_extra,
            },
        )

    @staticmethod
    def _stage_generic_site(
        site_dir: Path,
        template_dir: Path,
        output_dir: Path,
        audio_path: Path,
        bg_source: Path,
        rp: _RenderPass,
        duration_seconds: int,
    ) -> None:
        """Directorio efímero de una pasada: plantilla + datos del job."""
        if site_dir.exists():
            shutil.rmtree(site_dir)
        shutil.copytree(template_dir, site_dir)
        if bg_source.exists():
            shutil.copy(bg_source, site_dir / bg_source.name)
        shutil.copy(audio_path, site_dir / audio_path.name)
        # Datos del job que la plantilla pide por fetch() relativo — sin
        # lyrics.json, loadLyrics() devuelve [] y el video sale sin letra.
        for data_file in ("config.json", "lyrics.json", "manifest.json"):
            if (output_dir / data_file).exists():
                shutil.copy(output_dir / data_file, site_dir / data_file)
        # Las entradas de usuario se referencian como assets/inputs/... dentro
        # del config, y deben estar presentes también en el sitio efímero.
        extra_assets = output_dir / "assets"
        if extra_assets.is_dir() and not extra_assets.is_symlink():
            def ignore_links(directory, names):
                return [name for name in names if (Path(directory) / name).is_symlink()]
            shutil.copytree(extra_assets, site_dir / "assets", dirs_exist_ok=True, ignore=ignore_links)
        index_path = site_dir / "index.html"
        index_path.write_text(
            _prepare_generic_html(index_path.read_text(encoding="utf-8"), rp, duration_seconds, audio_path.name),
            encoding="utf-8",
        )
        (site_dir / "_hyperframes_variables.json").write_text("{}", encoding="utf-8")

    async def _render(
        self,
        bin_path: Path,
        site_dir: Path,
        dest_path: Path,
        render_target: str,
        job_id: str,
        *,
        resolution: str | None = None,
        progress_span: tuple[int, int] = (0, 1),
        duration_seconds: float | None = None,
    ) -> None:
        """Corre el CLI sobre site_dir y deja el mp4 en dest_path (borra site_dir al terminar)."""
        # Puppeteer searches ancestor package.json files when imported. Keep
        # configuration local to this temporary render, independent of HOME.
        (site_dir / ".puppeteerrc.json").write_text("{}", encoding="utf-8")
        variables_path = site_dir / "_hyperframes_variables.json"
        if render_target == "vps":
            profiles = {"draft": "draft", "standard": "looks", "high": "delivery"}
            profile = profiles.get(settings.hyperframes_quality)
            package_path = site_dir.parent / f"_hyperframes_package_{uuid4().hex}.zip"
            done, total = progress_span
            last_status: tuple[str | None, str | None, str | None] | None = None

            def on_status(status: dict) -> None:
                nonlocal last_status
                current = (status.get("state"), status.get("phase"), status.get("progress"))
                if current != last_status:
                    logger.info("hyperframes_vps_status", state=current[0], phase=current[1], progress=current[2], pass_number=done + 1, total_passes=total)
                    last_status = current

            try:
                if profile is None:
                    raise RecordingError("La calidad de HyperFrames no está admitida por el VPS.")
                from src.adapters.private_media.client import PrivateMediaClient

                await finish_thread(_package_site, site_dir, package_path)
                await PrivateMediaClient().render(
                    package_path,
                    dest_path,
                    quality=profile,
                    resolution=resolution,
                    timeout=render_timeout_seconds(duration_seconds),
                    on_status=on_status,
                )
                if not dest_path.is_file() or dest_path.stat().st_size == 0:
                    raise RecordingError("El VPS no devolvió un video válido.")
                # The worker reports its phase, but does not report frame
                # percentages. Advance only after a pass has been downloaded.
                report_step_progress((done + 1) / total)
            finally:
                package_path.unlink(missing_ok=True)
                shutil.rmtree(site_dir, ignore_errors=True)
            return
        output_key = None
        if render_target == "aws":
            output_key = f"renders/nexa-brief/{job_id}/{dest_path.name}"
            cmd = [
                str(bin_path),
                "lambda",
                "render",
                ".",
                f"--stack-name={settings.hyperframes_aws_stack_name}",
                f"--region={settings.hyperframes_aws_region}",
                "--format=mp4",
                "--codec=h264",
                f"--chunk-size={settings.hyperframes_aws_chunk_size}",
                f"--max-parallel-chunks={settings.hyperframes_aws_max_parallel_chunks}",
                f"--execution-name={f'nexa-{job_id}-{dest_path.stem}'[:80]}",
                f"--output-key={output_key}",
                f"--variables-file={variables_path}",
                "--wait",
                "--json",
            ]
        else:
            workers = _local_workers()
            cmd = [
                str(bin_path),
                "render",
                ".",
                f"--output={dest_path}",
                f"--workers={workers}",
                f"--quality={settings.hyperframes_quality}",
                f"--variables-file={variables_path}",
            ]
            if resolution:
                cmd.append(f"--resolution={resolution}")
            cmd.append("--low-memory-mode" if workers == 1 else "--no-low-memory-mode")
            if (os.cpu_count() or 1) <= 4:
                # The integrated-GPU host's automatic browser probe can fail
                # before capture. Use the CLI's supported software/safe path.
                cmd.append("--no-browser-gpu")

        # Con varias pasadas, el progreso del paso se reparte entre ellas.
        done, total = progress_span

        def parse_progress(line: str) -> float | None:
            plain = re.sub(r"\x1b\[[0-9;]*m", "", line)
            if re.search(r"✗\s+Render failed", plain):
                raise RecordingError(f"HyperFrames render failed: {plain[-500:]}")
            fraction = parse_percent(line)
            return None if fraction is None else (done + fraction) / total

        timeout = render_timeout_seconds(duration_seconds)
        try:
            try:
                result = await run_with_progress(
                    cmd,
                    cwd=site_dir,
                    timeout=timeout,
                    parse_progress=parse_progress,
                )
            except asyncio.TimeoutError:
                raise RecordingError(
                    f"HyperFrames render timed out after {timeout}s "
                    f"(site_dir={site_dir})"
                )
        finally:
            shutil.rmtree(site_dir, ignore_errors=True)

        if result.returncode != 0:
            err = (result.stderr_tail or result.stdout_tail)[-500:] or "no output"
            logger.error("hyperframes_render_failed", returncode=result.returncode, stderr_tail=err)
            raise RecordingError(f"HyperFrames render failed (exit {result.returncode}): {err}")

        if render_target == "aws":
            assert output_key is not None  # set unconditionally in the aws branch above
            await self._download_from_s3(output_key, dest_path)

        if not dest_path.exists():
            raise RecordingError(f"HyperFrames render exited 0 pero {dest_path} no fue creado")

    async def _download_from_s3(self, output_key: str, dest_path: Path) -> None:
        cmd = [
            "aws",
            "s3",
            "cp",
            f"s3://{settings.hyperframes_aws_bucket}/{output_key}",
            str(dest_path),
            f"--region={settings.hyperframes_aws_region}",
        ]
        result = await run_with_progress(cmd, cwd=Path.cwd(), timeout=None, parse_progress=lambda _: None)
        if result.returncode != 0:
            err = result.stderr_tail[-500:] or "no stderr"
            raise RecordingError(f"HyperFrames: fallo al descargar resultado de S3 (exit {result.returncode}): {err}")
