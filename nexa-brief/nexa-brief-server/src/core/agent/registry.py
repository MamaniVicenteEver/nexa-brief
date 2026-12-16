"""Resolve repository-owned design packages and legacy public definitions."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from types import ModuleType

_COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def _safe(base: Path, *parts: str) -> Path:
    path = base
    if path.is_symlink():
        raise ValueError("Design roots may not be symbolic links")
    for part in parts:
        path /= part
        if path.is_symlink():
            raise ValueError("Design definitions may not be symbolic links")
    return path


def _read(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path.name}")
    return value


@dataclass(frozen=True)
class DesignPackage:
    root: Path
    manifest: dict

    @property
    def id(self) -> str:
        return self.manifest["id"]

    @property
    def flow_dir(self) -> Path:
        return _safe(self.root, "agent-flow")

    def profile(self, name: str) -> Path | None:
        relative = self.manifest.get("agent_profiles", {}).get(name)
        if relative is None:
            return None
        parts = Path(relative).parts
        if len(parts) != 2 or parts[0] != "profiles" or not _COMPONENT.fullmatch(Path(parts[1]).stem) or Path(parts[1]).suffix != ".json":
            raise ValueError("Invalid packaged profile path")
        return _safe(self.root, *parts)

    def load_adapter(self) -> ModuleType:
        # The module path comes from a checked-in package location, never from
        # the request or a value in the manifest.
        return import_module(f"src.designs.{self.root.parent.name}.{self.root.name}.adapter")


def packages(templates: Path, *, content_kind: str | None = "video") -> dict[str, DesignPackage]:
    root = _safe(templates.parent, "designs")
    found = {}
    for location in sorted(root.glob("*/*/design.json")):
        category, slug, filename = location.relative_to(root).parts
        if not all(_COMPONENT.fullmatch(part) for part in (category, slug)):
            continue
        manifest = _read(_safe(root, category, slug, filename))
        if content_kind is not None and manifest.get("content_kind", "video") != content_kind:
            continue
        ident = manifest.get("id")
        if not isinstance(ident, str) or not _COMPONENT.fullmatch(ident) or ident in found:
            raise ValueError("Invalid or duplicate packaged design ID")
        found[ident] = DesignPackage(location.parent, manifest)
    return found


def definition_files(templates: Path, *, validate_ids: bool = True) -> dict[str, Path]:
    """Resolve every video definition with a single packaged-design scan."""
    root = _safe(templates, "_tools", "design-definitions")
    packaged = packages(templates)
    legacy = {p.name for p in root.iterdir() if p.is_dir() and not p.is_symlink()
              and (p.name not in packaged or (p / "design.json").is_file())} if root.is_dir() else set()
    if legacy.intersection(packaged):
        raise ValueError("Duplicate legacy and packaged design definitions")
    if validate_ids and any(not _COMPONENT.fullmatch(ident) for ident in legacy):
        raise ValueError("Invalid design ID")
    files = {ident: _safe(root, ident, "design.json") for ident in legacy}
    files.update({ident: _safe(package.root, "design.json") for ident, package in packaged.items()})
    return dict(sorted(files.items()))


def definition_ids(templates: Path) -> list[str]:
    return list(definition_files(templates, validate_ids=False))


def definition_file(templates: Path, ident: str, *, catalog: bool = False) -> Path:
    if not isinstance(ident, str) or not _COMPONENT.fullmatch(ident):
        raise ValueError("Invalid design ID")
    package = packages(templates).get(ident)
    name = "catalog.json" if catalog else "design.json"
    if package is not None:
        parts = ("showcase", name) if catalog else (name,)
        return _safe(package.root, *parts)
    return _safe(templates, "_tools", "design-definitions", ident, name)


def localization_dir(templates: Path, ident: str) -> Path:
    """Resolve packaged language contracts or the historical design directory."""
    if not isinstance(ident, str) or not _COMPONENT.fullmatch(ident):
        raise ValueError("Invalid design ID")
    package = packages(templates).get(ident)
    if package is not None and package.manifest.get("localization_dir") is not None:
        name = package.manifest["localization_dir"]
        if name != "localization":
            raise ValueError("Invalid localization directory")
        return _safe(package.root, name)
    return _safe(templates, "_tools", "design-definitions", ident)
