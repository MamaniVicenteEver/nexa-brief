"""Short-lived references to already validated, profile-owned poster files."""
from collections import OrderedDict
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic

_LIMIT = 4096
_TTL = 1800
_entries: OrderedDict[str, tuple[str, Path, float]] = OrderedDict()
_lock = Lock()


def register(profile: Path, path: Path) -> str:
    token = secrets.token_urlsafe(24)
    with _lock:
        _entries[token] = (str(profile), path, monotonic() + _TTL)
        while len(_entries) > _LIMIT:
            _entries.popitem(last=False)
    return token


def lookup(profile: Path, token: str) -> Path | None:
    with _lock:
        item = _entries.get(token)
        if not item:
            return None
        owner, path, expires = item
        if expires <= monotonic():
            _entries.pop(token, None)
            return None
        if owner != str(profile):
            return None
        return path
