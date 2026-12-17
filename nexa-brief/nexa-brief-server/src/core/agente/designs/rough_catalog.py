"""Contratos de componentes Rough para el modo asistente.

El catálogo de Showcase es la fuente de tipos y parámetros. La entrega externa
solo contiene datos; las referencias a medios se resuelven por ID dentro del episodio.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from src.config.settings import settings
from src.core.agente.flow import StageError
from src.core.agente.designs import docs

_ID = re.compile(r'^[a-z0-9][a-z0-9-]{2,39}$')
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f<>]')
_INTERNAL_PATH = re.compile(r'(?:assets/|work/|_tools/|/home/|\.\./)', re.I)
_EXCLUDED = {'common.logo', 'common.capas'}


def storyboard_profile(design: str) -> Path | None:
    from src.core.agent.registry import packages

    package = packages(settings.templates_dir).get(design)
    if package and package.manifest.get("agent_scene_schema") == "explainer-storyboard":
        return package.profile("storyboard")
    return None


def components(design: str = 'rough') -> dict[str, dict]:
    from src.core.agent.registry import definition_file

    profile = storyboard_profile(design)
    if design not in {'rough', 'atlas', 'imperio'} and profile is None:
        raise ValueError('Unsupported storyboard design')
    path = definition_file(settings.templates_dir, design, catalog=True)
    entries = json.loads(path.read_text(encoding='utf-8'))['entries']
    result = {e['name']: e for e in entries
              if e.get('kind') == 'component' and e.get('id') == e.get('name') and e.get('name', '').startswith((design + '.', 'common.'))
              and e['name'] not in _EXCLUDED}
    if design == 'imperio':
        # These shared pieces are used by Imperio, but its public Showcase lists
        # only the original 25 entries. Resolve their contracts from the kit.
        kit = settings.templates_dir / '_tools/explainer-kit/catalog.json'
        shared = {'common.clip', 'common.question', 'common.tabloid'}
        result.update((piece['name'], piece) for piece in json.loads(kit.read_text(encoding='utf-8'))['comps']
                      if piece['name'] in shared)
    if profile is not None:
        for name, requirements in json.loads(profile.read_text(encoding="utf-8")).items():
            entry = result[name]
            entry["data"] = {**(entry.get("data") or {}),
                             "domain_specific": True, "domain_requirements": requirements}
    return result


def _generic_example(value, kind='', key=''):
    """Conserva la forma del ejemplo del catálogo sin copiar hechos ni rutas."""
    if kind == 'image':
        return 'id-de-imagen'
    if kind == 'video':
        return 'id-de-clip'
    if isinstance(value, str):
        if kind in {'enum', 'icon', 'color'} or key in {'icon', 'mode'}:
            return value if re.fullmatch(r'(?:[a-zA-Z0-9_-]{1,40}|#[0-9a-fA-F]{3,8})', value) else 'ejemplo'
        return 'TEXTO DE EJEMPLO'
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, list):
        return [_generic_example(item) for item in value[:3]]
    if isinstance(value, dict):
        return {str(k): _generic_example(v, key=str(k)) for k, v in value.items()}
    return None


def public_catalog(design: str = 'rough') -> list[dict]:
    """Devuelve únicamente contratos de componentes; nunca ejemplos con rutas del servidor."""
    result = []
    for name, entry in components(design).items():
        params = {}
        for key, spec in entry.get('params', {}).items():
            if not isinstance(spec, dict):
                continue
            view = {k: spec[k] for k in ('type', 'required', 'options', 'min', 'max') if spec.get(k) is not None}
            description = spec.get('doc') or spec.get('description')
            if isinstance(description, str) and not docs.INTERNAL.search(description):
                view['descripcion'] = description
            params[key] = view
        summary = entry.get('summary', '')
        if not isinstance(summary, str) or docs.INTERNAL.search(summary):
            summary = ''
        data = entry.get('data') or {}
        rule_labels = {'text': 'texto concreto de al menos 3 caracteres', 'number': 'número',
                       'items': 'al menos dos textos concretos', 'labels': 'al menos dos elementos con label',
                       'labeled': 'objeto con label concreto'}
        requirements = {key: rule_labels.get(rule, '') for key, rule in (data.get('domain_requirements') or {}).items()}
        example = {key: _generic_example(value, entry.get('params', {}).get(key, {}).get('type', ''), key)
                   for key, value in (entry.get('example') or {}).items() if key in entry.get('params', {})}
        result.append({'tipo': name, 'descripcion': summary, 'parametros': params, 'ejemplo': example,
                       'especifica': data.get('domain_specific') is True, 'requisitos_especificos': requirements})
    return result


def _safe_value(value, field: str, *, depth: int = 0):
    if depth > 5:
        raise StageError([{'campo': field, 'problema': 'structure is too deeply nested'}])
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise StageError([{'campo': field, 'problema': 'invalid number'}])
        return
    if isinstance(value, str):
        if len(value) > 1200 or _CONTROL.search(value) or _INTERNAL_PATH.search(value) or '://' in value:
            raise StageError([{'campo': field, 'problema': 'text is not allowed'}])
        return
    if isinstance(value, list) and len(value) <= 100:
        for item in value:
            _safe_value(item, field, depth=depth + 1)
        return
    if isinstance(value, dict) and len(value) <= 100:
        for key, item in value.items():
            if not isinstance(key, str) or _CONTROL.search(key):
                raise StageError([{'campo': field, 'problema': 'invalid key'}])
            _safe_value(item, field, depth=depth + 1)
        return
    raise StageError([{'campo': field, 'problema': 'invalid value or structure'}])


def validate_params(root: Path, component: str, params: dict, field='parametros', *, design='rough') -> dict:
    """Valida parámetros y convierte únicamente IDs de medios existentes en referencias internas."""
    entry = components(design).get(component)
    if entry is None:
        raise StageError([{'campo': field, 'problema': 'unknown component'}])
    if not isinstance(params, dict):
        raise StageError([{'campo': field, 'problema': 'an object is required'}])
    specs = entry.get('params', {})
    errors, out = [], {}
    for key in params.keys() - specs.keys():
        errors.append({'campo': f'{field}.{key}', 'problema': 'parameter is not allowed'})
    for key, spec in specs.items():
        if spec.get('required') and key not in params:
            errors.append({'campo': f'{field}.{key}', 'problema': 'required'})
    if errors:
        raise StageError(errors[:30])
    for key, value in params.items():
        spec, path = specs[key], f'{field}.{key}'
        kind = spec.get('type')
        if kind in {'image', 'video'}:
            ext = '.jpg' if kind == 'image' else '.mp4'
            if not isinstance(value, str) or not _ID.fullmatch(value) or not (root / 'assets/media' / (value + ext)).is_file():
                errors.append({'campo': path, 'problema': 'media was not submitted or has the wrong type'})
                continue
            out[key] = f'assets/media/{value}{ext}'
            continue
        valid = (kind in {'string', 'icon', 'color', 'enum'} and isinstance(value, str)
                 or kind in {'bool', 'boolean'} and isinstance(value, bool)
                 or kind == 'number' and isinstance(value, (int, float)) and not isinstance(value, bool)
                 or kind == 'array' and isinstance(value, list)
                 or kind == 'object' and isinstance(value, dict))
        if not valid:
            errors.append({'campo': path, 'problema': f'{kind} is required'})
            continue
        _safe_value(value, path)
        maximum = (entry.get("data") or {}).get("max_chars", {}).get(key)
        if maximum and (not value.strip() or len(value) > maximum):
            errors.append({"campo": path, "problema": f"Use 1–{maximum} characters for this label"})
            continue
        options = spec.get('options')
        if options and value not in options:
            errors.append({'campo': path, 'problema': 'invalid option'})
            continue
        if kind == 'number' and ((spec.get('min') is not None and value < spec['min']) or
                                 (spec.get('max') is not None and value > spec['max'])):
            errors.append({'campo': path, 'problema': 'outside the allowed range'})
            continue
        out[key] = value
    if errors:
        raise StageError(errors[:30])
    return out
