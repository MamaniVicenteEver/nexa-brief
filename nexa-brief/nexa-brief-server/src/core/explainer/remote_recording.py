"""Send a native, seekable player to the private recording worker."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
import math
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from zipfile import ZIP_STORED, ZipFile

from src.adapters.private_media.client import PrivateMediaClient
from src.config.content_paths import resolve_content_key
from src.config.settings import settings

MARKER = "_nexa_recording.json"
BUNDLED = "/api/v1/explainer/files/bundled/"
PLAYER_FILES = {".js", ".mjs", ".css", ".json", ".svg", ".png", ".jpg", ".jpeg",
                ".webp", ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".woff", ".woff2", ".ttf"}
FONTS = {
    "Anton": "nodemotion/assets/fonts/anton-normal-400.ttf",
    "Archivo Black": "nodemotion/assets/fonts/archivo-black-normal-400.ttf",
    "DM Sans": "nodeatlas/atlas-en-movimiento/assets/fonts/versiones/DMSans.ttf",
}


def _write_package(destination, folder, audio, config_override, options, *, composition=None):
    html = (folder / "index.html").read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BUNDLED) + r"([\w./-]+)")
    relative_pattern = re.compile(r'["\']((?:\.\.?/)+[\w./-]+)["\']')
    direct_refs = set(pattern.findall(html))
    dependencies = set()
    with ZipFile(destination, "w", compression=ZIP_STORED) as archive:
        added = set()

        def add(path, key):
            if key not in added and path.is_file() and not path.is_symlink():
                archive.write(path, key)
                added.add(key)
                if path.suffix in {".json", ".js", ".mjs", ".css"}:
                    source = path.read_text(encoding="utf-8")
                    dependencies.update(pattern.findall(source))
                    for link in relative_pattern.findall(source):
                        uri = urljoin("/" + key, link)
                        if uri.startswith(BUNDLED):
                            dependencies.add(uri.removeprefix(BUNDLED))

        def add_assets(root, prefix):
            for item in sorted(root.rglob("*")):
                if item.suffix.lower() in PLAYER_FILES and item.resolve().is_relative_to(root.resolve()):
                    add(item, prefix + item.relative_to(root).as_posix())

        if "fonts.googleapis.com/css2?family=Anton&family=Archivo+Black&family=DM+Sans" in html:
            css = []
            for index, (family, source) in enumerate(FONTS.items()):
                key = f"_fonts/{index}.ttf"
                source = settings.templates_dir / source
                if not source.is_file():
                    raise ValueError(f"Falta la fuente local {family}")
                add(source, key)
                weight = "100 1000" if family == "DM Sans" else "400"
                css.append(f"@font-face{{font-family:'{family}';src:url('/{key}');font-weight:{weight};}}")
            html = re.sub(r'<link\b[^>]*href="https://fonts\.googleapis\.com/[^"]+"[^>]*>',
                          lambda _: "<style>" + "".join(css) + "</style>", html)

        if config_override:
            original, replacement = config_override
            add(replacement, original.relative_to(folder).as_posix())
            add_assets(replacement.parent, replacement.parent.relative_to(folder).as_posix() + "/")
        add_assets(folder / "assets", "assets/")
        if audio is not None:
            add(audio, "_recording_audio" + audio.suffix)
            options["audio"] = "_recording_audio" + audio.suffix
        for ref in sorted(direct_refs):
            source = resolve_content_key("bundled/" + ref)
            if not source.is_file():
                raise ValueError("Falta un recurso del reproductor")
            add_assets(source.parent, BUNDLED.lstrip("/") + ref.rsplit("/", 1)[0] + "/")
            add(source, BUNDLED.lstrip("/") + ref)
        checked = set(direct_refs)
        while pending := dependencies - checked:
            for ref in sorted(pending):
                if Path(ref).suffix.lower() not in PLAYER_FILES:
                    continue
                try:
                    source = resolve_content_key("bundled/" + ref)
                except (OSError, ValueError):
                    continue
                add(source, BUNDLED.lstrip("/") + ref)
            checked.update(pending)
        if composition is None:
            archive.writestr(MARKER, json.dumps(options))
        else:
            from src.core.explainer.hyperframes_player import composition_html

            html = composition_html(html, audio=options.get("audio"), query=options.get("query", {}), **composition)
        archive.writestr("index.html", html)


async def record(video_id, seconds, formats, notify, output_dir, edition_path, cards):
    from src.core.explainer.catalog import get_video
    from src.core.explainer.recorder import render_filename
    from src.config.content_paths import content_key
    from src.core.schedule import recovery
    from src.templates._tools.nodemotion.promo.compiler.render_promo import render_inputs

    video = get_video(video_id)
    if video is None or output_dir is None:
        raise ValueError("No se pudo resolver la grabación remota del perfil")
    page = content_key(video.path / "index.html")
    edition = (Path(edition_path) / "edition.json") if edition_path else None
    folder, config, audio, native = render_inputs(page, edition)
    if config.get("engine") == "stencil":
        raise ValueError("El motor Stencil aún no admite grabación en el VPS")
    query = {}
    if native:
        query.update(edition=native["locale"], revision=native["revision"])
    if cards:
        query.update(cards.query())
    options = {"version": 1, "seconds": seconds, "query": query,
               "portrait_player": video.design == "cara-a-cara"}
    use_hyperframes = video.design == "cara-a-cara" and not cards and native is None and formats == ("9x16",)
    assignment = recovery.attempt.get()
    if assignment and not use_hyperframes:
        raise ValueError("La recuperación requiere un video Cara a Cara en 9:16 compatible con HyperFrames.")
    if use_hyperframes and (not video.duration_seconds or not math.isfinite(video.duration_seconds)):
        raise ValueError("No se conoce la duración de la composición Cara a Cara")
    client = PrivateMediaClient()
    with TemporaryDirectory(prefix="nexa-remote-recording-") as tmp:
        package = Path(tmp) / "recording.zip"
        composition = None
        if use_hyperframes:
            duration = min(seconds or video.duration_seconds, video.duration_seconds)
            composition = {"duration": duration, "width": 1080, "height": 1920}
        if not assignment or not assignment.resume_only:
            await asyncio.to_thread(_write_package, package, folder, audio,
                                    native["config_override"] if native else None, options, composition=composition)
        for index, fmt in enumerate(formats, 1):
            notify(f"@@format {fmt} {index} {len(formats)}")

            def on_status(status):
                progress = float(status.get("progress") or 0)
                notify(f"@@progress {int(progress)} 100")

            await client.render(
                None if assignment and assignment.resume_only else package,
                output_dir / render_filename(video_id, fmt, seconds),
                quality="delivery", resolution={"9x16": "portrait", "16x9": "landscape"}[fmt],
                timeout=settings.nexa_private_media_timeout_seconds, on_status=on_status, verify_video=True,
                attempt_id=assignment.id if assignment else None,
                deadline_epoch=int(assignment.deadline.timestamp()) if assignment else None,
                resume_only=assignment.resume_only if assignment else False,
            )
