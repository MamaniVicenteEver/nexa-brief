#!/usr/bin/env python3
"""Regenera el contrato Showcase de TITANES: componentes, personajes e imágenes.

Fuentes: el registro del kit (componentes titanes.* y comunes que TITANES carga) y la
biblioteca de capas (personajes y todas sus poses). Actualiza el catálogo y su
revisión en el paquete. Sin --write solo comprueba.

Uso (desde nexa-brief-server/):  .venv/bin/python scripts/export-titanes-showcase.py [--write]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

SERVER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER))
from src.adapters.showcase.filesystem import FILES_PREFIX, _entry, _read  # noqa: E402

TEMPLATES = SERVER / "src/templates"
KIT = TEMPLATES / "_tools/explainer-kit"
CAPAS = KIT / "capas"
DEFINITIONS = SERVER / "src/designs/nodeeconomy/titanes"
DESIGN = "titanes"
RUNTIME = KIT / "designs" / DESIGN
DRAMATIC_REGISTRY = RUNTIME / "components/dramatic-scene-definitions.js"
STAGE = f"{FILES_PREFIX}/_tools/explainer-kit/showcase/stage.html"
CAPAS_FILES = f"{FILES_PREFIX}/_tools/explainer-kit/capas/"

# Comunes que TITANES ya carga (designs/titanes/design.json: text.js y capas.js).
# La tercera miniatura usa el mismo componente común que el motor.
TITANES_COMMON = ("common.capas", "common.endcard", "common.flash", "common.lyric", "common.punch",
                  "common.tag", "common.tabloid", "common.question")
CHARACTER_TYPES = {"personaje", "mano", "grupo"}
TYPE_LABELS = {"personaje": "Personaje", "mano": "Mano", "grupo": "Grupo", "objeto": "Objeto", "decorado": "Decorado"}
STATUS_LABELS = {"aprobado": "aprobado", "con-defectos": "con defectos", "descartado": "descartado"}


def dramatic_definition():
    return _read(RUNTIME / "dramatic-scenes.json")


def dramatic_registry(definition):
    payload = json.dumps(definition, ensure_ascii=False, separators=(",", ":"))
    return ("/* Generado desde dramatic-scenes.json por scripts/export-titanes-showcase.py. */\n"
            f"window.Kit.titanes.dramaticScenes = {payload};\n")


def sync_dramatic_registry(definition, write):
    expected = dramatic_registry(definition)
    if write:
        DRAMATIC_REGISTRY.write_text(expected, encoding="utf-8")
    elif not DRAMATIC_REGISTRY.is_file() or DRAMATIC_REGISTRY.read_text(encoding="utf-8") != expected:
        raise SystemExit("Ejecuta --scene-registry --write y luego regenera el catálogo del kit")


def _load_exporter():
    """Reutiliza clean() y serialized() del exportador existente, sin duplicar el cálculo de revisión."""
    spec = importlib.util.spec_from_file_location("export_showcase_definitions",
                                                  SERVER / "scripts/export-showcase-definitions.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def component_entry(row: dict, family: str) -> dict:
    entry = _entry(row)
    entry["family"] = family
    entry["preview_url"] = f"{STAGE}?" + urlencode({"d": DESIGN, "c": entry["id"]})
    return entry


def capas_entries(catalog: dict) -> tuple[list[dict], list[dict], list[dict]]:
    characters, places, images = [], [], []
    for asset in catalog["assets"]:
        asset_id, status = asset["id"], asset["status"]
        type_label = TYPE_LABELS.get(asset["type"], asset["type"])
        status_label = STATUS_LABELS.get(status, status)
        poses = [(pose, data["file"]) for pose, data in asset["poses"].items()]
        for pose, file in poses:
            if not (CAPAS / file).is_file():
                raise SystemExit(f"Falta la pose {asset_id}/{pose}: {file}")
        pose_urls = [{"name": pose, "url": CAPAS_FILES + file} for pose, file in poses]
        is_place = asset["type"] == "fondo"
        for row in pose_urls:
            pose, url = row["name"], row["url"]
            destination = places if is_place else images
            destination.append({
                "id": f"capas.{asset_id}.{pose}",
                "name": f"capas.{asset_id}.{pose}",
                "label": asset["name"] if is_place and pose == asset["default_pose"] else f"{asset['name']} · {pose}",
                "kind": "set" if is_place else "component",
                "summary": asset["description"] if is_place else f"{type_label} de la biblioteca de capas, pose {pose}. Estado: {status_label}.",
                "tags": ["escenario", "capas", status_label] if is_place else ["capas", status_label],
                "family": "capas",
                "section": "components",
                "params": {},
                "example": {},
                "preview_kind": "image",
                "preview_url": url,
                "data": {"capas": {"asset": asset_id, "pose": pose, "type": asset["type"], "status": status}},
            })
        if asset["type"] in CHARACTER_TYPES:
            characters.append({
                "id": f"capas.{asset_id}",
                "name": f"capas.{asset_id}",
                "label": asset["name"],
                "kind": "character",
                "summary": asset["description"],
                "tags": ["personaje", "capas", status_label]
                        + [tag for tag in ("tensión y presión", "poder y triunfo") if tag in asset["tags"]],
                "family": "capas",
                "section": "components",
                "params": {},
                "example": {},
                "preview_kind": "image",
                "preview_url": pose_urls[0]["url"],
                "data": {
                    "character": {
                        "identity": {
                            "id": f"capas.{asset_id}",
                            "nombre": asset["name"],
                            "tema": type_label,
                            "estilo": asset["description"],
                        },
                        "poses": pose_urls,
                    },
                    "capas": {"asset": asset_id, "type": asset["type"], "status": status},
                },
            })
    return characters, places, images


def build(exporter):
    design_in = _read(DEFINITIONS / "design.json")
    kit_rows = {row["name"]: row for row in _read(KIT / "catalog.json")["comps"]}
    titanes = [name for name in kit_rows if name.startswith("titanes.")]
    missing = [name for name in TITANES_COMMON if name not in kit_rows]
    if missing:
        raise SystemExit(f"Faltan comunes en el kit: {missing}")
    runtime_showcase = _read(KIT / "designs" / DESIGN / "design.json")["showcase"]
    declared = runtime_showcase["components"]
    labels = runtime_showcase.get("componentLabels", {})
    if sorted(titanes) != sorted(declared):
        raise SystemExit("El registro del kit y showcase.components de TITANES no coinciden")

    characters, places, images = capas_entries(_read(CAPAS / "catalog.json"))
    components = [component_entry({**kit_rows[name], "label": labels.get(name)}, "titanes") for name in titanes]
    drama = dramatic_definition()
    dramatic = [f"titanes.{scene['id']}" for scene in drama["scenes"]]
    if any(name not in kit_rows for name in dramatic):
        raise SystemExit("Faltan escenas dramáticas en el catálogo del kit")
    editorial = [e["name"] for e in components if "editorial" in e["tags"] and e["name"] not in dramatic]
    for entry in components:
        if entry["name"] not in dramatic:
            continue
        for param in entry["params"].values():
            if param.get("doc"):
                param["summary"] = param["doc"]
            if param.get("options"):
                param["enum"] = param["options"]
    commons = [component_entry(kit_rows[name], "common") for name in TITANES_COMMON]
    entries = characters + places + components + commons + images
    tension = [e["name"] for e in characters if "tensión y presión" in e["tags"]]
    power = [e["name"] for e in characters if "poder y triunfo" in e["tags"]]
    groups = [
        {"id": "personajes", "label": "Personajes", "families": [], "components": [e["name"] for e in characters]},
        *([{"id": "tension", "label": "Tensión y presión", "families": [], "components": tension}] if tension else []),
        *([{"id": "power", "label": "Poder y triunfo", "families": [], "components": power}] if power else []),
        *([{"id": "lugares", "label": "Lugares", "families": [],
           "components": [e["name"] for e in places]}] if places else []),
        {"id": "titanes", "label": "Componentes TITANES", "families": [],
         "components": [e["name"] for e in components if e["name"] not in editorial + dramatic]},
        {**drama["group"], "families": [], "components": dramatic},
        *([{"id": "editorial", "label": "Economía y poder", "families": [], "components": editorial}] if editorial else []),
        {"id": "comunes", "label": "Comunes reutilizables", "families": [], "components": [e["name"] for e in commons]},
        {"id": "imagenes", "label": "Imágenes", "families": [], "components": [e["name"] for e in images]},
    ]
    design = {key: value for key, value in design_in.items() if key != "revision"}
    catalog = {"design_id": DESIGN, "schema_version": 1, "revision": "", "entries": entries, "groups": groups}
    return exporter.clean(design, catalog, default_state=design["state"], source="builtin")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Escribir los contratos; por defecto solo comprueba.")
    parser.add_argument("--scene-registry", action="store_true",
                        help="Solo sincronizar el registro JS de las escenas antes de regenerar el catálogo del kit.")
    args = parser.parse_args()
    sync_dramatic_registry(dramatic_definition(), args.scene_registry and args.write)
    if args.scene_registry:
        return 0
    exporter = _load_exporter()
    design, catalog = build(exporter)
    expected = {
        DEFINITIONS / "design.json": exporter.serialized(design),
        DEFINITIONS / "showcase/catalog.json": exporter.serialized(catalog),
    }
    different = [str(p.relative_to(DEFINITIONS)) for p, text in expected.items()
                 if not p.is_file() or p.read_text(encoding="utf-8") != text]
    print(json.dumps({
        "entries": len(catalog["entries"]),
        "groups": {g["id"]: len(g["components"]) for g in catalog["groups"]},
        "revision": design["revision"],
        "different": different,
    }, ensure_ascii=False))
    if args.write:
        for path, text in expected.items():
            path.write_text(text, encoding="utf-8")
        print("escrito")
    return 1 if different and not args.write else 0


if __name__ == "__main__":
    sys.exit(main())
