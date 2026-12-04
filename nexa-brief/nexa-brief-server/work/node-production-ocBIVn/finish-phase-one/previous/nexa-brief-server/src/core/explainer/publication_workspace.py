"""Profile-owned editorial state for registered repository demos."""
from pathlib import Path
from src.config.settings import settings
from src.config.profile_layout import layout_for_settings


def effective_demo_workspace(video_dir: Path) -> Path | None:
    from src.core.explainer.production_templates import shared_demo
    from src.adapters.data.runtime_paths import assert_profile_path
    layout = layout_for_settings(settings)
    if layout.schema_version < 3:
        return None
    requested = Path(video_dir).absolute()
    templates = Path(settings.templates_dir).absolute()
    # Only these three explicitly registered native demos use this overlay.
    allowed = {templates / 'node_visual/sovereign-reel',
               templates / 'node_visual/promo-silhouette',
               templates / 'node_action/vida-en-escena'}
    if requested not in allowed:
        return None
    # Never resolve a caller-supplied symlink into a trusted demo.
    for part in (requested, *requested.parents):
        if part.is_symlink():
            raise ValueError('No se permiten enlaces simbólicos en la demo')
        if part == templates:
            break
    registered = shared_demo(templates, requested.name)
    if registered is None or registered.absolute() != requested or requested.resolve() != registered.resolve():
        return None
    target = layout.data_dir / 'explainer' / 'editorial-demos' / requested.name
    assert_profile_path(target)
    return target


def is_bundled_demo(video) -> bool:
    return effective_demo_workspace(video.path) is not None


def publication_workspace(video) -> Path:
    return effective_demo_workspace(video.path) or Path(video.path)


def load_effective_package(video):
    from src.core.explainer.publishing.store import load_package
    workspace = publication_workspace(video)
    path = workspace / 'publish.json'
    if is_bundled_demo(video):
        from src.adapters.data.runtime_paths import assert_profile_path
        assert_profile_path(path)
    return load_package(workspace) if path.exists() else load_package(video.path)


def effective_manifest_path(video) -> Path:
    path = publication_workspace(video) / 'manifest.json'
    if is_bundled_demo(video):
        from src.adapters.data.runtime_paths import assert_profile_path
        assert_profile_path(path)
    return path if path.is_file() else video.path / 'manifest.json'


def save_effective_package(video, package, rules):
    from src.core.explainer.publishing.store import save_package
    workspace = publication_workspace(video)
    if is_bundled_demo(video):
        from src.adapters.data.runtime_paths import assert_profile_path
        assert_profile_path(workspace / 'publish.json')
    workspace.mkdir(parents=True, exist_ok=True)
    return save_package(workspace, package, rules)
