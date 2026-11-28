"""Safety checks and atomic transfers for completed render media."""
from __future__ import annotations

import os
from pathlib import Path


def is_external_render_root(layout) -> bool:
    root = layout.renders_dir.absolute()
    profile = layout.root.absolute()
    return layout.render_storage_root is not None or not root.is_relative_to(profile)


def assert_render_storage_mounted(layout) -> None:
    """Fail closed when the configured external disk is absent or unwritable."""
    if not is_external_render_root(layout):
        return
    root = Path(layout.render_storage_root or layout.renders_dir)
    render_root = layout.renders_dir.absolute()
    if root.is_symlink() or not root.is_absolute():
        raise RuntimeError("NEXA_VIDEO_STORAGE_DIR debe apuntar a un montaje real, no a un symlink")
    if not root.is_dir() or not os.path.ismount(root):
        raise RuntimeError(f"El almacenamiento de video no está montado: {root}")
    if not os.access(root, os.W_OK | os.X_OK):
        raise RuntimeError(f"El almacenamiento de video no permite escritura: {root}")
    if not render_root.is_relative_to(root.absolute()) or render_root == root.absolute():
        raise RuntimeError("La carpeta de renders debe estar dentro del volumen seleccionado")
    current = render_root
    while current != root.absolute():
        if current.is_symlink():
            raise RuntimeError("El almacenamiento de video no puede atravesar enlaces simbólicos")
        current = current.parent


def validate_render_storage(settings, layout) -> Path:
    """Validate the configured destination before the API creates output paths."""
    assert_render_storage_mounted(layout)
    configured = str(getattr(settings, "video_storage_dir", "profile")).strip()
    if configured.lower() != "profile" and not Path(configured).expanduser().is_absolute():
        raise RuntimeError("NEXA_VIDEO_STORAGE_DIR debe ser 'profile' o una ruta absoluta")
    if configured.lower() != "profile" and Path(configured).expanduser().absolute() != Path(
        getattr(settings, "render_storage_root", "")
    ).absolute():
        raise RuntimeError("La raíz efectiva de renders no coincide con NEXA_VIDEO_STORAGE_DIR")
    return layout.renders_dir


