"""Adaptadores por diseno del modo asistente.

El flujo comun (etapas, investigacion, imagenes, reintentos) esta en `flow.py`. Todo lo que cambia de un diseno a otro
vive en un modulo de esta carpeta que expone las mismas funciones:

    characters(), durations(), plan_request(minutes), create(producer, ...), research_limits(), media_limits(),
    brief(rec, stage), scene_context(root, rec), deliver_script(...), audio(producer, production_id),
    deliver_scene(producer, rec, escenas), progress(root)

Agregar un diseno: escribir su modulo aqui y anadir en `enabled.json` su entrada con `"adaptador": "<modulo>"`.
Lo que el asistente lee (instrucciones) sale de los documentos del propio diseno, no de este codigo.

Capacidad opcional de estilos: `styles()` devuelve el catálogo del motor con `styles` y `default`;
los adaptadores que la declaran aceptan `style=None` en `create` y la conservan en la producción.
Sin esa función se rechaza cualquier selección explícita. Los personajes siguen su propio contrato;
la existencia de ediciones multilingües en otro servicio no implica que estén disponibles en este modo.
Capacidad opcional de voces: `voices()` devuelve `voices` y `default`; el adaptador acepta `voice=None`
en `create`, conserva la selección y la aplica a la síntesis. No equivale a elegir un personaje.
"""
from __future__ import annotations

import importlib

from src.core.agente import catalog


def optional(design_id: str):
    """Modulo del diseno, o None si no esta habilitado para el modo asistente."""
    entry = catalog.design(design_id)
    if entry is None or not entry.get("adaptador"):
        return None
    from src.config.settings import settings
    from src.core.agent.registry import packages

    package = packages(settings.templates_dir).get(design_id)
    if package is None and design_id in {"vida-en-escena", "promo-silhouette", "sovereign-reel", "frontline-briefing"}:
        # Reuse the existing canonical Showcase definition and its adjacent agent flow.
        from src.core.agent.design_context import _package
        package = _package(settings.templates_dir, design_id)
    if package is not None:
        return package.load_adapter()
    return importlib.import_module(f"{__name__}.{entry['adaptador']}")


def for_design(design_id: str):
    module = optional(design_id)
    if module is None:
        from src.core.agente.flow import StageError
        raise StageError([{"campo": "diseno", "problema": "not available in assistant mode"}], "ERR_NOT_FOUND")
    return module
