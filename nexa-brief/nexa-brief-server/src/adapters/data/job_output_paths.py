"""Profile-confined resolution of job output files for layout v3."""
from __future__ import annotations

import hashlib
from pathlib import Path

from src.config.profile_layout import layout_for_settings
from src.config.settings import settings


def _render_roots(layout) -> tuple[Path, ...]:
    roots = [layout.renders_dir]
    if not layout.renders_dir.resolve().is_relative_to(layout.root.resolve()):
        from src.config.profile_layout import resolve_profile_layout
        roots.append(resolve_profile_layout(layout.root, layout.schema_version).renders_dir)
    return tuple(roots)


def checked_profile_path(path: Path, allowed_root: Path, profile_root: Path, *, allow_external: bool = False) -> Path:
    """Reject traversal and every symlink, including a symlink to an in-profile file."""
    if not path.is_absolute() or not path.is_relative_to(allowed_root) or path == allowed_root:
        raise ValueError('La ruta no pertenece al perfil seleccionado')
    external = allow_external and not allowed_root.is_relative_to(profile_root)
    if '..' in path.parts or not external and not allowed_root.is_relative_to(profile_root):
        raise ValueError('La ruta no pertenece al perfil seleccionado')
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError('La ruta atraviesa un enlace simbólico')
        if part == (allowed_root if external else profile_root):
            break
    if not path.resolve().is_relative_to(allowed_root.resolve()):
        raise ValueError('La ruta no pertenece al perfil seleccionado')
    if external:
        from src.config.profile_layout import layout_for_settings
        from src.config.settings import settings
        from src.config.render_storage import assert_render_storage_mounted
        layout = layout_for_settings(settings)
        if not allowed_root.resolve().is_relative_to(layout.renders_dir.resolve()):
            raise ValueError('La ruta externa no es el almacenamiento de renders configurado')
        assert_render_storage_mounted(layout)
    return path


def resolve_v3_job_output(stored_path: str) -> Path | None:
    """Resolve an owned path or a validated, exact legacy alias in this profile."""
    if not isinstance(stored_path, str) or not stored_path or '\\' in stored_path:
        return None
    layout = layout_for_settings(settings)
    original = Path(stored_path)
    if '..' in original.parts:
        return None
    if original.is_absolute():
        candidate = original
    elif original.parts[:1] == ("renders",):
        from src.config.content_paths import resolve_content_key
        try:
            candidate = resolve_content_key(original.as_posix())
        except ValueError:
            return None
    else:
        candidate = layout.root / original
    allowed = (*_render_roots(layout), layout.productions_dir)
    for root in allowed:
        if candidate.is_relative_to(root):
            try:
                checked_profile_path(candidate, root, layout.root,
                                     allow_external=root == layout.renders_dir)
            except ValueError:
                return None
            if candidate.is_file():
                return candidate
            break

    from src.core.data import documents
    alias = documents('legacy_path_aliases').get(hashlib.sha256(stored_path.encode()).hexdigest())
    if not isinstance(alias, dict) or alias.get('legacy_key') != stored_path:
        return None
    target = alias.get('storage_key')
    if not isinstance(target, str) or not target or '\\' in target or '..' in Path(target).parts:
        return None
    path = Path(target)
    if not path.is_absolute() and path.parts[:1] == ("renders",):
        from src.config.content_paths import resolve_content_key
        try:
            path = resolve_content_key(path.as_posix())
        except ValueError:
            return None
    else:
        path = path if path.is_absolute() else layout.root / path
    for root in allowed:
        if path.is_relative_to(root):
            try:
                checked_profile_path(path, root, layout.root,
                                     allow_external=root == layout.renders_dir)
            except ValueError:
                return None
            if path.is_file():
                expected = alias.get('sha256')
                if expected is not None:
                    if not isinstance(expected, str):
                        return None
                    digest = hashlib.sha256()
                    with path.open('rb') as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b''):
                            digest.update(chunk)
                    if digest.hexdigest() != expected:
                        return None
                return path
    return None
