"""Verificacion de claves de acceso. En disco solo se guarda el hash SHA-256 de cada clave."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from pathlib import Path

from mcp.server.auth.provider import AccessToken, TokenVerifier


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class ApiKeyVerifier(TokenVerifier):
    """Formato del archivo: {"keys": [{"sha256": "...", "user": "nombre", "scopes": ["video:create", "video:read"]}]}"""

    def __init__(self, path: Path):
        self._path = path

    def _entries(self) -> list[dict]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8")).get("keys", [])
        except (OSError, ValueError):
            return []

    async def verify_token(self, token: str) -> AccessToken | None:
        digest = hash_key(token)
        for entry in self._entries():
            if hmac.compare_digest(entry.get("sha256", ""), digest):
                expires = entry.get("expires_at")
                if expires and expires < time.time():
                    return None
                return AccessToken(token=token, client_id=entry["user"], scopes=entry.get("scopes", []),
                                   expires_at=int(expires) if expires else None, subject=entry["user"])
        return None
