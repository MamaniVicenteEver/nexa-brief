"""Lectura de identidad observable en las configuraciones NodeMotion.

Las configuraciones son ejemplos y no resumen necesariamente los valores de CSS,
JavaScript, medios o de una producción. Los tokens A/B son de miniaturas y no
deben atribuirse al video. Conservar esa distinción también para el consumidor.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from src.core.template_config import active_config


_COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\Z")
_GENERIC_FONTS = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui"}
_CSS_AUDITED = {"lyrics-amor-impredecible", "lyrics-expediente", "lyrics-latido",
                "lyrics-resaltado", "lyrics-suave", "lyrics-triste", "lyrics-manifiesto"}


def _read_contained(root: Path, relative: str) -> str | None:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _css_identity(text: str) -> tuple[dict, dict]:
    """Extrae declaraciones CSS estáticas; no simula la cascada ni el DOM."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    colors: dict[str, str] = {}
    fonts: dict[str, dict] = {}
    seen: set[tuple[str, int | None]] = set()
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        selector = selector.strip()
        if selector.startswith("@") or not selector:
            continue
        if selector == ":root":
            for name, value in re.findall(r"--([\w-]+)\s*:\s*(#[0-9a-fA-F]{3,6})(?=\s*[;}]|\s*$)", body):
                if _COLOR.fullmatch(value):
                    colors[name] = value
        for prop, value in re.findall(r"(?:^|;)\s*(color|background|background-color|stroke|fill)\s*:\s*(#[0-9a-fA-F]{3,6})(?=\s*[;}]|\s*$)", body):
            if _COLOR.fullmatch(value) and len(colors) < 20:
                colors.setdefault(f"css:{selector}:{prop}", value)
        match = re.search(r"(?:^|;)\s*font-family\s*:\s*([^;]+)", body)
        if match:
            family = match.group(1).split(",", 1)[0].strip().strip("\"'")
        else:
            # En shorthand solo aceptamos la familia inmediatamente anterior a
            # una familia genérica, sin interpretar tamaños ni variables.
            match = re.search(r"(?:^|;)\s*font\s*:[^;]*?(?:[\"']([^\"']+)[\"']|\b([A-Za-z][\w -]*))\s*,\s*(?:serif|sans-serif|cursive|monospace)\b", body)
            family = (match.group(1) or match.group(2)).strip() if match else ""
        if not family or family.lower() in _GENERIC_FONTS or "var(" in family:
            continue
        weight_match = re.search(r"(?:^|;)\s*font-weight\s*:\s*([1-9]00)\s*(?:;|$)", body)
        weight = int(weight_match.group(1)) if weight_match else None
        if (family, weight) not in seen and len(fonts) < 24:
            item = {"familia": family}
            if weight is not None:
                item["peso"] = weight
            fonts[f"css:{selector}"] = item
            seen.add((family, weight))
    return colors, fonts


def _colors(value: object, prefix: str = "") -> dict[str, str]:
    """Preserva rutas de roles anidados, sin interpretar gradientes ni medios."""
    if isinstance(value, str):
        return {prefix: value} if prefix and _COLOR.fullmatch(value) else {}
    if isinstance(value, (dict, list)):
        items = value.items() if isinstance(value, dict) else enumerate(value)
        result: dict[str, str] = {}
        for key, item in items:
            result.update(_colors(item, f"{prefix}.{key}" if prefix else str(key)))
        return result
    return {}


def _fonts(value: object) -> dict[str, dict]:
    if not isinstance(value, dict):
        return {}
    result: dict[str, dict] = {}
    for role, spec in value.items():
        if isinstance(spec, dict):
            family = spec.get("family")
            if isinstance(family, str) and family.strip():
                item = {"familia": family.strip()}
                if type(spec.get("weight")) is int:
                    item["peso"] = spec["weight"]
                result[role] = item
        elif isinstance(spec, str) and role != "googleUrl":
            # El primer elemento de una pila CSS es la familia declarada.
            family = spec.split(",", 1)[0].strip().strip("\"'")
            if family and family.lower() not in _GENERIC_FONTS:
                result[role] = {"familia": family}
    url = value.get("googleUrl")
    if isinstance(url, str):
        known = {item["familia"].casefold() for item in result.values()}
        for family_spec in parse_qs(urlsplit(url).query).get("family", []):
            family = family_spec.split(":", 1)[0].strip()
            if family and family.casefold() not in known:
                result[f"cargada_{len(result) + 1}"] = {"familia": family}
                known.add(family.casefold())
    return result


