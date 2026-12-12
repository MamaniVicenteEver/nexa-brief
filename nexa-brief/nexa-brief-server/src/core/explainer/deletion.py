"""Inventory the private episode and its dependent Explainer work."""

from __future__ import annotations

import json
from pathlib import Path

from src.config.media_paths import category_folder
from src.config.settings import settings
from src.core.data import collection, documents
from src.core.explainer.catalog import video_roots
from src.core.explainer.production_templates import shared_demo
from src.core.prepared_video_deletion import (
    ACTIVE, DeletionError, Inventory, checked_path, identifier, profile, render_roots, rows,
)
from src.core.task_ownership import task_is_owned


def _registered_path(ident: str, production: dict | None) -> Path | None:
    layout = profile()
    details = documents("content_video_details").get(ident) or {}
    key = details.get("folder_key")
    if key:
        path = Path(key)
        if (path.is_absolute() or len(path.parts) != 3 or path.parts[0] != "productions"
                or path.name != ident):
            raise DeletionError("La ruta registrada del episodio no coincide con su identidad.")
        identifier(path.parts[1])
        return checked_path(layout.root / path)
    if production:
        return checked_path(layout.productions_dir / identifier(production.get("folder")) / ident)
    return None


def _usage_logs(plan: Inventory, content_key: str, production_ids: set[str]):
    for row in collection("execution_logs").list({"kind": "usage_trace"}):
        links = row.get("production_links") or []
        removed = [link for link in links if link.get("production_id") in production_ids
                   or link.get("content_key") == content_key]
        direct = row.get("content_key") == content_key
        if not direct and not removed:
            continue
        kept = [link for link in links if link not in removed]
        if kept or (row.get("content_key") and not direct):
            plan.patches[("execution_logs", row["log_id"])] = {
                "production_links": kept, "content_key": None if direct else row.get("content_key"),
            }
            continue
        key = row.get("key")
        if key:
            path = profile().root / key
            if not path.is_relative_to(profile().logs_dir / "usage" / "traces"):
                raise DeletionError("La traza del episodio tiene una ruta inesperada.")
            plan.add(path)
        plan.drop("execution_logs", row)


def _check_recordings(plan: Inventory, root: Path) -> None:
    if not root.is_dir():
        return
    for candidate in root.rglob("*.mp4"):
        part_names = candidate.relative_to(root).parts[:-1]
        if not any(part == "preview" or part.startswith("preview-") for part in part_names):
            plan.blockers.add("El proyecto ya tiene un render completo o una grabación sin clasificar.")
            return


def inventory(_kind: str, ident: str) -> Inventory:
    layout = profile()
    productions = rows("explainer_productions", video_id={ident})
    if len(productions) > 1:
        raise DeletionError("Más de una producción usa este identificador.")
    production = productions[0] if productions else None
    registered = _registered_path(ident, production)
    candidates = {root / ident for root in video_roots() if (root / ident).exists() or (root / ident).is_symlink()}
    if registered and (registered.exists() or registered.is_symlink()):
        candidates.add(registered)
    if len(candidates) > 1:
        raise DeletionError("Hay más de una carpeta con este identificador.")
    path = next(iter(candidates), registered)
    if shared_demo(settings.templates_dir, ident) is not None:
        raise DeletionError("La demo oficial forma parte del diseño y no se puede eliminar.")
    if path is None:
        raise DeletionError("No se encontró el episodio en el perfil activo.", 404)
    checked_path(path)
    if registered and path != registered:
        raise DeletionError("La carpeta del episodio no coincide con el registro.")
    manifest_path = path / "manifest.json"
    manifest = json.loads(checked_path(manifest_path).read_text()) if manifest_path.is_file() else {}
    if not manifest and not production and not collection("content_videos").get(ident):
        raise DeletionError("No se pudo acreditar la identidad de esta carpeta.")
    if manifest.get("demo") or manifest.get("is_new_design"):
        raise DeletionError("La demo del diseño está protegida.")
    if manifest.get("video_id") not in (None, ident):
        raise DeletionError("El manifiesto tiene otro identificador.")
    if production and manifest.get("production_id") not in (None, production["production_id"]):
        raise DeletionError("El manifiesto pertenece a otra producción.")

    plan = Inventory(str(manifest.get("title") or (production or {}).get("topic") or ident), {ident})
    plan.add_project(path)
    content_key = path.relative_to(layout.root).as_posix()
    production_ids = {identifier(row["production_id"]) for row in productions}
    if any(row.get("state") in ACTIVE or task_is_owned("explainer", row["production_id"])
           for row in productions):
        plan.blockers.add("Espera a que termine la preparación del video.")
    for row in productions:
        plan.drop("explainer_productions", row)
    for production_id in production_ids:
        plan.add(layout.system_dir / "uploads" / "explainer" / production_id)
        plan.add(layout.runtime_dir / "host-media" / f"{production_id}.json")
        plan.add(layout.data_dir / "explainer" / "uploads" / production_id)
        old_logs = layout.data_dir / "explainer" / "logs"
        for logfile in old_logs.glob(f"{production_id}.*"):
            plan.add(logfile)

    if manifest.get("status") == "renderizado" or (production or {}).get("state") == "done":
        plan.blockers.add("El episodio está registrado como renderizado.")
    plan.add(layout.logs_dir / "videos" / ident)
    plan.add(layout.runtime_dir / "recordings" / ident)
    plan.add(layout.data_dir / "explainer" / "optional-cards" / path.parent.name / f"{ident}.json")
    old_recordings = layout.data_dir / "explainer" / "recordings" / ident
    plan.add(layout.data_dir / "explainer" / "youtube-covers" / ident)
    plan.add(old_recordings)
    _check_recordings(plan, checked_path(old_recordings))
    _check_recordings(plan, checked_path(path / "render"))
    for directory in path.glob("languages/*/revisions/*/render"):
        _check_recordings(plan, checked_path(directory))
    folders = {path.parent.name, category_folder(path.parent.name)}
    for root in render_roots(layout):
        bases = [root / ident, *(root / "videos" / folder / ident for folder in folders)]
        for directory in bases:
            plan.add(directory)
            _check_recordings(plan, directory)

    linked_jobs = plan.collect("jobs", video_id={ident})
    job_ids = {identifier(row["job_id"]) for row in linked_jobs}
    for row in linked_jobs:
        if row.get("kind") == "localization":
            plan.add(layout.runtime_dir / "localization" / identifier(row["job_id"]))
            if row.get("status") in ACTIVE or task_is_owned("localization", row["job_id"]):
                plan.blockers.add("Hay una edición de idioma en curso.")
        elif row.get("stage") not in {"failed", "pending"}:
            plan.blockers.add("El proyecto tiene una grabación registrada.")
    editorial = plan.collect("editorial_preparations", video_id={ident})
    if any(row.get("state") in ACTIVE for row in editorial) or task_is_owned("editorial-preparation", ident):
        plan.blockers.add("Hay una preparación editorial en curso.")
    plan.collect("video_localizations", video_id={ident})
    plan.collect("video_localization_revisions", video_id={ident})
    _usage_logs(plan, content_key, production_ids)
    plan.metadata({ident}, job_ids | {ident}, production_ids)
    return plan
