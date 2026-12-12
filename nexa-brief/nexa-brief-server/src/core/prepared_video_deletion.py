"""Plan and finish removal of one unrendered project in the active profile."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from functools import wraps
from inspect import signature
from pathlib import Path

from src.adapters.data.job_output_paths import checked_profile_path
from src.config.profile_layout import layout_for_settings, resolve_profile_layout
from src.config.settings import settings
from src.core.data import collection, documents
from src.core.task_ownership import TaskLease

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
JOURNAL = "prepared_video_deletions"
LEGACY_USAGE_FILES = {"usage": Path("work/usage.jsonl"), "usage_summary": Path("usage.json")}
ACTIVE = {"queued", "running", "creating", "producing", "finishing", "recording",
          "generating", "publishing", "preparing", "previewing", "rendering"}


class DeletionError(ValueError):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def identifier(value: str) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise DeletionError("Identificador de proyecto inválido.", 422)
    return value


def profile():
    layout = layout_for_settings(settings)
    if layout.schema_version < 2:
        raise DeletionError("El proyecto debe pertenecer a un perfil de almacenamiento activo.")
    return layout


def render_roots(layout):
    local = resolve_profile_layout(layout.root, layout.schema_version).renders_dir
    return tuple(dict.fromkeys((layout.renders_dir, local)))


def _roots():
    layout = profile()
    return (layout.productions_dir, layout.sandbox_dir, layout.logs_dir, layout.data_dir,
            layout.runtime_dir, layout.system_dir / "uploads", *render_roots(layout))


def checked_path(path: Path) -> Path:
    layout = profile()
    for root in _roots():
        if path != root and path.is_relative_to(root):
            try:
                return checked_profile_path(path, root, layout.root, allow_external=root == layout.renders_dir)
            except (OSError, ValueError, RuntimeError) as exc:
                raise DeletionError("Una ruta del proyecto no se puede verificar en el perfil activo.") from exc
    raise DeletionError("Una ruta del proyecto está fuera del almacenamiento autorizado.")


@contextmanager
def lock_ids(ids, *, exclusive: bool = True):
    with ExitStack() as stack:
        for ident in sorted(set(ids)):
            lease = TaskLease("prepared-video", identifier(ident), exclusive=exclusive)
            if not lease.acquire():
                raise DeletionError("El proyecto está ocupado. Intenta de nuevo cuando termine.")
            stack.callback(lease.release)
        yield


@contextmanager
def writing(ident: str):
    """Use when admitting work on an existing video, draft or promo session."""
    if layout_for_settings(settings).schema_version < 2:
        yield
        return
    with lock_ids((ident,), exclusive=False):
        if any(ident in plan["identity"] for plan in documents(JOURNAL).all_documents().values()):
            raise DeletionError("La eliminación de este proyecto está pendiente.")
        yield


def guards_project(argument: str, *, field: str | None = None):
    """Hold a shared project lease while a task can write its files or metadata."""
    def decorate(func):
        parameters = signature(func)

        @wraps(func)
        async def wrapped(*args, **kwargs):
            target = parameters.bind(*args, **kwargs).arguments[argument]
            ident = getattr(target, field) if field else target
            with writing(ident):
                return await func(*args, **kwargs)
        return wrapped
    return decorate


def rows(name: str, **filters):
    matched = {}
    records = collection(name)
    for key, values in filters.items():
        for value in values:
            for row in records.list(where={key: value}):
                matched[row[records.key_field]] = row
    return list(matched.values())


def scoped_project(key: str | None) -> Path | None:
    parts = Path(key).parts if isinstance(key, str) else ()
    if len(parts) == 3 and parts[0] in {"productions", "sandbox"} and all(_ID.fullmatch(part) for part in parts):
        return Path(*parts)
    return None


@dataclass
class Inventory:
    title: str
    identity: set[str] = field(default_factory=set)
    project_folders: set[Path] = field(default_factory=set)
    targets: set[Path] = field(default_factory=set)
    records: dict[tuple[str, str], dict] = field(default_factory=dict)
    docs: set[tuple[str, str]] = field(default_factory=set)
    patches: dict[tuple[str, str], dict] = field(default_factory=dict)
    blockers: set[str] = field(default_factory=set)

    def add(self, path: Path):
        self.targets.add(checked_path(path))

    def add_project(self, path: Path):
        self.add(path)
        self.project_folders.add(path)

    def owns(self, path: Path) -> bool:
        return any(path.is_relative_to(candidate) for candidate in self.targets)

    def drop(self, namespace: str, row: dict):
        self.records[(namespace, row[collection(namespace).key_field])] = row

    def collect(self, namespace: str, **filters):
        found = rows(namespace, **filters)
        for row in found:
            self.drop(namespace, row)
        return found

    def collect_logs(self, video_ids: set[str], production_ids: set[str]) -> None:
        layout = profile()
        projects = {path.relative_to(layout.root) for path in self.project_folders}
        historical_keys = {str(folder / tail) for folder in projects for tail in LEGACY_USAGE_FILES.values()}
        logs = collection("execution_logs").list()
        planned_keys = set()
        for row in logs:
            key = row.get("key")
            kind = row.get("kind")
            owner = scoped_project(row.get("content_key"))
            identity = ("execution_logs", row["log_id"])
            if identity in self.records or identity in self.patches:
                continue  # Preserve decisions about shared usage traces.
            if (row.get("video_id") not in video_ids and row.get("production_id") not in production_ids
                    and not (kind in LEGACY_USAGE_FILES and owner in projects)
                    and key not in historical_keys):
                continue

            relative = Path(key) if key is not None else None
            if relative is not None and (relative.is_absolute() or not relative.parts or ".." in relative.parts):
                self.blockers.add("Hay un registro de log fuera del perfil.")
                continue
            path = layout.root / relative if relative is not None else None
            if relative is not None and (suffix := LEGACY_USAGE_FILES.get(kind)):
                depth = len(suffix.parts)
                if relative.parts[-depth:] == suffix.parts:
                    historical_owner = scoped_project(str(Path(*relative.parts[:-depth])))
                    if historical_owner is not None:
                        if row.get("content_key") not in (None, historical_owner.as_posix()):
                            self.blockers.add("La ruta del registro de consumo no coincide con su proyecto.")
                            continue
                        owner = historical_owner
            if owner is not None and owner not in projects:
                # Sandbox and production can reuse a slug without sharing files.
                if path is not None and self.owns(path):
                    self.blockers.add("Otro registro usa el mismo archivo de log.")
                continue

            if path is not None:
                if not path.is_relative_to(layout.logs_dir):
                    suffix = LEGACY_USAGE_FILES.get(kind)
                    if owner not in projects or suffix is None or relative != owner / suffix:
                        self.blockers.add("Hay un registro de log fuera del perfil.")
                        continue
                    if path.is_dir():
                        self.blockers.add("El registro de consumo no corresponde a un archivo.")
                        continue
                self.add(path)
                planned_keys.add(key)
            self.drop("execution_logs", row)

        if any(row.get("key") in planned_keys and ("execution_logs", row["log_id"]) not in self.records
               for row in logs):
            self.blockers.add("Otro registro usa el mismo archivo de log.")

    def metadata(self, video_ids: set[str], job_ids: set[str], production_ids: set[str]):
        """Remove the owned graph and leave independent schedule slots and library bytes."""
        for video_id in video_ids:
            recordings = (documents("content_video_details").get(video_id) or {}).get("recordings") or {}
            if any(str(record.get("duration")) == "full" for record in recordings.values()):
                self.blockers.add("El proyecto ya tiene un render completo.")
            self.docs.add(("content_video_details", video_id))
        self.collect("content_videos", video_id=video_ids)
        resources = self.collect("content_resources", video_id=video_ids)
        for resource in resources:
            if resource.get("storage_key", "").startswith("renders/"):
                from src.core.content_registry import resolve_resource_path
                path = resolve_resource_path(resource["storage_key"])
                if not self.owns(path):
                    self.blockers.add("Hay una salida de render fuera de las carpetas verificadas.")
        self.collect_logs(video_ids, production_ids)
        for namespace in ("history_events", "notifications", "template_configs"):
            self.collect(namespace, job_id=job_ids)
        for job_id in job_ids:
            for namespace in ("progress", "template_config_files"):
                self.docs.add((namespace, job_id))
            from src.core.publish_log import list_published_for_job
            if list_published_for_job(job_id):
                self.blockers.add("Hay publicaciones vinculadas a este proyecto.")
        for entry in self.collect("queue_entries", job_id=job_ids, video_id=video_ids):
            if entry.get("status") in {"queued", "publishing", "published", "outcome_unknown"}:
                self.blockers.add("Cancela la programación activa antes de eliminar el proyecto.")
        workflows = rows("schedule_workflows", video_id=video_ids, production_id=production_ids,
                         record_job_id=job_ids)
        for row in workflows:
            if row.get("state") != "cancelled":
                self.blockers.add("Cancela la programación activa antes de eliminar el proyecto.")
            else:
                self.drop("schedule_workflows", row)
        # Agenda items can be reused to prepare another video.
        for row in rows("content_plan", production_id=production_ids):
            self.patches[("content_plan", row["item_id"])] = {"production_id": None}
        self.collect("media_plans", draft_id=self.identity, job_id=job_ids)
        for key, row in documents("legacy_path_aliases").all_documents().items():
            if self.references_owned_path(row.get("storage_key")) or self.references_owned_path(row.get("legacy_key")):
                self.docs.add(("legacy_path_aliases", key))
        self.check_shared_references()

    def references_owned_path(self, value) -> bool:
        if not isinstance(value, str) or not value:
            return False
        path = Path(value)
        if path.is_absolute():
            return self.owns(path)
        layout = profile()
        if path.parts[:1] == ("renders",):
            return any(self.owns(root.joinpath(*path.parts[1:])) for root in render_roots(layout))
        return self.owns(layout.root / path)

    def check_shared_references(self):
        for namespace, fields in {
            "jobs": ("output_dir", "render_dir", "log_dir", "file_paths", "format_paths"),
            "content_resources": ("storage_key",),
            "image_assets": ("path", "storage_key"),
            "music_assets": ("path", "storage_key"),
            "video_assets": ("path", "storage_key"),
            "sound_assets": ("path", "storage_key"),
        }.items():
            store = collection(namespace)
            for row in store.list():
                if (namespace, row[store.key_field]) in self.records:
                    continue
                for key in fields:
                    value = row.get(key)
                    paths = value.values() if isinstance(value, dict) else (value,)
                    if any(self.references_owned_path(p) for p in paths):
                        self.blockers.add("Otro proyecto o la biblioteca usa archivos de esta carpeta.")
                        break
        for key, job in documents("draft_jobs").all_documents().items():
            if ("draft_jobs", key) in self.docs:
                continue
            if any(self.references_owned_path(value) for value in (job.get("artifacts") or {}).values()):
                self.blockers.add("Otro borrador usa archivos de esta carpeta.")

    def freeze(self, kind: str, ident: str) -> dict:
        # Parent folders supersede child paths so the inventory can be retried.
        paths = sorted((p for p in self.targets if not any(q in self.targets for q in p.parents)),
                       key=str)
        contents = {
            "kind": kind, "project_id": ident, "title": self.title,
            "identity": sorted(self.identity | {ident}), "blockers": sorted(self.blockers),
            "paths": [[str(p), _inode(p)] for p in paths if p not in self.project_folders],
            "project_folders": [[str(p), _inode(p)] for p in paths if p in self.project_folders],
            "records": [list(key) for key in sorted(self.records)],
            "documents": [list(key) for key in sorted(self.docs)],
            "patches": [[*key, patch] for key, patch in sorted(self.patches.items())],
        }
        observed = [self.records[key] for key in sorted(self.records)]
        payload = json.dumps([contents, observed], sort_keys=True, default=str).encode()
        return {**contents, "snapshot": hashlib.sha256(payload).hexdigest()}


def _inode(path: Path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return [info.st_dev, info.st_ino, path.is_dir()]


def _inspect(kind: str, ident: str) -> dict:
    profile()
    if kind == "explainer":
        from src.core.explainer.deletion import inventory
    elif kind in {"draft", "promo"}:
        from src.core.nodemotion.deletion import inventory
    else:
        raise DeletionError("Tipo de proyecto desconocido.", 422)
    try:
        return inventory(kind, ident).freeze(kind, ident)
    except (OSError, ValueError, RuntimeError) as exc:
        if isinstance(exc, DeletionError):
            raise
        raise DeletionError("No se pudieron verificar todos los archivos y registros del proyecto.") from exc


def _key(kind: str, ident: str) -> str:
    return f"{kind}-{ident}"


def _public(plan: dict) -> dict:
    return {key: plan[key] for key in ("project_id", "title", "snapshot", "blockers")} | {
        "path_count": sum(state is not None for _, state in plan["paths"] + plan["project_folders"]),
        "resuming": bool(plan.get("resuming")),
    }


def preview(kind: str, ident: str) -> dict:
    ident = identifier(ident)
    pending = documents(JOURNAL).get(_key(kind, ident))
    return _public(pending or _inspect(kind, ident))


def _remove(paths, project_folders) -> None:
    verified = []
    for name, expected in paths + project_folders:
        path = checked_path(Path(name))
        current = _inode(path)
        if current is None:
            continue  # An earlier attempt already removed this target.
        if current != expected:
            raise DeletionError("La identidad de una carpeta cambió. Se detuvo la eliminación.")
        if path.is_dir():
            for child in path.rglob("*"):
                if not child.is_symlink() and child.is_dir() and (
                    child.stat().st_dev != current[0] or child.is_mount()
                ):
                    raise DeletionError("El proyecto contiene un punto de montaje.")
        verified.append(path)
    for path in verified:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    if any(Path(name).exists() or Path(name).is_symlink() for name, _ in paths + project_folders):
        raise DeletionError("Quedaron archivos del proyecto. Vuelve a intentar la eliminación.", 500)


async def _apply(plan: dict):
    await asyncio.to_thread(_remove, plan["paths"], plan["project_folders"])
    for namespace, ident, patch in plan["patches"]:
        await collection(namespace).update(ident, patch)
    for namespace, ident in plan["documents"]:
        await documents(namespace).adelete(ident)
    anchors = {"drafts", "explainer_productions", "promo_chat_sessions"}
    for namespace, ident in sorted(plan["records"], key=lambda key: key[0] in anchors):
        await collection(namespace).delete(ident)
    if (any(collection(namespace).get(ident) is not None for namespace, ident in plan["records"])
            or any(documents(namespace).get(ident) is not None for namespace, ident in plan["documents"])):
        raise DeletionError("Quedaron registros del proyecto. Vuelve a intentar la eliminación.", 500)


async def delete(kind: str, ident: str, snapshot: str) -> None:
    ident = identifier(ident)
    journal = documents(JOURNAL)
    key = _key(kind, ident)
    plan = journal.get(key) or _inspect(kind, ident)
    with lock_ids(plan["identity"]):
        pending = journal.get(key)
        plan_now = pending or _inspect(kind, ident)
        if plan_now["identity"] != plan["identity"] or plan_now["snapshot"] != snapshot:
            raise DeletionError("El proyecto cambió. Revisa la confirmación antes de volver a intentar.")
        if plan_now["blockers"]:
            raise DeletionError(" ".join(plan_now["blockers"]))
        if not pending:
            await journal.aput(key, {**plan_now, "resuming": True})
        try:
            await _apply(plan_now)
            await journal.adelete(key)
        except OSError as exc:
            raise DeletionError("La limpieza quedó pendiente. Vuelve a intentar para completarla.", 500) from exc
