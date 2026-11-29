"""Lee secciones de los documentos originales de un diseno (fuente unica de sus prompts).

El asistente externo recibe el texto de esas secciones tal cual esta escrito en el kit del diseno: si el
documento cambia, cambia lo que ve el asistente, sin copias. Antes de entregarlo se quitan los bloques de
codigo y las lineas que nombran comandos, rutas o herramientas internas.
"""
from __future__ import annotations

import re
from pathlib import Path

# Lo que nunca debe llegar a un cliente externo: comandos, archivos del servidor, roles internos.
INTERNAL = re.compile(
    r"(\.py\b|\.mjs\b|\.js\b|python3?\b|\$N\b|\$EP\b|\bssh\b|src/|/home/|work/|assets/|build_scene|escena_lib|"
    r"check\.py|medios\.py|voz\.py|nuevo\.py|sin-copias|\bE\.[A-Za-z]+\(|Escena\(|HECHOS\.md|research\.json|"
    r"lyrics\.json|scene\.json|script\.json|config\.json|credits\.json|song[.-]|PIEZAS\.md|MENU\.md|AGENTE\.md|"
    r"GUION\.md|INVESTIGACION\.md|HUD\.md|QUICK\.md|\b(?:Codex|Terra|Haiku)\b|\bl[ií]der\b|"
    r"nodehistory|_atlas|hud\.js|atlas\.js|proto\.js|commit|MP4|sandbox)",
    re.I,
)
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def _split(text: str) -> list[tuple[int, str, list[str]]]:
    """[(nivel, titulo, lineas_del_cuerpo)] en el orden del documento, sin contar bloques de codigo como titulos."""
    sections, fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        match = None if fence else _HEADING.match(line)
        if match:
            sections.append((len(match.group(1)), match.group(2).strip(), []))
        elif sections:
            sections[-1][2].append(line)
    return sections


def _take(sections, start: str):
    """Seccion cuyo titulo empieza por `start`, con sus subsecciones: [(nivel, titulo, lineas)]."""
    for i, (level, title, _body) in enumerate(sections):
        if title.startswith(start):
            out = [sections[i]]
            for nxt in sections[i + 1:]:
                if nxt[0] <= level:
                    break
                out.append(nxt)
            return out
    raise KeyError(f"seccion no encontrada: {start!r}")


_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
_SENTENCE = re.compile(r"(?<=[.!?:;])\s+(?=[A-ZÁÉÍÓÚÑ¡¿*«\[(`])")


def _blocks(lines: list[str]) -> list[list[str]]:
    """Agrupa en bloques: cada fila de tabla, cada elemento de lista (con su continuacion) y cada parrafo."""
    blocks: list[list[str]] = []
    for line in lines:
        table = line.lstrip().startswith("|")
        if not line.strip():
            blocks.append([])
        elif table:
            blocks.append([line])
        elif _ITEM.match(line) or not blocks or not blocks[-1] or blocks[-1][0].lstrip().startswith("|"):
            blocks.append([line])
        else:
            blocks[-1].append(line)
    return blocks


def _filter_block(block: list[str]) -> list[str]:
    if not block:
        return []
    if block[0].lstrip().startswith("|"):
        return [] if INTERNAL.search(block[0]) else block
    text = " ".join(line.strip() for line in block)
    if not INTERNAL.search(text):
        return block
    head = _ITEM.match(block[0])
    prefix = head.group(0) if head else ""
    body = text[len(prefix.strip()):].strip() if prefix else text
    kept = [x for x in _SENTENCE.split(body) if not INTERNAL.search(x)]
    joined = " ".join(kept).rstrip()
    joined = joined[:-1] + "." if joined.endswith(":") else joined
    return [prefix + joined] if kept else []


def _clean(lines: list[str]) -> list[str]:
    """Quita bloques de codigo, citas y todo lo que nombra comandos, rutas o herramientas internas."""
    visible, fence = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if not fence and not line.startswith(">"):
            visible.append(line.rstrip())
    out: list[str] = []
    for block in _blocks(visible):
        out += _filter_block(block) or ([""] if not block else [])
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n")
    text = re.sub(r"^\|[^\n]*\|\n\|[-| :]+\|(?:\n|\Z)(?!\|)", "", text, flags=re.M)  # cabecera sin filas
    return text.splitlines()


def read(path: Path, sections: list[str], exclude: list[str] | None = None) -> str:
    """Texto limpio de las secciones pedidas (por el comienzo de su titulo) de un documento Markdown."""
    parts = _split(path.read_text(encoding="utf-8"))
    skip = {t for ex in (exclude or []) for _l, t, _b in _take(parts, ex)}
    out: list[str] = []
    for start in sections:
        for level, title, body in _take(parts, start):
            if title in skip:
                continue
            clean = _clean(body)
            if not any(line.strip() for line in clean):
                continue
            if INTERNAL.search(title):
                title = re.sub(r"\s*\([^)]*\)", "", title)
            out += [f"{'#' * min(level + 1, 4)} {title}", *clean, ""]
    return "\n".join(out).strip()
