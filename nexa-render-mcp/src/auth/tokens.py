"""Verify access keys. Only each key's SHA-256 hash is stored on disk."""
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
    """File format: {"keys": [{"sha256": "...", "user": "name", "scopes": ["video:create", "video:read"]}]}"""

    def __init__(self, path: Path):
        self._path = path

    def _entries(self) -> list[dict]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8")).get("keys", [])
        except (OSError, ValueError):
            return []

    async def verify_token(self, token: str) -> AccessToken | None:
        return self.verify_token_sync(token)

    def verify_token_sync(self, token: str) -> AccessToken | None:
        """Recheck a key while a synchronous OAuth database transaction is held."""
        digest = hash_key(token)
        for entry in self._entries():
            stored_hash = entry.get("sha256", "")
            if isinstance(stored_hash, str) and hmac.compare_digest(stored_hash, digest):
                expires = entry.get("expires_at")
                if expires is not None and (
                    isinstance(expires, bool) or not isinstance(expires, (int, float)) or expires <= time.time()
                ):
                    return None
                return AccessToken(token=token, client_id=entry["user"], scopes=entry.get("scopes", []),
                                   expires_at=int(expires) if expires is not None else None, subject=entry["user"])
        return None
