"""Créditos completos junto a los archivos de cada publicación."""
from __future__ import annotations

import os
import tempfile

from src.config.media_paths import image_key


def write_resources_document(service, record):
    # Reutiliza la validación de rutas y el perfil activo del almacén de medios.
    sample = image_key(record.editorial.category_id, record.post_id, record.publication_id, "resource")
    key = "/".join(sample.split("/")[:3] + ["RESOURCES.md"])
    path = service.media._path(key)
    lines = ["# Recursos y fuentes", "", f"Publicación: {record.editorial.title}", ""]
    for slide in record.technical.composition_plan.slides:
        lines.extend([f"## {slide.slide_id}", ""])
        for media in slide.media:
            lines.extend([f"- Imagen: {media.author}", f"- Licencia: {media.license_id}",
                          f"- Enlace de licencia: {media.license_url}", f"- Recurso original: {media.url}",
                          f"- Cambios: {media.changes}"])
        for claim in slide.claim_refs:
            source = next((s for s in record.editorial.sources if s.source_id == claim.source_id), None)
            lines.append(f"- Fuente: {source.title if source else claim.source_id} — {claim.url} ({claim.locator})")
        lines.append("")
    content = "\n".join(lines).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    service.media._path(key)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("RESOURCES.md ya existe con contenido diferente")
        return path
    fd, name = tempfile.mkstemp(prefix=".recursos-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content)
        try:
            os.link(name, path)
        except FileExistsError:
            if path.read_bytes() != content:
                raise ValueError("RESOURCES.md ya existe con contenido diferente")
    finally:
        os.unlink(name)
    return path
