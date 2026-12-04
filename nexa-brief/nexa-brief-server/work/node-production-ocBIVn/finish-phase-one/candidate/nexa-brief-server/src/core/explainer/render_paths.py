"""Locate completed explainer recordings without mixing short previews."""

from pathlib import Path

from src.config.media_paths import category_folder
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.explainer.native_playback import RECORDING_FORMATS
from src.core.explainer.production_templates import managed_recording_category


def _registered_full_renders(video_dir: Path) -> list[Path]:
    from src.core.content_registry import get_video, resolve_resource

    record = get_video(video_dir.name) or {}
    recordings = (record.get("details") or {}).get("recordings") or {}
    candidates = set()
    for item in recordings.values():
        if item.get("duration") != "full" or item.get("revision") is not None:
            continue
        for asset in item.get("asset_ids", []):
            try:
                path = resolve_resource(asset)
            except (OSError, ValueError):
                continue
            if path and path.is_file() and path.name == "video.mp4":
                candidates.add(path)
    return sorted(candidates)


def full_render_files(video_dir: Path, *, design: str | None = None) -> list[Path]:
    layout = layout_for_settings(settings)
    if layout.schema_version >= 3 and design in RECORDING_FORMATS:
        return _registered_full_renders(video_dir)
    render_roots = [layout.renders_dir]
    if not layout.renders_dir.resolve().is_relative_to(layout.root.resolve()):
        from src.config.profile_layout import resolve_profile_layout
        render_roots.append(resolve_profile_layout(layout.root, layout.schema_version).renders_dir)
    if layout.schema_version >= 3:
        try:
            category = managed_recording_category(video_dir, settings.templates_dir, layout.productions_dir)
        except ValueError:
            return sorted((video_dir / "render").glob("*.mp4"))
        folders = {category_folder(category), category}
        candidates = {path for render_root in render_roots for folder in folders
                      for path in (render_root / "videos" / folder / video_dir.name).glob("*/video.mp4")
                      if not path.parent.name.startswith("preview-")
                      and path.parent.name.endswith(("-9x16", "-16x9"))
                      and not path.is_symlink()
                      and path.resolve().is_relative_to(render_root.resolve())}
        if video_dir.resolve().is_relative_to(settings.templates_dir.resolve()):
            candidates.update((video_dir / "render").glob("*.mp4"))
        return sorted(candidates)
    if layout.schema_version >= 2 and video_dir.resolve().is_relative_to(layout.productions_dir.resolve()):
        candidates = []
        for render_root in render_roots:
            candidates.extend(path for path in (render_root / video_dir.name).glob("*/*.mp4")
                              if path.name in {f"{video_dir.name}-9x16.mp4", f"{video_dir.name}-16x9.mp4"}
                              and not path.parent.name.startswith("preview-")
                              and path.resolve().is_relative_to(render_root.resolve()))
        return sorted(candidates)
    return sorted((video_dir / "render").glob("*.mp4"))


def latest_render(video_dir: Path, orientation: str, *, design: str | None = None) -> Path | None:
    if orientation not in {"9x16", "16x9"}:
        return None
    candidates = [p for p in full_render_files(video_dir, design=design)
                  if p.name == f"{video_dir.name}-{orientation}.mp4"
                  or p.name == "video.mp4" and p.parent.name.endswith(f"-{orientation}")]
    return max(candidates, key=lambda path: path.stat().st_mtime_ns, default=None)


def render_label(video_dir: Path, path: Path) -> str:
    """Keep the public list of format names stable despite v3's video.mp4."""
    if path.name == "video.mp4":
        for orientation in ("9x16", "16x9"):
            if path.parent.name.endswith(f"-{orientation}"):
                return f"{video_dir.name}-{orientation}.mp4"
    return path.name