def motion_identity(templates: Path, template_id: str, entry: dict) -> tuple[list[dict], str | None]:
    """Devuelve una identidad parcial del ejemplo registrado y su ID por defecto."""
    folder, config_name = entry.get("folder"), entry.get("config_json")
    if not isinstance(folder, str) or not folder.startswith("nodemotion/"):
        return [], None
    identity: dict = {"estado": "parcial"}
    sources = ["templates.json"]
    description = entry.get("description")
    if isinstance(description, str) and description.strip():
        identity["direccion_visual"] = description.strip()
    if isinstance(config_name, str):
        root = templates.resolve()
        path = (root / config_name).resolve()
        # Solo archivos del árbol registrado; no seguir rutas externas.
        if path.is_relative_to(root) and path.is_file():
            try:
                config = active_config(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, TypeError):
                config = {}
            else:
                sources.append(path.relative_to(root).as_posix())
            palette: dict[str, str] = {}
            for key in ("palette", "colors", "neon"):
                # Prefijar solo al haber más de un grupo evita colisiones.
                data = config.get(key)
                if isinstance(data, (dict, list)):
                    for name, color in _colors(data).items():
                        if name not in palette:
                            palette[name] = color
                        elif palette[name] != color:
                            palette[f"{key}.{name}"] = color
            # Algunas plantillas guardan los colores por escena.
            scenes = config.get("scenes")
            if isinstance(scenes, list):
                for i, scene in enumerate(scenes):
                    if isinstance(scene, dict) and isinstance(scene.get("palette"), dict):
                        palette.update(_colors(scene["palette"], f"scenes.{i}.palette"))
            if palette:
                identity["paleta"] = palette
            fonts = _fonts(config.get("fonts"))
            if fonts:
                identity["tipografia"] = fonts
            if template_id == "subject-spotlight":
                for key in ("bg", "giantColor", "particles", "glow", "ink"):
                    palette.update(_colors(config.get(key), key))
                if palette:
                    identity["paleta"] = palette

            # Estos motores de letras cargan el CSS fragmentado desde el
            # manifiesto compartido; no leer los stubs index.html de la demo.
            if template_id in _CSS_AUDITED:
                engine = f"_tools/nodemotion/lyrics/designs/{template_id}"
                manifest_text = _read_contained(root, f"{engine}/manifest.json")
                try:
                    manifest = json.loads(manifest_text) if manifest_text else {}
                except ValueError:
                    manifest = {}
                for fragment in manifest.get("fragments", []):
                    if not isinstance(fragment, dict) or fragment.get("kind") != "style":
                        continue
                    rel = fragment.get("path")
                    if not isinstance(rel, str) or ".." in Path(rel).parts:
                        continue
                    css_path = f"{engine}/{rel}"
                    css = _read_contained(root, css_path)
                    if css is None:
                        continue
                    css_colors, css_fonts = _css_identity(css)
                    # La configuración activa tiene prioridad sobre CSS.
                    for key, value in css_colors.items():
                        palette.setdefault(key, value)
                    fonts.update(css_fonts)
                    if css_colors or css_fonts:
                        sources.append(css_path)
                if palette:
                    identity["paleta"] = palette
                if fonts:
                    identity["tipografia"] = fonts

            if template_id in {"living-landscape", "subject-spotlight"}:
                html_path = entry.get("index_html")
                html = _read_contained(root, html_path) if isinstance(html_path, str) else None
                if html:
                    styles = re.findall(r"<style\b[^>]*>(.*?)</style\s*>", html, flags=re.I | re.S)
                    for style in styles:
                        _, css_fonts = _css_identity(style)
                        fonts.update(css_fonts)
                    if fonts:
                        identity["tipografia"] = fonts
                        sources.append(html_path)

            if template_id in {"01-image-bg", "motion-backdrop"}:
                html_path = entry.get("index_html")
                html = _read_contained(root, html_path) if isinstance(html_path, str) else None
                if html:
                    stacks = re.search(r"const\s+FONT_STACKS\s*=\s*\{(.*?)\}\s*;", html, re.S)
                    choices = dict(re.findall(r'["\']([^"\']+)["\']\s*:\s*`([^`]+)`', stacks.group(1))) if stacks else {}
                    stack = choices.get(config.get("typography")) or choices.get("default")
                    if stack:
                        family = stack.split(",", 1)[0].strip().strip("\"'")
                        identity["tipografia"] = {"font_stack": {"familia": family}}
                        sources.append(html_path)

            if template_id == "lyrics-calado":
                js_path = "_tools/nodemotion/lyrics/designs/lyrics-calado/scripts/02-runtime.js"
                script = _read_contained(root, js_path)
                if script:
                    for role, content in re.findall(r"const\s+(FONT(?:_SCRIPT)?)\s*=\s*'([^']+)'", script):
                        family = re.search(r'"([^"\n]+)"', content)
                        if family:
                            fonts[role] = {"familia": family.group(1)}
                    if fonts:
                        identity["tipografia"] = fonts
                        sources.append(js_path)
    identity["fuentes"] = sources
    return [{"id": template_id, "nombre": entry.get("display_name") or template_id,
             "identidad": identity}], template_id
