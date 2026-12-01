"""Catálogo de paquetes de diseño para publicaciones de imagen."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

from .agent_flow import ImageFlow, load_image_flow, load_stage_prompt
from .profiles import IMAGE_FORMATS

_ID = re.compile(r"[a-z][a-z0-9_-]{0,127}\Z")


@dataclass(frozen=True)
class ImageDesign:
    root: Path
    manifest: dict[str, Any]
    flow: ImageFlow

    def stage_prompt(self, stage_id: str) -> str:
        return load_stage_prompt(self.root, self.flow.stage(stage_id))

    def skill(self) -> str:
        path = self.root / "SKILL.md"
        if path.is_symlink():
            raise ValueError("La guía del diseño no puede ser un enlace simbólico")
        content = path.read_text(encoding="utf-8").strip()
        if not content or len(content) > 30_000:
            raise ValueError("La guía del diseño está vacía o es demasiado extensa")
        return content

    def public_dict(self) -> dict[str, Any]:
        return {key: self.manifest[key] for key in (
            "id", "name", "category", "content_kind", "package_version",
            "engine_id", "style_id", "formats", "state",
        )}


def list_image_designs(root: Path, category_id: str | None = None) -> list[ImageDesign]:
    """Carga paquetes de imagen del código, verificando identidad y etapas."""
    root = Path(root)
    if not root.exists():
        return []
    if root.is_symlink():
        raise ValueError("El directorio de diseños no puede ser un enlace simbólico")
    designs = []
    seen: set[str] = set()
    required = {"schema_version", "id", "name", "category", "content_kind", "package_version",
                "engine_id", "style_id", "style_profile", "formats", "state"}
    for path in sorted(root.glob("*_img/*/design.json")):
        if any(part.is_symlink() for part in (path, path.parent, path.parent.parent)):
            raise ValueError("Los paquetes de imagen no admiten enlaces simbólicos")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or set(data) != required:
            raise ValueError("Manifiesto de imagen inválido")
        for key in ("id", "category", "engine_id", "style_id"):
            if not isinstance(data[key], str) or not _ID.fullmatch(data[key]):
                raise ValueError(f"Identificador inválido: {key}")
        if data["id"] in seen:
            raise ValueError("ID de diseño de imagen duplicado")
        seen.add(data["id"])
        if (data["schema_version"] != 1 or type(data["package_version"]) is not int or
                data["package_version"] < 1 or data["content_kind"] != "image_post" or
                data["state"] not in {"development", "production"} or
                not isinstance(data["name"], str) or not data["name"].strip()):
            raise ValueError("Manifiesto de imagen inválido")
        formats = data["formats"]
        if not isinstance(formats, list) or not formats or any(fmt not in IMAGE_FORMATS for fmt in formats):
            raise ValueError("Formatos de imagen inválidos")
        profile = data["style_profile"]
        if not isinstance(profile, str) or profile != "profiles/style.json":
            raise ValueError("Ruta de estilo de imagen inválida")
        profile_path = path.parent / profile
        if profile_path.is_symlink() or profile_path.parent.is_symlink() or not profile_path.is_file():
            raise ValueError("El estilo del diseño no está disponible")
        flow = load_image_flow(path.parent)
        for stage in flow.stages:
            load_stage_prompt(path.parent, stage)
        design = ImageDesign(path.parent, data, flow)
        design.skill()
        if category_id is None or data["category"] == category_id:
            designs.append(design)
    return designs
