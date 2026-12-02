"""Filesystem and host tools for reviewed principal design demos."""
from __future__ import annotations

import asyncio
import errno
import hashlib
import io
import json
import math
import os
import posixpath
import re
import shutil
import signal
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from src.adapters.showcase.filesystem import _safe, _write
from src.adapters.data.file_locks import AsyncFileLock
from src.config.content_paths import sandbox_root
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.data import collection, coordination
from src.core.design_production import ProductionConflict, ProductionError
from src.core.explainer.production_templates import ID, definitions
from src.core.task_ownership import start_owned_task, task_is_owned

PREFIX = "/api/v1/explainer/files/"
VALIDATION_VERSION = 4
FIELDS = ("youtube_title", "youtube_description", "instagram_title", "instagram_description",
          "facebook_title", "facebook_description", "tiktok_caption")


def design_id(folder, project):
    return "sandbox-" + hashlib.sha256(f"{folder}/{project}".encode()).hexdigest()[:24]


def fingerprint(directory: Path):
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory)
        if any(p in {"work", "render", "thumbnails", "__pycache__"} for p in relative.parts):
            continue
        if path.is_symlink():
            raise ProductionError("El diseño contiene enlaces simbólicos")
        if not path.is_file() or relative.as_posix() in {"publish.json"}:
            continue
        digest.update(str(relative).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _known_duration(directory: Path):
    """Reuse existing scene or transcription metadata; never render to measure."""
    for relative, key in (('assets/scene.json', 'scene'), ('assets/lyrics.json', 'lyrics')):
        try:
            data = json.loads((directory / relative).read_text())
            value = data.get('duration') if key == 'scene' else (data.get('metadata') or {}).get('duration')
            if not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and value > 0:
                return value
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return None


def _review_notes(info):
    notes = info.get('notes')
    if not isinstance(notes, list):
        return []
    return [note for note in notes if isinstance(note, str)
            and any(word in note.lower() for word in ('no verificado', 'pendiente', 'licencia'))]


def _existing_card_poster(layout, source, folder, project):
    """Read a valid existing Sandbox card image; preserve any project poster."""
    if _safe(source, 'assets', 'thumbnails', 'poster.jpg').exists():
        return None
    cached = _safe(layout.cache_dir, 'sandbox-thumbs', folder, project + '.jpg')
    if not cached.is_file() or cached.stat().st_size > 10_000_000:
        return None
    try:
        from PIL import Image
        data = cached.read_bytes()
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        return data
    except (OSError, ValueError):
        return None


def _write_card_poster(target, data):
    if data is None:
        return
    path = _safe(target, 'assets', 'thumbnails', 'poster.jpg')
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves any poster that appeared concurrently.
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _remove_added_card_poster(target, expected):
    if not expected:
        return
    path = _safe(target, 'assets', 'thumbnails', 'poster.jpg')
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
        path.unlink()


def _activate_category(category, *, restore=None):
    from src.core.category_creation import _config_lock, _write_config_atomically
    from src.core.categories import reload_categories
    path = settings.niches_path
    with _config_lock(path):
        config = json.loads(path.read_text())
        node = config['categories'].get(category)
        if node is None:
            raise ProductionError('La categoría seleccionada ya no existe')
        if restore is None:
            node['status'] = 'active'
        elif node.get('status') == 'active':
            node['status'] = restore
        _write_config_atomically(path, config)
    reload_categories()


def rewrite_references(text, old_folder, project, new_folder, namespace="bundled", relative_file="index.html"):
    old = f"sandbox/{old_folder}/{project}"
    new = f"{namespace}/{new_folder}/{project}"
    text = text.replace(PREFIX + old + "/", PREFIX + new + "/")

    def replace(match):
        quote, value = match.group(1), match.group(2)
        if any(c.isspace() for c in value):
            return match.group(0)
        parsed = urlsplit(value)
        path = posixpath.normpath(posixpath.join(old, posixpath.dirname(relative_file), parsed.path))
        # Scene JSON can contain media paths resolved by the page at the
        # project root, rather than by the location of the JSON itself.
        # Prefer that interpretation only for explicitly shared namespaces.
        if relative_file.endswith('.json'):
            from src.config.content_paths import is_shared_template_key
            root_relative = posixpath.normpath(posixpath.join(old, parsed.path))
            if is_shared_template_key(tuple(root_relative.split('/'))):
                path = root_relative
        if path.startswith(old + "/"):
            return match.group(0)
        if not path.startswith(("sandbox/", "_tools/")):
            # Component demo media resolve from assets/, one level below the
            # wrapper. Canonicalise only explicit shared engine references.
            shared = re.fullmatch(r"(?:\.\./)+([a-z][a-z0-9_-]+/_(?:atlas|mapas|vida|tactico|pizarra|avatar|player|engine)/.+)", parsed.path)
            candidate = posixpath.normpath("sandbox/" + shared[1]) if shared else ""
            engine = "/".join(shared[1].split("/")[:2]) if shared else ""
            if not shared or not candidate.startswith("sandbox/" + engine + "/"):
                raise ProductionError("Una referencia relativa sale de los motores compartidos")
            path = candidate
        target = urlunsplit(("", "", PREFIX + path, parsed.query, parsed.fragment))
        return quote + target + quote

    return re.sub(r"([\"'])(\.\./[^\"'\n]+)\1", replace, text)


def refresh_thumbnail_signatures(video, verified=None):
    """Reconcile stamps after a route-only move without recapturing images."""
    from src.core.explainer import thumbnails
    for option, spec in thumbnails.intro_specs(video).items():
        signature = thumbnails._capture_digest(video, spec)
        for orientation in ('16x9', '9x16'):
            image = thumbnails.thumbnail_file(video, option, orientation)
            stamp = image.with_suffix('.sha256')
            if image.is_file() and stamp.is_file() and (verified is None or (option, orientation) in verified):
                stamp.write_text(signature, encoding='utf-8')


def _definition_directory(templates, ident):
    from src.core.agent.registry import definition_file
    legacy = _safe(templates, "_tools", "design-definitions", ident)
    if (legacy / ".production-transaction.json").is_file():
        return legacy
    return definition_file(templates, ident).parent


def _writable_directory(path):
    """Check the nearest existing parent without creating anything."""
    path = Path(path)
    while not path.exists() and path != path.parent:
        path = path.parent
    return path.is_dir() and os.access(path, os.W_OK | os.X_OK)


def _permission_issues(source, target, definition, shared):
    issues = []
    if not _writable_directory(source.parent):
        issues.append('La aplicación no tiene permiso para mover el proyecto de Sandbox')
    for directory in (source, *(p for p in source.rglob('*') if not p.is_symlink() and p.is_dir())):
        if not os.access(directory, os.R_OK | os.W_OK | os.X_OK):
            issues.append(f'La aplicación no tiene permiso para gestionar el directorio {directory.relative_to(source)}')
            break
    if not _writable_directory(target.parent):
        issues.append('La aplicación no tiene permiso para escribir en la categoría de destino')
    if not _writable_directory(definition if shared else definition.parent):
        issues.append('La aplicación no tiene permiso para registrar la definición del diseño')
    return issues


def _owner(path, fallback=None):
    try:
        info = path.stat()
    except FileNotFoundError:
        return fallback
    return [info.st_uid, (info.st_mode >> 6) & 7]


def _retain_owner(path, owner, *, directory=False):
    if owner is None:
        return
    from src.adapters.showcase.owner_access import retain_owner
    retain_owner(path, owner[0], owner[1], directory=directory)
    fd = os.open(path, os.O_RDONLY | (getattr(os, 'O_DIRECTORY', 0) if directory else 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_owned(path, value, owner, *, acl_template=None):
    # Configure the new inode before replacing the old one, so an ACL failure
    # cannot leave the existing file inaccessible.
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    previous = path if path.is_file() else acl_template
    fd, name = tempfile.mkstemp(prefix='.showcase-', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        if previous is not None:
            from src.adapters.showcase.owner_access import copy_access
            copy_access(previous, temporary)
        _retain_owner(temporary, owner)
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


async def _run_transfer(function, *args):
    """Do not start rollback while a cancelled filesystem worker still runs."""
    worker = asyncio.create_task(asyncio.to_thread(function, *args))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        try:
            await worker
        finally:
            raise


class FilesystemDesignProduction:
    def __init__(self, showcase=None, capture=None):
        if showcase is None:
            from src.adapters.showcase.filesystem import FilesystemShowcaseAdapter
            showcase = FilesystemShowcaseAdapter.from_settings()
        self.showcase = showcase
        self.capture = capture
        self.layout = layout_for_settings(settings)

    def _source(self, folder, project):
        if not all(isinstance(p, str) and ID.fullmatch(p) for p in (folder, project)):
            raise ProductionError("Identificador inválido")
        source = _safe(sandbox_root(), folder, project)
        if source.is_dir():
            return source, False
        ident = design_id(folder, project)
        from src.config.content_paths import production_root
        from src.core.content_registry import get_video
        # The content registry exists only in profile layouts v2 and newer.
        # A missing v1 sandbox project must continue to the shared definitions.
        registered = get_video(project) if self.layout.schema_version >= 2 else None
        key = ((registered or {}).get('details') or {}).get('folder_key', '')
        parts = key.split('/')
        if len(parts) == 3 and parts[0] == 'productions' and parts[2] == project:
            directory = _safe(production_root(), parts[1], project)
            marker = directory / 'work/production/origin.json'
            if marker.is_file() and json.loads(marker.read_text()).get('origin') == f'{folder}/{project}':
                return directory, True
        for design, directory in definitions(settings.templates_dir):
            marker = design.get('production_template') or {}
            if design["id"] == ident or (marker.get('origin_folder'), marker.get('project_id')) == (folder, project):
                return directory, True
        raise FileNotFoundError("Diseño no encontrado")

    @staticmethod
    def _record_path(source):
        return _safe(source, "work", "production", "preparation.json")

    def _record(self, source):
        path = self._record_path(source)
        try:
            value = json.loads(path.read_text())
            return value if isinstance(value, dict) else {}
        except FileNotFoundError:
            return {}

    def _shared_contract(self, folder, project, info):
        """Find a matching existing design without duplicating its catalog or cache."""
        if info.get('is_new_design') is not True:
            return None
        item = self.showcase.projects._item(folder, project, self.showcase.projects._shared_ids())
        if not item or item['managed']:
            return None
        contract = self.showcase._definition(item['design_id'])
        engine = info.get('engine')
        same_engine = bool(contract and contract[0].get('engine_id') == engine)
        # A kit design declares "explainer-kit:<design-id>" in Sandbox while
        # its shared catalog declares the common engine as "explainer-kit".
        kit_design = (isinstance(engine, str) and engine.startswith('explainer-kit:')
                      and engine.removeprefix('explainer-kit:') == item['design_id']
                      and contract and contract[0].get('engine_id') == 'explainer-kit')
        if not same_engine and not kit_design:
            return None
        return item['design_id'], contract[0], contract[1]

    def _review_info(self, folder, project, info):
        shared = self._shared_contract(folder, project, info)
        if shared and not info.get('visual_styles') and shared[1].get('visual_styles'):
            return {**info, 'visual_styles': shared[1]['visual_styles']}
        return info

    def _styles(self, info):
        from types import SimpleNamespace
        from src.adapters.showcase.styles import list_styles
        # Read the public style declaration without resolving the design again:
        # project discovery itself calls inspect(). Hidden drafts work as well.
        raw = {'id': 'preparation', 'visual_styles': info.get('visual_styles') or {}, 'episodes': []}
        source = SimpleNamespace(templates=settings.templates_dir, get_design=lambda _: raw)
        return list_styles(source, 'preparation')

    def inspect(self, folder, project):
        source, moved = self._source(folder, project)
        info = json.loads(_safe(source, "info.json").read_text()) if (source / "info.json").is_file() else {}
        manifest = json.loads((source / 'manifest.json').read_text()) if (source / 'manifest.json').is_file() else {}
        record = self._record(source)
        draft = record.get("draft", {})
        principal = draft.get('demo') if isinstance(draft.get('demo'), bool) else (
            info.get('is_new_design') is True or manifest.get('demo') is True)
        info = {**info, 'is_new_design': principal}
        shared = self._shared_contract(folder, project, info) if not moved else None
        if moved and manifest.get('design'):
            registered = self.showcase._definition(manifest['design'])
            marker = (registered[0].get('production_template') or {}) if registered else {}
            if registered and source.is_relative_to(settings.templates_dir) and marker.get('folder') == source.relative_to(settings.templates_dir).as_posix():
                shared = (manifest['design'], *registered)
                if not info.get('visual_styles') and registered[0].get('visual_styles'):
                    info = {**info, 'visual_styles': registered[0]['visual_styles']}
        info = self._review_info(folder, project, info) if not moved else info
        ident = shared[0] if shared else manifest.get('design') or design_id(folder, project)
        from src.core.categories import explainer_folders
        default_category = explainer_folders().get(folder, "")
        if not draft:
            draft = {"title": info.get("title") or project,
                     "description": info.get("summary") or "Ficha técnica pendiente de completar",
                     "publication": {}, "demo": info.get('is_new_design') is True,
                     "category": default_category, "shared_categories": []}
        styles = self._styles(info)
        draft = {**draft, 'poster_styles': draft.get('poster_styles') or
                 ([styles['default']] if styles.get('default') else [])}
        issues = self._issues(source, info, draft, shared, already_production=moved)
        state = record.get("state", "draft")
        if state in {'queued', 'validating'} and not task_is_owned('design-validation', design_id(folder, project)):
            state = 'failed'
            record['error'] = 'Validación interrumpida; vuelve a validar para continuar'
        if state == "ready" and record.get("fingerprint") != fingerprint(source):
            state = "draft"
            issues.append("Los archivos cambiaron después de validar; vuelve a validar")
        from src.adapters.showcase.technical_review import selection_signature
        if state == 'ready' and (record.get('validation_version') != VALIDATION_VERSION or
                record.get('selection_signature') != selection_signature(draft)):
            state = 'draft'
            issues.append('Verifica la selección y las rutas con el flujo técnico actualizado')
        if moved:
            state = "production"
        from src.core.categories import get_category
        category_node = get_category(draft.get('category', '').split('/', 1)[0])
        return {"folder": folder, "project_id": project, "design_id": ident,
                "state": state, "draft": draft, "issues": issues,
                "warnings": _review_notes(info),
                "error": record.get("error"), "can_pass": state == "ready" and not issues,
                "component_count": record.get("component_count", 0),
                "report": record.get("report"), "validation_version": VALIDATION_VERSION,
                "styles": [{"id": row["id"], "name": row["name"]} for row in styles["styles"]],
                "destination": f"{'bundled' if info.get('is_new_design') else 'productions'}/{category_node.folder if category_node else folder}/{project}"}

    @staticmethod
    def _categories(draft):
        from src.core.categories import get_category
        values = [draft.get("category"), *draft.get("shared_categories", [])]
        if len(values) != len(set(values)):
            raise ProductionError("La categoría principal y las referencias deben ser diferentes")
        for value in values:
            if not isinstance(value, str) or not get_category(value):
                raise ProductionError("Selecciona categorías existentes")
            root = get_category(value.split("/", 1)[0])
            if root.engine != "explainer_kit" or not root.folder:
                raise ProductionError("Esta categoría no admite diseños de video")
        return get_category(values[0].split("/", 1)[0]).folder

    def _issues(self, source, info, draft, shared=None, *, already_production=False):
        issues = []
        if info.get("is_new_design") is not True and not (source / "manifest.json").is_file():
            from src.core.explainer.promote import plan_promotion, PromoteError
            try:
                plan_promotion(source, force=True, category=draft.get('category'),
                               shared_categories=draft.get('shared_categories', []))
            except PromoteError:
                issues.append("Declara una demo principal o un episodio con manifest antes de verificar")
        try:
            self._categories(draft)
        except ProductionError as exc:
            issues.append(str(exc))
        if not draft.get("title", "").strip() or not draft.get("description", "").strip():
            issues.append("Completa el título y la descripción")
        available = {row['id'] for row in self._styles(info)['styles']}
        selected = draft.get('poster_styles') or []
        if any(style not in available for style in selected) or len(selected) != len(set(selected)):
            issues.append('Selecciona estilos existentes sin repetirlos')
        if not (source / 'index.html').is_file():
            issues.append('Falta index.html')
        if shared and shared[1].get('production_template') and not already_production:
            issues.append('Este diseño ya tiene una demo principal en producción')
        if info.get('is_new_design') is True and not isinstance(info.get('catalog'), dict) and not shared:
            issues.append('Falta el catálogo de componentes aislados del diseño principal')
        return issues

    async def save(self, folder, project, draft):
        if not isinstance(draft.get('demo'), bool):
            raise ProductionError('Selecciona demo principal o video derivado')
        async with coordination("showcase"):
            source, moved = self._source(folder, project)
            if moved:
                raise ProductionConflict("El diseño ya está en producción; edita su ficha")
            current = self._record(source)
            if current.get("state") in {"queued", "validating"} and task_is_owned('design-validation', design_id(folder, project)):
                raise ProductionConflict("Espera a que termine la validación")
            self._categories(draft)
            info = {**json.loads((source / 'info.json').read_text()), 'is_new_design': draft['demo']}
            styles = self._styles(self._review_info(folder, project, info))
            draft = {**draft, 'poster_styles': draft.get('poster_styles') or
                     ([styles['default']] if styles.get('default') else [])}
            if any(value not in {row['id'] for row in styles['styles']} for value in draft['poster_styles']):
                raise ProductionError('Selecciona estilos existentes')
            _write(self._record_path(source), {"state": "draft", "draft": draft})
        return self.inspect(folder, project)

    async def reset(self, folder, project):
        async with coordination("showcase"):
            source, moved = self._source(folder, project)
            if moved or (self._record(source).get("state") in {"queued", "validating"} and task_is_owned('design-validation', design_id(folder, project))):
                raise ProductionConflict("No se puede descartar este borrador ahora")
            self._record_path(source).unlink(missing_ok=True)
        return self.inspect(folder, project)

    async def validate(self, folder, project):
        async with coordination("showcase"):
            source, moved = self._source(folder, project)
            record = self._record(source)
            if moved or (record.get("state") in {"queued", "validating"} and task_is_owned('design-validation', design_id(folder, project))):
                return self.inspect(folder, project)
            status = self.inspect(folder, project)
            if status["issues"]:
                raise ProductionError("; ".join(status["issues"]))
            record.update(state="queued", draft=status["draft"], error=None)
            _write(self._record_path(source), record)
            start_owned_task("design-validation", design_id(folder, project), lambda: self._validate(folder, project))
        return self.inspect(folder, project)

    async def _validate(self, folder, project):
        from src.adapters.showcase.technical_review import review_files, selection_signature
        source, _ = self._source(folder, project)
        record = self._record(source)
        record.update(state='validating', error=None)
        _write(self._record_path(source), record)
        try:
            original = fingerprint(source)
            draft = record['draft']
            info = json.loads((source / 'info.json').read_text()) if (source / 'info.json').is_file() else {}
            info = {**info, 'is_new_design': draft['demo']}
            shared = self._shared_contract(folder, project, info)
            from src.config.content_paths import production_root
            target = (settings.templates_dir if info.get('is_new_design') else production_root()) / self._categories(draft) / project
            report = await asyncio.to_thread(review_files, source, folder, project, target, rewrite_references)
            if info.get('is_new_design'):
                ident = shared[0] if shared else design_id(folder, project)
                definition = _definition_directory(settings.templates_dir, ident)
                report['issues'].extend(_permission_issues(source, target, definition, shared))
            item = self.showcase.projects._item(folder, project, set())
            catalog = shared[2] if shared else self.showcase.projects._catalog(item)[0]
            if info.get('is_new_design') and (not catalog['entries'] or any(not e.get('summary') or not e.get('label') or
                    (e.get('preview_kind') == 'iframe' and not e.get('preview_url')) for e in catalog['entries'])):
                report['issues'].append('Cada componente necesita nombre, descripción y vista previa aislada')
            # Inventory only: missing posters never start a browser or an agent.
            from src.adapters.showcase.posters import poster_path, legacy_style_poster_path
            cache = self.layout.cache_dir
            inventory = []
            available_styles = self._styles(self._review_info(folder, project, info))['styles']
            for entry in catalog['entries']:
                url = entry.get('preview_url') or ''
                for style in draft.get('poster_styles', []) or ['']:
                    from src.adapters.showcase.posters import with_style
                    ident = shared[0] if shared else design_id(folder, project)
                    target_url = with_style(url, style)
                    revision = next((row.get('revision') for row in available_styles if row['id'] == style), None)
                    if revision:
                        target_url += ('&' if '?' in target_url else '?') + 'styleRevision=' + revision
                    engine = shared[1].get('engine_id') if shared else info.get('engine')
                    image = poster_path(cache, ident, '', entry['id'], '16x9', target_url, engine=engine)
                    previous = legacy_style_poster_path(cache, ident, '', entry['id'], '16x9', target_url, engine=engine)
                    inventory.append({'entry': entry['id'], 'style': style,
                                      'exists': image.is_file() or bool(previous and previous.is_file())})
            report['posters'] = inventory
            report['warnings'].append('Revisión visual manual pendiente; esta comprobación no genera imágenes')
            if fingerprint(source) != original:
                raise ProductionConflict('Los archivos cambiaron durante la revisión')
            if info.get('is_new_design'):
                from src.core.explainer.engine_locations import plan_engine_move
                try:
                    report['engine_move'] = plan_engine_move(settings.templates_dir, info.get('engine', ''),
                        self._categories(draft), shared[0] if shared else design_id(folder, project),
                        shared[1] if shared else None)
                except ValueError as exc:
                    report['issues'].append(str(exc))
            if not info.get('is_new_design'):
                from src.core.explainer.promote import plan_promotion, PromoteError
                try:
                    plan_promotion(source, force=True, category=draft['category'], shared_categories=draft['shared_categories'])
                except PromoteError as exc:
                    report['issues'].append(str(exc))
            record.update(state='failed' if report['issues'] else 'ready', fingerprint=original,
                selection_signature=selection_signature(draft), validation_version=VALIDATION_VERSION,
                component_count=len(catalog['entries']), report=report,
                error='; '.join(report['issues'])[:1500] if report['issues'] else None)
        except Exception as exc:
            record.update(state='failed', error=str(exc)[-1500:])
        _write(self._record_path(source), record)

    async def move(self, folder, project, selection):
        async with coordination("showcase"), AsyncFileLock(settings.templates_dir / '.pass-to-production.lock'):
            source, moved = self._source(folder, project)
            if moved:
                return self.inspect(folder, project)
            current = self.inspect(folder, project)
            if not current["can_pass"]:
                raise ProductionConflict("Valida la preparación completa antes de pasar a producción")
            if any(selection.get(k) != current["draft"].get(k) for k in ("category", "shared_categories")):
                raise ProductionConflict("La categoría cambió; vuelve a verificar las rutas")
            draft = {**current["draft"], **selection}
            new_folder = self._categories(draft)
            info_path = source / 'info.json'
            info = json.loads(info_path.read_text()) if info_path.is_file() else {}
            info = {**info, 'is_new_design': draft['demo']}
            if not info.get('is_new_design'):
                return await self._move_episode(source, folder, project, draft)
            target = _safe(settings.templates_dir, new_folder, project)
            shared = self._shared_contract(folder, project, info)
            ident = shared[0] if shared else design_id(folder, project)
            definition = _definition_directory(settings.templates_dir, ident)
            if target.exists() or (definition.exists() and not shared):
                raise ProductionConflict("El destino ya existe; no se sobrescribe")
            if shared and (shared[1].get('production_template') or (definition / '.production-transaction.json').exists()):
                raise ProductionConflict('El diseño compartido ya tiene una demo o un traslado pendiente')
            permission_issues = _permission_issues(source, target, definition, shared)
            if permission_issues:
                raise ProductionError('; '.join(permission_issues))
            if source.stat().st_dev != settings.templates_dir.stat().st_dev:
                raise ProductionConflict("El traslado entre discos requiere una migración supervisada")
            info = {**json.loads((source / "info.json").read_text()), 'is_new_design': draft['demo']}
            native = self.showcase.projects._item(folder, project, set())
            if shared:
                # Retain revision, component URLs and cache keys of the existing design.
                design, catalog = dict(shared[1]), shared[2]
            else:
                catalog, gallery = self.showcase.projects._catalog(native)
                from src.adapters.showcase.legacy_catalogs import legacy_entry_preview
                for entry in catalog['entries']:
                    if entry.get('preview_kind') == 'iframe':
                        entry['preview_url'] = legacy_entry_preview(entry, gallery, '9x16')
                design = self.showcase.projects._design(native)
            from src.core.explainer.engine_locations import plan_engine_move, apply_engine_move, rollback_engine_move
            try:
                engine_move = plan_engine_move(settings.templates_dir, info.get('engine', ''), new_folder, ident, design)
            except ValueError as exc:
                raise ProductionConflict(str(exc)) from exc
            if engine_move != self._record(source).get('report', {}).get('engine_move'):
                raise ProductionConflict('El motor cambió después de validar; vuelve a verificar')
            verified_thumbnails = set()
            # Reconcile only captures whose old signatures are already valid.
            # Malformed/incomplete publication never blocks a technical move.
            try:
                from src.core.explainer.catalog import ExplainerVideo
                from src.core.explainer import thumbnails
                before_video = ExplainerVideo(project, source, ident, draft['category'], draft['title'], 'en preparación', None)
                for option, spec in thumbnails.intro_specs(before_video).items():
                    digest = thumbnails._capture_digest(before_video, spec)
                    for orientation in ('16x9','9x16'):
                        image = thumbnails.thumbnail_file(before_video, option, orientation)
                        stamp = image.with_suffix('.sha256')
                        if image.is_file() and stamp.is_file() and stamp.read_text().strip() == digest:
                            verified_thumbnails.add((option, orientation))
            except (ValueError, OSError):
                pass
            originals = {}
            # Validate every path before any mutation. Historical work stays
            # private and is moved as part of the explicitly authorised demo.
            for path in source.rglob("*"):
                if path.is_symlink():
                    raise ProductionError("No se trasladan enlaces simbólicos")
                if path.name.startswith(("client_secret", "credentials")) or path.name in {".env", "accounts.json", "users.json"} or path.suffix.lower() in {'.pem','.key','.p12','.pfx'}:
                    raise ProductionError("El proyecto contiene archivos privados")
                if path.is_file() and "work" not in path.relative_to(source).parts and path.suffix in {".html", ".js", ".mjs", ".css", ".json"}:
                    value = path.read_text()
                    rewritten = rewrite_references(value, folder, project, new_folder, relative_file=path.relative_to(source).as_posix())
                    if value != rewritten:
                        originals[str(path.relative_to(source))] = value
            # The validated thumbnails stay byte-for-byte identical; their
            # stamps include media URLs, so preserve them for rollback and
            # refresh only their signatures after the route changes.
            for stamp in (source / 'assets/thumbnails').glob('thumbnail-*.sha256'):
                if stamp.is_file() and not stamp.is_symlink():
                    originals[str(stamp.relative_to(source))] = stamp.read_text()
            from src.core.category_creation import _config_lock, _write_config_atomically
            from src.core.categories import reload_categories
            config_path = settings.niches_path
            old_config = json.loads(config_path.read_text())
            manifest = json.loads((source / "manifest.json").read_text()) if (source / "manifest.json").exists() else {}
            protected = {name: (source / name).read_text() if (source / name).exists() else None
                         for name in ("manifest.json", "info.json", "production-template.json")}
            source_owner = _owner(source)
            file_owners = {name: _owner(source / name, [source_owner[0], 6]) for name in protected}
            record = self._record(source)
            record_before = json.loads(json.dumps(record))
            poster_data = _existing_card_poster(self.layout, source, folder, project)
            poster_hash = hashlib.sha256(poster_data).hexdigest() if poster_data else None
            from src.core.content_registry import get_video
            old_video = get_video(project)
            old_showcase = collection('showcase_designs').get(ident)
            old_definition = (definition / 'design.json').read_text() if shared else None
            definition_parent_owner = _owner(definition.parent, _owner(settings.templates_dir))
            definition_owner = _owner(definition / 'design.json', [definition_parent_owner[0], 6])
            journal_path = self.layout.runtime_dir / 'design-production' / (ident + '.json')
            transaction = uuid.uuid4().hex
            journal = {'state': 'moving', 'transaction': transaction, 'folder': folder, 'project': project,
                'target_folder': new_folder, 'originals': originals, 'protected': protected,
                'engine_move': engine_move,
                'record': record, 'old_showcase': old_showcase, 'old_video': old_video,
                'design_id': ident, 'old_definition': old_definition,
                'file_owners': file_owners, 'definition_owner': definition_owner,
                'added_card_poster': poster_hash,
                'old_categories': old_config.get('categories', {})}
            _write(_safe(source, 'work', 'production', 'transaction.json'), {'id': transaction})
            _write(journal_path, journal)
            moved_here = False
            copied = False
            cleanup_started = False
            held_digest = None
            engine_applied = False
            definition_created = False
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.rename(source, target)
                except OSError as exc:
                    if exc.errno != errno.EXDEV:
                        raise
                    # Distinct bind mounts can report the same st_dev yet still
                    # reject rename. Only that same-filesystem case is handled
                    # automatically; real cross-disk moves remain supervised.
                    if source.stat().st_dev != target.parent.stat().st_dev:
                        raise ProductionConflict('El traslado entre discos requiere una migración supervisada') from exc
                    from src.adapters.showcase.verified_transfer import prepare_copy
                    journal['transfer_mode'] = 'verified_copy'
                    _write(journal_path, journal)
                    copied = True
                    held_digest = await _run_transfer(prepare_copy, source, target, transaction)
                moved_here = True
                _write_card_poster(target, poster_data)
                for relative in originals:
                    path = target / relative
                    path.write_text(rewrite_references(originals[relative], folder, project, new_folder, relative_file=relative))
                manifest.update(video_id=project, title=draft["title"], design=ident, category=draft["category"],
                    shared_categories=draft["shared_categories"], status="en preparación", demo=True, editorial_status="pending",
                    engine=info.get("engine"), duration_seconds=_known_duration(target),
                    demo_summary=draft["description"], review_requirements=current["warnings"])
                _write_owned(target / "manifest.json", manifest, file_owners['manifest.json'])
                info.update(title=draft["title"], summary=draft["description"], design=ident, status="en preparación")
                _write_owned(target / "info.json", info, file_owners['info.json'])
                _write_owned(target / "production-template.json", {"design_id": ident, "demo": True,
                    "origin": f"sandbox/{folder}/{project}"}, file_owners['production-template.json'],
                    acl_template=target / 'info.json')
                old_prefix = PREFIX + f"sandbox/{folder}/{project}/"
                new_prefix = PREFIX + f"bundled/{new_folder}/{project}/"
                marker = {"folder": f"{new_folder}/{project}", "demo": True,
                          "origin_folder": folder, "project_id": project,
                          "title": draft['title'], "preview_url": new_prefix + 'index.html'}
                if shared:
                    revision = design['revision']
                    design.update(production_template=marker, state='produccion')
                    if info.get('editorial_strategies'):
                        design['editorial_strategies'] = info['editorial_strategies']
                else:
                    catalog = json.loads(rewrite_references(json.dumps(catalog), folder, project, new_folder))
                    revision = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
                    catalog["revision"] = revision
                    design.update(name=draft["title"], description=draft["description"], state="produccion", family="native",
                        category=new_folder, category_path=draft["category"], shared_categories=draft["shared_categories"],
                        schema_version=1, revision=revision, definition_source="production-template",
                        editorial_strategies=info.get("editorial_strategies", {}),
                        preview_url=new_prefix + "index.html", episodes=[], production_template=marker)
                    definition.mkdir(parents=True)
                    definition_created = True
                    _retain_owner(definition, _owner(definition.parent), directory=True)
                apply_engine_move(settings.templates_dir, engine_move, design)
                engine_applied = engine_move is not None
                if not engine_move and info.get('engine'):
                    from src.core.explainer.engine_locations import engine_root, contracts
                    resolved_engine = engine_root(settings.templates_dir, info['engine'])
                    if resolved_engine.is_dir() and not resolved_engine.is_relative_to(settings.templates_dir / 'sandbox'):
                        design['engine_root'] = resolved_engine.relative_to(settings.templates_dir).as_posix()
                        aliases = [a for _, d in contracts(settings.templates_dir) if d.get('engine_id') == info['engine']
                                   for a in d.get('legacy_engine_roots', [])]
                        design['legacy_engine_roots'] = list(dict.fromkeys(aliases))
                _write(definition / '.production-transaction.json', {'id': transaction})
                if not shared:
                    _write_owned(definition / "catalog.json", catalog, definition_owner)
                _write_owned(definition / "design.json", design, definition_owner)
                if verified_thumbnails:
                    try:
                        from src.core.explainer.catalog import load_video
                        refresh_thumbnail_signatures(load_video(target), verified_thumbnails)
                    except (ValueError, OSError):
                        pass  # Existing bytes are retained; preparation reports stale captures.
                with _config_lock(config_path):
                    config = json.loads(config_path.read_text())
                    for category_id, node in config["categories"].items():
                        node["designs"] = [v for v in node.get("designs", []) if v != ident]
                        node["shared_designs"] = [v for v in node.get("shared_designs", []) if v != ident]
                        if category_id == draft["category"]:
                            node["designs"].append(ident)
                            node["status"] = "active"
                        elif category_id in draft["shared_categories"]:
                            node["shared_designs"].append(ident)
                    _write_config_atomically(config_path, config)
                    reload_categories()
                await collection("showcase_designs").upsert({"id": ident, "definition_ref": ident,
                    "revision": revision, "state": "produccion", "category_path": draft["category"],
                    "shared_categories": draft["shared_categories"]}, match=["id"])
                # Register the canonical location for the existing recorder CLI.
                from src.core.content_registry import upsert_video
                await upsert_video(project, (old_video or {}).get('production_id', project),
                    details={**((old_video or {}).get('details') or {}), "title": draft["title"],
                             "folder_key": f"bundled/{new_folder}/{project}"})
                record.update(state="production", draft=draft)
                _write(self._record_path(target), record)
                if copied:
                    from src.adapters.showcase.verified_transfer import verify_held_copy, sync_tree, finish_copy
                    await _run_transfer(verify_held_copy, source, target, transaction, held_digest)
                    await _run_transfer(sync_tree, target)
                    journal['state'] = 'cleanup_started'
                    _write(journal_path, journal)
                    cleanup_started = True
                    await _run_transfer(finish_copy, source, target, transaction)
                _write(journal_path, {'state': 'complete', 'folder': folder, 'project': project,
                                     'destination': f'{new_folder}/{project}', 'design_id': ident})
            except BaseException as exc:
                if cleanup_started:
                    if isinstance(exc, asyncio.CancelledError):
                        raise
                    raise ProductionConflict('La demo está registrada; queda pendiente recuperar la limpieza del traslado') from exc
                if engine_applied:
                    rollback_engine_move(settings.templates_dir, engine_move)
                if copied:
                    from src.adapters.showcase.verified_transfer import rollback_copy
                    await _run_transfer(rollback_copy, source, target, transaction)
                    record_before['fingerprint'] = fingerprint(source)
                    _write(self._record_path(source), record_before)
                elif moved_here and target.exists():
                    for relative, value in originals.items():
                        (target / relative).write_text(value)
                    for name, value in protected.items():
                        if value is None:
                            (target / name).unlink(missing_ok=True)
                        else:
                            (target / name).write_text(value)
                            _retain_owner(target / name, file_owners.get(name))
                    _remove_added_card_poster(target, poster_hash)
                    os.rename(target, source)
                    record_before['fingerprint'] = fingerprint(source)
                    _write(self._record_path(source), record_before)
                if definition_created and definition.exists():
                    shutil.rmtree(definition)
                elif shared and definition.exists():
                    ownership = definition / '.production-transaction.json'
                    if ownership.is_file() and json.loads(ownership.read_text()).get('id') == transaction:
                        if old_definition is not None:
                            (definition / 'design.json').write_text(old_definition)
                            _retain_owner(definition / 'design.json', definition_owner)
                        ownership.unlink(missing_ok=True)
                with _config_lock(config_path):
                    latest = json.loads(config_path.read_text())
                    for key, node in latest['categories'].items():
                        for field in ('designs', 'shared_designs'):
                            node[field] = [value for value in node.get(field, []) if value != ident]
                            if ident in old_config.get('categories', {}).get(key, {}).get(field, []):
                                node[field].append(ident)
                    _write_config_atomically(config_path, latest)
                reload_categories()
                if old_showcase:
                    await collection('showcase_designs').upsert(old_showcase, match=['id'])
                else:
                    await collection('showcase_designs').delete(ident)
                if old_video:
                    from src.core.content_registry import upsert_video
                    await upsert_video(project, old_video['production_id'], details=old_video.get('details', {}))
                else:
                    await collection('content_videos').delete(project)
                _write(journal_path, {'state': 'rolled_back', 'folder': folder, 'project': project})
                raise
        return self.inspect(folder, project)

    async def _move_episode(self, source, folder, project, draft):
        from src.core.explainer.promote import plan_promotion
        from src.core.content_registry import upsert_video, get_video
        from src.config.content_paths import production_root
        plan = plan_promotion(source, force=True, category=draft['category'], shared_categories=draft['shared_categories'])
        target = plan.destination
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.stat().st_dev != target.parent.stat().st_dev:
            raise ProductionConflict('El traslado entre discos requiere migración supervisada')
        originals = {}
        for path in source.rglob('*'):
            if path.is_file() and 'work' not in path.relative_to(source).parts and path.suffix in {'.html','.js','.mjs','.css','.json'}:
                value = path.read_text()
                rewritten = rewrite_references(value, folder, project, target.parent.name, 'productions', path.relative_to(source).as_posix())
                if rewritten != value:
                    originals[str(path.relative_to(source))] = value
        protected = {name:(source/name).read_text() if (source/name).is_file() else None
                     for name in ('manifest.json','info.json')}
        record = self._record(source)
        poster_data = _existing_card_poster(self.layout, source, folder, project)
        poster_hash = hashlib.sha256(poster_data).hexdigest() if poster_data else None
        old_video = get_video(project)
        transaction = uuid.uuid4().hex
        journal_path = self.layout.runtime_dir/'design-production'/(design_id(folder,project)+'.json')
        old_categories = json.loads(settings.niches_path.read_text()).get('categories', {})
        category_id = draft['category'].split('/', 1)[0]
        old_status = old_categories.get(category_id, {}).get('status', 'empty')
        activation = category_id if old_status != 'active' else None
        journal = {'state':'moving','namespace':'productions','transaction':transaction,'folder':folder,'project':project,
            'target_folder':target.parent.name,'originals':originals,'protected':protected,'record':record,
            'old_showcase':collection('showcase_designs').get(design_id(folder,project)), 'old_video':old_video,
            'old_categories':old_categories,'added_card_poster':poster_hash,
            'category_activation':activation,'old_category_status':old_status}
        _write(source/'work/production/transaction.json', {'id':transaction})
        _write(journal_path,journal)
        os.rename(source, target)
        try:
            _write_card_poster(target, poster_data)
            for relative, text in originals.items():
                (target/relative).write_text(rewrite_references(text,folder,project,target.parent.name,'productions',relative))
            if (target/'manifest.json').is_file():
                manifest=json.loads((target/'manifest.json').read_text())
            else:
                info=json.loads((target/'info.json').read_text())
                if info.get('engine') != 'nodehistory/_mapas':
                    raise ProductionError('El episodio necesita un manifest válido')
                manifest={'video_id':project, 'title':info.get('title') or project,
                          'design':'mapas-satelitales', 'engine':info['engine'],
                          'duration_seconds':_known_duration(target)}
            info = json.loads((target/'info.json').read_text()) if (target/'info.json').is_file() else {}
            notes = _review_notes(info)
            if notes:
                existing = manifest.get('review_requirements') or []
                if not isinstance(existing, list):
                    existing = []
                manifest['review_requirements'] = list(dict.fromkeys([*(n for n in existing if isinstance(n, str)), *notes]))
            manifest.update(category=draft['category'], shared_categories=draft['shared_categories'],
                            status='en preparación',editorial_status='pending', demo=False)
            info['is_new_design'] = False
            _write(target/'info.json', info)
            _write(target/'manifest.json',manifest)
            if activation:
                _activate_category(activation)
            _write(target/'work/production/origin.json',{'origin':f'{folder}/{project}'})
            _write(self._record_path(target),{**record,'state':'production','draft':draft})
            await upsert_video(project,(old_video or {}).get('production_id',project),
                details={**((old_video or {}).get('details') or {}),'title':draft['title'],
                         'folder_key':f'productions/{target.parent.name}/{project}'})
            _write(journal_path, {'state':'complete','namespace':'productions','folder':folder,'project':project})
        except BaseException:
            for relative,value in originals.items():(target/relative).write_text(value)
            for relative,value in protected.items():
                if value is None:(target/relative).unlink(missing_ok=True)
                else:(target/relative).write_text(value)
            _remove_added_card_poster(target, poster_hash)
            os.rename(target,source)
            if activation:
                _activate_category(activation, restore=old_status)
            _write(self._record_path(source),record)
            if old_video:
                await upsert_video(project,old_video['production_id'],details=old_video.get('details',{}))
            else:await collection('content_videos').delete(project)
            _write(journal_path,{'state':'rolled_back','folder':folder,'project':project})
            raise
        return self.inspect(folder,project)

    async def recover(self):
        """Restore an interrupted move on API startup, before serving requests."""
        from src.adapters.showcase.engine_production import RegisteredEngineProduction
        await RegisteredEngineProduction(self.showcase, self.layout).recover()
        root = self.layout.runtime_dir / 'design-production'
        if not root.is_dir():
            return
        async with coordination('showcase'), AsyncFileLock(settings.templates_dir / '.pass-to-production.lock'):
            for path in root.glob('*.json'):
                journal = json.loads(path.read_text())
                if journal.get('state') not in {'moving', 'cleanup_started'}:
                    continue
                folder, project, destination = (journal[k] for k in ('folder','project','target_folder'))
                if not all(isinstance(value, str) and ID.fullmatch(value) for value in (folder, project, destination)):
                    raise ProductionError('Diario de traslado inválido')
                source = _safe(sandbox_root(), folder, project)
                from src.config.content_paths import production_root
                base = production_root() if journal.get('namespace') == 'productions' else settings.templates_dir
                target = _safe(base, destination, project)
                ident = journal.get('design_id') or design_id(folder, project)
                if not isinstance(ident, str) or not ID.fullmatch(ident):
                    raise ProductionError('Identidad de diseño inválida en el diario')
                if journal.get('state') == 'cleanup_started':
                    if journal.get('transfer_mode') != 'verified_copy':
                        raise ProductionError('Diario de limpieza inválido')
                    from src.adapters.showcase.verified_transfer import finish_copy
                    await _run_transfer(finish_copy, source, target, journal['transaction'])
                    _write(path, {'state': 'complete', 'folder': folder, 'project': project,
                                  'destination': f'{destination}/{project}', 'design_id': ident})
                    continue
                from src.core.explainer.engine_locations import rollback_engine_move
                rollback_engine_move(settings.templates_dir, journal.get('engine_move'))
                marker = target / 'work/production/transaction.json'
                if journal.get('transfer_mode') == 'verified_copy':
                    from src.adapters.showcase.verified_transfer import rollback_copy
                    await _run_transfer(rollback_copy, source, target, journal['transaction'])
                    journal['record']['fingerprint'] = fingerprint(source)
                    _write(self._record_path(source), journal['record'])
                elif not source.exists() and target.is_dir() and marker.is_file() and json.loads(marker.read_text()).get('id') == journal['transaction']:
                    for relative, value in journal['originals'].items():
                        _safe(target, *relative.split('/')).write_text(value)
                    for relative, value in journal['protected'].items():
                        file = _safe(target, relative)
                        if value is None:
                            file.unlink(missing_ok=True)
                        else:
                            file.write_text(value)
                            _retain_owner(file, journal.get('file_owners', {}).get(relative))
                    _remove_added_card_poster(target, journal.get('added_card_poster'))
                    os.rename(target, source)
                    journal['record']['fingerprint'] = fingerprint(source)
                    _write(self._record_path(source), journal['record'])
                definition = _definition_directory(settings.templates_dir, ident)
                ownership = definition / '.production-transaction.json'
                if ownership.is_file() and json.loads(ownership.read_text()).get('id') == journal['transaction']:
                    old_definition = journal.get('old_definition')
                    if old_definition is None:
                        shutil.rmtree(definition)
                    else:
                        (definition / 'design.json').write_text(old_definition)
                        _retain_owner(definition / 'design.json', journal.get('definition_owner'))
                        ownership.unlink(missing_ok=True)
                from src.core.category_creation import _config_lock, _write_config_atomically
                from src.core.categories import reload_categories
                with _config_lock(settings.niches_path):
                    config = json.loads(settings.niches_path.read_text())
                    activation = journal.get('category_activation')
                    if activation and activation in config['categories'] and config['categories'][activation].get('status') == 'active':
                        config['categories'][activation]['status'] = journal.get('old_category_status', 'empty')
                    for key, node in config['categories'].items():
                        for field in ('designs','shared_designs'):
                            node[field] = [value for value in node.get(field, []) if value != ident]
                            if ident in journal['old_categories'].get(key, {}).get(field, []):
                                node[field].append(ident)
                    _write_config_atomically(settings.niches_path, config)
                reload_categories()
                if journal.get('old_showcase'):
                    await collection('showcase_designs').upsert(journal['old_showcase'], match=['id'])
                else:
                    await collection('showcase_designs').delete(ident)
                if journal.get('old_video'):
                    from src.core.content_registry import upsert_video
                    previous = journal['old_video']
                    await upsert_video(project, previous['production_id'], details=previous.get('details', {}))
                else:
                    await collection('content_videos').delete(project)
                _write(path, {'state':'recovered', 'folder':folder,'project':project})
