"""Transactional JSON sections for profile layout v3.

Namespaces in one section share the same file lock and revision. Records and
keyed documents coexist without exposing physical paths to the domain ports.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from collections import OrderedDict
from pathlib import Path
from threading import RLock
from typing import Any, Callable

from src.adapters.data.file_locks import AsyncFileLock, file_lock
from src.adapters.data.runtime_paths import assert_profile_path, lock_path, temporary_dir
from src.adapters.data.section_names import COLLECTION_SECTIONS as COLLECTION_SECTIONS
from src.adapters.data.section_names import DOCUMENT_SECTIONS as DOCUMENT_SECTIONS
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings

_READ_CACHE_LIMIT = 4
_read_cache: OrderedDict[Path, tuple[tuple[int, int, int, int, int] | None, dict[str, Any]]] = OrderedDict()
_read_cache_lock = RLock()



def is_v3() -> bool:
    return layout_for_settings(settings).schema_version >= 3


class Section:
    def __init__(self, name: str, data_dir: Path | None = None):
        self.name = name
        self.data_dir = data_dir

    @property
    def path(self) -> Path:
        layout = layout_for_settings(settings)
        path = (self.data_dir or layout.data_dir) / "json" / f"{self.name}.json"
        assert_profile_path(path)
        return path

    @staticmethod
    def read_path(path: Path) -> dict[str, Any]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "collections": {}, "documents": {}}
        except (json.JSONDecodeError, OSError) as exc:
            raise RuntimeError(f"Invalid JSON section: {path.name}") from exc
        if (not isinstance(data, dict) or data.get("schema_version") != 1
                or type(data.get("revision")) is not int or data["revision"] < 0
                or not isinstance(data.get("collections"), dict)
                or not isinstance(data.get("documents"), dict)):
            raise RuntimeError(f"Invalid JSON section: {path.name}")
        return data

    def read(self) -> dict[str, Any]:
        return self.read_path(self.path)

    def read_collection(self, collection_name: str) -> Any:
        """Reuse an unchanged section and return a private snapshot of the collection."""
        return copy.deepcopy(self._read_cached()["collections"].get(collection_name, []))

    def read_collection_projection(self, collection_name: str, fields: tuple[str, ...]) -> list[dict[str, Any]]:
        """Return small field projections, caching the parsed section while unchanged."""
        data = self._read_cached()
        rows = data["collections"].get(collection_name, [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise RuntimeError(f"Invalid collection: {collection_name}")
        return copy.deepcopy([{field: row.get(field) for field in fields} for row in rows])

    def _read_cached(self) -> dict[str, Any]:
        path = self.path
        with _read_cache_lock:
            try:
                stat = path.stat()
                signature = (stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
            except FileNotFoundError:
                signature = None
            cached = _read_cache.get(path)
            if cached is not None and cached[0] == signature:
                _read_cache.move_to_end(path)
                data = cached[1]
            else:
                data = self.read_path(path)
                _read_cache[path] = (signature, data)
                _read_cache.move_to_end(path)
                while len(_read_cache) > _READ_CACHE_LIMIT:
                    _read_cache.popitem(last=False)
        return data

    @staticmethod
    def write_path(path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=temporary_dir(path))
        try:
            # Keep the current section's access mask when replacing it. The
            # private temporary directory supplies the profile's default ACL.
            if path.exists():
                os.fchmod(fd, path.stat().st_mode & 0o777)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, path)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def mutate(self, fn: Callable[[dict[str, Any]], Any]) -> Any:
        path = self.path
        with file_lock(lock_path(path)):
            data = self.read_path(path)
            before = copy.deepcopy(data)
            result = fn(data)
            if data != before:
                data["revision"] += 1
                self.write_path(path, data)
            return result

    async def mutate_async(self, fn: Callable[[dict[str, Any]], Any]) -> Any:
        path = self.path
        async with AsyncFileLock(lock_path(path)):
            data = self.read_path(path)
            before = copy.deepcopy(data)
            result = fn(data)
            if data != before:
                data["revision"] += 1
                self.write_path(path, data)
            return result
