"""Read visual identity for one template, a category, or a filtered catalogue."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query

from src.config.settings import settings
from src.core.showcase.ports import ShowcaseConflict, ShowcaseInvalid
from src.core.visual_identity.registry import ID
from src.core.visual_identity.service import IdentityInputError, IdentityNotFound, Options, VisualIdentity

router = APIRouter(prefix="/visual-identity/categories", tags=["visual-identity"])
logger = structlog.get_logger(__name__)
Ids = Annotated[list[str] | None, Query(description="Admite parámetros repetidos o IDs separados por coma.")]


def _ids(values: list[str] | None) -> list[str]:
    items = list(dict.fromkeys(part.strip() for value in values or [] for part in value.split(",")))
    if len(items) > 128 or any(not ID.fullmatch(item) for item in items):
        raise HTTPException(422, "Lista de identificadores inválida")
    return items


async def _options(
    componentes: bool = False,
    diseno: str | None = Query(default=None, pattern=ID.pattern.removesuffix("\\Z") + "$"),
    formato: str | None = Query(default=None, pattern=r"^[1-9][0-9]?[:x][1-9][0-9]?$"),
    demo: str | None = Query(default=None, max_length=128),
    pieza: str | None = Query(default=None, max_length=64),
    plataforma: str | None = Query(default=None, max_length=64),
    variante: str | None = Query(default=None, max_length=128),
) -> Options:
    if any(value is not None and not ID.fullmatch(value) for value in (demo, pieza, plataforma, variante)):
        raise HTTPException(422, "Filtro de identidad inválido")
    if pieza is None and (plataforma or variante):
        raise HTTPException(422, "Indica la pieza a la que corresponde la plataforma o variante")
    return Options(componentes, diseno, formato.replace("x", ":") if formato else None,
                   demo, pieza, plataforma, variante)


VisualOptions = Annotated[Options, Depends(_options)]


def _read(fn: Callable[[VisualIdentity], dict]) -> dict:
    try:
        return fn(VisualIdentity(settings.templates_dir, settings.niches_path))
    except IdentityNotFound as exc:
        raise HTTPException(404, str(exc)) from None
    except IdentityInputError as exc:
        raise HTTPException(422, str(exc)) from None
    except ShowcaseConflict as exc:
        raise HTTPException(409, "La revisión del catálogo no coincide") from exc
    except (ShowcaseInvalid, ValueError, OSError, KeyError) as exc:
        logger.warning("visual_identity_unavailable", reason=str(exc))
        raise HTTPException(503, "La fuente de identidad visual no está disponible") from None


@router.get("", include_in_schema=False)
@router.get("/", summary="Listar categorías y plantillas con sus identidades visuales")
async def list_categories(options: VisualOptions, categorias: Ids = None, plantillas: Ids = None,
                          detalle: bool = False) -> dict:
    category_ids, template_ids = _ids(categorias), _ids(plantillas)
    expand = detalle or any((options.componentes, options.diseno, options.formato, options.demo, options.pieza))
    return await asyncio.to_thread(_read, lambda service: service.categories(category_ids, template_ids, expand, options))


@router.get("/{category_id}", summary="Consultar una categoría de identidad visual")
async def category(category_id: str, options: VisualOptions, plantillas: Ids = None, detalle: bool = False) -> dict:
    template_ids = _ids(plantillas)
    expand = detalle or any((options.componentes, options.diseno, options.formato, options.demo))
    return await asyncio.to_thread(_read, lambda service: service.category(category_id, template_ids, expand, options))


@router.get("/{category_id}/{template_id}", summary="Consultar la identidad visual de una plantilla")
async def template(category_id: str, template_id: str, options: VisualOptions) -> dict:
    return await asyncio.to_thread(_read, lambda service: service.template(category_id, template_id, options))
