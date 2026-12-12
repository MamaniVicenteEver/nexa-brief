"""Índice v2 de videos y recursos; los archivos siguen en su ubicación original."""

from __future__ import annotations

import hashlib
import re
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.data import collection, documents

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


_catalog_read: ContextVar[dict | None] = ContextVar("content_catalog_read", default=None)


@contextmanager
def recording_catalog_snapshot():
    """Share registry reads during a synchronous catalog scan."""
    if _catalog_read.get() is not None or layout_for_settings(settings).schema_version < 3:
        yield
        return
    token = _catalog_read.set({})
    try:
        yield
    finally:
        _catalog_read.reset(token)


def _catalog_get(name, key, *, document=False):
    snapshot = _catalog_read.get()
    store = documents(name) if document else collection(name)
    if snapshot is None:
        return store.get(key)
    if name not in snapshot:
        if document:
            snapshot[name] = store.all_documents()
        else:
            key_field = {"content_videos": "video_id", "content_resources": "asset_id"}[name]
            snapshot[name] = {row[key_field]: row for row in store.list() if key_field in row}
    return snapshot[name].get(key)


def _id(value: str, name: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"{name} inválido")
    return value


def _layout():
    layout = layout_for_settings(settings)
    if layout.schema_version < 2:
        raise ValueError("El registro de contenido requiere un perfil v2")
    return layout


def _resource_path(key: str | Path) -> tuple[str, Path]:
    layout = _layout()
    key = Path(key)
    if key.is_absolute() or not key.parts or ".." in key.parts or "\\" in str(key):
        raise ValueError("storage_key debe ser una ruta relativa válida")
    render_key = key.parts[0] == "renders"
    root = layout.renders_dir if render_key else layout.root
    relative = Path(*key.parts[1:]) if render_key else key
    if not relative.parts:
        raise ValueError("storage_key debe señalar un archivo de render")
    root = root.absolute()
    if root.is_symlink():
        raise ValueError("storage_key no puede atravesar enlaces simbólicos")
    if render_key and not root.is_relative_to(layout.root.absolute()):
        from src.config.render_storage import assert_render_storage_mounted

        assert_render_storage_mounted(layout)
    unresolved = root / relative
    for part in (unresolved, *unresolved.parents):
        if part.is_symlink():
            raise ValueError("storage_key no puede atravesar enlaces simbólicos")
        if part == root:
            break
    path = unresolved.resolve()
    if render_key:
        render_root = root.resolve()
        valid = path != render_root and path.is_relative_to(render_root)
        if valid and not path.exists() and not render_root.is_relative_to(layout.root.resolve()):
            from src.config.profile_layout import resolve_profile_layout
            legacy_root = resolve_profile_layout(layout.root, layout.schema_version).renders_dir.absolute()
            if legacy_root.is_symlink():
                raise ValueError("storage_key no puede atravesar enlaces simbólicos")
            legacy_unresolved = legacy_root / relative
            current = legacy_unresolved
            while current != legacy_root:
                if current.is_symlink():
                    raise ValueError("storage_key no puede atravesar enlaces simbólicos")
                current = current.parent
            if legacy_root.is_symlink():
                raise ValueError("storage_key no puede atravesar enlaces simbólicos")
            legacy_path = legacy_unresolved.resolve()
            if legacy_path.is_relative_to(legacy_root.resolve()) and legacy_path.is_file():
                path = legacy_path
    else:
        profile_root = layout.root.resolve()
        allowed = (layout.productions_dir, layout.resources_dir, layout.sandbox_dir)
        valid = path.is_relative_to(profile_root) and any(
            path != directory.resolve() and path.is_relative_to(directory.resolve()) for directory in allowed
        )
    if not valid:
        raise ValueError("storage_key fuera de las carpetas de contenido del perfil")
    return key.as_posix(), path


def resolve_resource_path(storage_key: str | Path) -> Path:
    """Resolve a registered resource key (render or profile asset) safely."""
    return _resource_path(storage_key)[1]


async def upsert_video(video_id: str, production_id: str, *, details: dict[str, Any] | None = None) -> dict:
    """Registra identidad y opcionalmente reemplaza el documento de detalles."""
    _layout()
    _id(video_id, "video_id")
    _id(production_id, "production_id")
    if details is not None and not isinstance(details, dict):
        raise ValueError("details debe ser un objeto")
    record = await collection("content_videos").upsert(
        {"video_id": video_id, "production_id": production_id}, match=("video_id",)
    )
    if details is not None:
        documents("content_video_details").put(video_id, details)
    return record


