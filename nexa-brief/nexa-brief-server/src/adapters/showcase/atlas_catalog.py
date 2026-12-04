"""Unificar los contratos Atlas del productor y Showcase con el registro del motor."""
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from src.adapters.showcase.filesystem import _read, _safe
from src.core.showcase.ports import ShowcaseInvalid


def add_sound_contract(entry, source, resources):
    contract = source.get("sonido") or {}
    matches = contract.get("referencias", [])
    sounds = [row["id"] for row in matches] or source.get("sfx") or []
    if not sounds:
        return
    references = []
    for row in matches:
        ref = dict(row)
        asset = resources.get(ref["sha256"])
        if asset:
            ref.update(asset_id=asset, recurso_url=f"/api/v1/library/sounds/{quote(asset, safe='')}/file")
        references.append(ref)
    data = entry.get("data")
    entry["data"] = {**(data if isinstance(data, dict) else {}), "sonidos_de_componente": sounds,
                     "sonido": {"automaticos": contract.get("automaticos", source.get("sfx", [])),
                                "referencias": references}}
    entry["tags"] = list(dict.fromkeys([*(entry.get("tags") or []), "Con sonido"]))
    entry["params"].setdefault("sfxCine", {
        "description": "En la mezcla automática, omitir para usar el sonido del componente. "
                       "false silencia la pieza; true recupera su efecto predeterminado. "
                       "También admite un ID o {sfx, dur, gananciaDb}."
    })
    url = urlsplit(entry.get("preview_url") or "")
    if url.path.endswith("/preview/tactico/demo.html") and not url.scheme and not url.netloc:
        entry["preview_url"] = urlunsplit(url._replace(query=url.query + ("&" if url.query else "") + "sonido=1"))


def atlas_engine_catalog(templates: Path, catalog: dict, *, sound_records=()) -> dict:
    path = _safe(Path(templates), 'nodeatlas', 'atlas-en-movimiento', 'engine', 'tactico', 'components.json')
    if not path.is_file():
        return catalog
    payload = _read(path)
    rows = payload.get('components') if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ShowcaseInvalid('Registro de componentes Atlas inválido')
    resources = {record["content_hash"]: record["asset_id"] for record in sound_records
                 if record.get("approval_status") == "approved" and record.get("content_hash") and record.get("asset_id")}
    definitions = {}
    for row in rows:
        name = row.get('name') if isinstance(row, dict) else None
        if not isinstance(name, str) or name in definitions:
            raise ShowcaseInvalid('Componente Atlas inválido o duplicado')
        definitions[name] = row
    result = deepcopy(catalog)
    entries, seen = [], set()
    for entry in result.get('entries', []):
        data = entry.get('data')
        native = (data if isinstance(data, dict) else {}).get('native_name', entry['id'])
        source = definitions.get(native)
        if source is not None:
            entry['name'] = native
            entry['params'] = deepcopy(source.get('params', {}))
            if entry['id'] == native and isinstance(source.get('demo'), dict):
                entry['summary'] = source.get('summary', entry.get('summary', ''))
                entry['example'] = deepcopy(source['demo'])
            elif isinstance(entry.get('example'), dict):
                entry['example']['type'] = native
            add_sound_contract(entry, source, resources)
            seen.add(native)
        entries.append(entry)
    for name, source in definitions.items():
        if name in seen:
            continue
        demo = source.get('demo')
        if not isinstance(demo, dict):
            raise ShowcaseInvalid(f'El componente Atlas {name} necesita una demostración JSON')
        entry = {
            'id': name, 'name': name, 'label': name, 'kind': 'component',
            'summary': source.get('summary', ''), 'tags': source.get('tags', []),
            'params': deepcopy(source.get('params', {})), 'example': deepcopy(demo),
            'preview_kind': 'iframe',
            'preview_url': '/api/v1/explainer/files/bundled/nodeatlas/atlas-en-movimiento/preview/tactico/demo.html'
                           '?only=' + quote(name, safe='') + '&bg=dark&autoplay=1&loop=1&bare=1&aspect=9x16',
            'data': {'native_name': name},
        }
        add_sound_contract(entry, source, resources)
        entries.append(entry)
    result['entries'] = entries
    return result
