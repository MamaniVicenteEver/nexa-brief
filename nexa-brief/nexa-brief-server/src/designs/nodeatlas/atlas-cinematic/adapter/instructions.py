"""Compose stage prompts and live inputs for the Atlas Cinemático agent."""

from __future__ import annotations

from datetime import date

from .config import PACKAGE_DIR, _component_catalog, _read_json, _voice_choices, media_limits, research_limits, selected_style, stage_prompt, voices
from .publication import brief_publication
from .script import _narrative_contract


def _base(rec: dict) -> str:
    return (f"Video about «{rec['topic']}». Instructions: {rec.get('description') or 'none'}. "
            f"Working date: {date.today().isoformat()}. Produce editorial content in Latin American Spanish. "
            "The narrative relies on verifiable sources; each figure specifies its period, unit and scope.")


def _public_catalog() -> list[dict]:
    public = _read_json(PACKAGE_DIR / "showcase/catalog.json")
    entries = {row["name"]: row for row in public["entries"]}
    rows = []
    for component in _component_catalog()["components"]:
        entry = entries.get(component["name"])
        if entry is None:
            continue
        if component.get("params", {}) != entry.get("params", {}):
            raise ValueError("Atlas component parameters disagree with the Showcase catalog")
        if component.get("target") in {"layers", "camera", "looks", "scene", "scene.intro", "scene.captions", "scene.dataEntry", "hud", "layers[].enter / layers[].exit"}:
            params = {}
            for key, spec in entry.get("params", {}).items():
                item = {"tipo": spec.get("type")}
                if spec.get("required"):
                    item["obligatorio"] = True
                for source, target in (("values", "valores"), ("options", "opciones"), ("min", "min"), ("max", "max")):
                    if spec.get(source) is not None:
                        item[target] = spec[source]
                params[key] = item
            rows.append({"nombre": component["name"], "destino": component.get("target"),
                         "resumen": entry.get("summary", ""), "parametros": params,
                         "ejemplo": _public_example(entry.get("example"))})
    return rows


def _public_example(value):
    if isinstance(value, dict):
        return {key: _public_example(item) for key, item in value.items()
                if key not in {"src", "source", "poster", "audio"}}
    if isinstance(value, list):
        return [_public_example(item) for item in value]
    if isinstance(value, str) and (value.startswith("assets/") or value.startswith("media/")):
        return "<id-de-medio-disponible>"
    return value


def brief(rec: dict, stage: str, root=None) -> dict:
    if stage == "publicacion":
        return brief_publication(rec, root)
    instructions = _base(rec) + " " + stage_prompt(stage)
    if stage == "investigacion":
        minimum = max(8, int(float(rec.get("target_minutes") or 5) * 2))
        return {"etapa": stage, "instrucciones": instructions,
            "limites": {**research_limits(), "hechos_min": minimum,
                        "tabla": ["id fact-...", "afirmación verificable", "valor numérico o —", "unidad", "año o período", "alcance", "URL de fuente entregada"]}}
    if stage == "guion":
        contract = _narrative_contract(rec)
        return {"etapa": stage, "instrucciones": instructions,
            "limites": {"voz": rec.get("voice") or _voice_choices()[1], "voces_disponibles": voices()["voices"],
                        "contrato_narrativo": contract, "intensidad": "número entre 0 y 1",
                        "fact_ids": "IDs fact-... de la investigación; [] solo para frases editoriales sin afirmaciones comprobables"}}
    if stage == "medios":
        return {"etapa": stage, "instrucciones": instructions,
            "limites": {**media_limits(), "imagenes_min": 1, "formatos": ["jpg", "png", "webp"], "id": "minúsculas, números y guiones, entre 3 y 40 caracteres"}}
    style, listing = selected_style(rec.get("estilo"))
    return {"etapa": stage, "instrucciones": instructions,
        "limites": {"formato": "plan by segment", "estilo_elegido": style["id"], "estilos_disponibles": [
                        {"id": row["id"], "nombre": row["name"]} for row in listing["styles"]],
                    "plan": {"lugares": {"Austin": [-97.7431, 30.2672]},
                             "regiones": {"Región demostrativa": ["US-TX"]},
                             "cambios_look": [{"ancla": "@frase exacta", "look": "oscuro", "duracion": 2}],
                             "segmentos": [{"id": "s01", "camara": [{"componente": "atlas.cameraFly", "ancla": "@frase exacta", "parametros": {"focus": "Austin", "span": 12}, "duracion": 3}],
                                            "piezas": [{"componente": "atlas.highlight", "ancla": "@nombre de región", "parametros": {"region": "US-TX", "style": "olive"}}]}],
                             "apertura": {"componente": "atlas.introv1", "parametros": {"text": "PREGUNTA DEL EPISODIO"}},
                             "subtitulos": {"componente": "atlas.captions", "parametros": {"enabled": True}},
                             "animaciones": [{"segmento": "s01", "pieza": 0, "entrada": {"estilo": "rise", "duracion": 0.6}}],
                             "datos": [{"id": "dato-01", "fact_id": "fact-01"}],
                             "cierre": {"componente": "atlas.outrov2", "titulo": "PREGUNTA FINAL", "subtitulo": "", "duracion": 8, "look": "espacio", "focus": "Austin"}},
                    "componentes": _public_catalog(), "medios_disponibles": "IDs entregados en la etapa de medios",
                    "campos": {"ancla": "palabra o frase exacta del segmento; admite #2 o :end+0.2", "componente": "nombre catalogado",
                               "parametros": "only keys declared in the component contract", "imagen": "use {medio: available_id} without a path",
                               "bandera": "use {bandera: ISO2}; the licensed SVG comes from the local catalog",
                             "data": "solo id y fact_id; metadatos copiados desde el hecho de investigación"}}}