async def register_resource(video_id: str, storage_key: str | Path, *, kind: str,
                            asset_id: str | None = None) -> dict:
    """Referencia un archivo por ID sin abrirlo ni copiarlo."""
    _layout()
    _id(video_id, "video_id")
    _id(kind, "kind")
    asset_id = _id(asset_id or uuid.uuid4().hex, "asset_id")
    key, _ = _resource_path(storage_key)
    if collection("content_videos").get(video_id) is None:
        raise ValueError("video no registrado")
    records = collection("content_resources")
    old = records.get(asset_id)
    if old and old.get("video_id") != video_id:
        raise ValueError("asset_id pertenece a otro video")
    return await records.upsert({"asset_id": asset_id, "video_id": video_id,
                                 "storage_key": key, "kind": kind}, match=("asset_id",))


def resolve_resource(asset_id: str) -> Path | None:
    """Resuelve exclusivamente recursos registrados en el perfil seleccionado."""
    _layout()
    _id(asset_id, "asset_id")
    record = _catalog_get("content_resources", asset_id)
    if record is None:
        return None
    key, path = _resource_path(record["storage_key"])
    if path.is_file() or _layout().schema_version < 3:
        return path
    # Older migrations retained some registered resource keys after moving the
    # corresponding media. Resolve only an exact, profile-local recorded alias.
    alias = _catalog_get("legacy_path_aliases", hashlib.sha256(key.encode()).hexdigest(), document=True)
    if alias is None:
        return path
    if not isinstance(alias, dict) or alias.get("legacy_key") != key:
        raise ValueError("Alias de recurso inválido")
    target = alias.get("storage_key")
    if not isinstance(target, str) or not target:
        raise ValueError("Destino de alias inválido")
    target_path = Path(target)
    if target_path.is_absolute():
        root = _layout().root.resolve()
        if not target_path.is_relative_to(root):
            raise ValueError("Alias fuera del perfil")
        target_path = target_path.relative_to(root)
    return _resource_path(target_path)[1]


def get_video_details(video_id: str) -> dict | None:
    """Read only a registered video's details, without resources or logs."""
    _layout()
    _id(video_id, "video_id")
    if _catalog_get("content_videos", video_id) is None:
        return None
    return _catalog_get("content_video_details", video_id, document=True)


def get_video(video_id: str) -> dict | None:
    """Reúne detalles y referencias sin leer archivos de contenido ni logs."""
    _layout()
    _id(video_id, "video_id")
    video = collection("content_videos").get(video_id)
    if video is None:
        return None
    return {**video, "details": documents("content_video_details").get(video_id),
            "resources": collection("content_resources").list(where={"video_id": video_id}),
            "logs": collection("execution_logs").list(where={"video_id": video_id})}


async def update_video_details(video_id: str, patch: dict[str, Any]) -> dict:
    """Fusiona detalles sin reemplazar los campos de otras etapas."""
    from src.core.data import get_data_store
    _layout()
    _id(video_id, "video_id")
    async with get_data_store().coordination("content-video-" + video_id):
        if collection("content_videos").get(video_id) is None:
            raise ValueError("video no registrado")
        store = documents("content_video_details")
        details = {**(store.get(video_id) or {}), **patch}
        store.put(video_id, details)
        return details


async def index_production_assets(video_id: str, production_dir: Path, inventory) -> list[dict]:
    """Indexa archivos multimedia sin leerlos; una clave conserva su ID al reintentar."""
    import hashlib
    root = _layout().root.resolve()
    records = []
    for path, kind in inventory.assets(production_dir):
        key = path.relative_to(root).as_posix()
        asset_id = hashlib.sha256(f"{video_id}:{key}".encode()).hexdigest()
        records.append(await register_resource(video_id, key, kind=kind, asset_id=asset_id))
    return records


async def register_recording(video_id: str, recording_id: str, *, outputs: list[Path],
                             log_id: str, duration: str, locale: str = "es-419",
                             revision: str | None = None, title: str = "") -> dict:
    """Agrega una grabación y sus archivos sin duplicar sus bytes."""
    import hashlib
    from src.core.data import get_data_store
    _id(video_id, "video_id")
    _id(recording_id, "recording_id")
    from src.core.markets import normalize_locale
    locale = normalize_locale(locale)
    if revision is not None and not re.fullmatch(r"rev-\d{3,}", revision):
        raise ValueError("revision inválida")
    refs = []
    for path in outputs:
        from src.config.content_paths import content_key
        key = content_key(path)
        asset_id = hashlib.sha256(f"{video_id}:{key}".encode()).hexdigest()
        refs.append((await register_resource(video_id, key, kind="video", asset_id=asset_id))["asset_id"])
    async with get_data_store().coordination("content-video-" + video_id):
        store = documents("content_video_details")
        details = store.get(video_id) or {}
        recordings = dict(details.get("recordings") or {})
        recordings[recording_id] = {"recording_id": recording_id, "asset_ids": refs,
                                    "log_id": log_id, "duration": duration, "locale": locale,
                                    "revision": revision, "title": title}
        details["recordings"] = recordings
        store.put(video_id, details)
    return recordings[recording_id]
