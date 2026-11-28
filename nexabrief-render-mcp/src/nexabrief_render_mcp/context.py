"""Piezas compartidas por las herramientas: configuracion, almacen, cliente y limites."""
from __future__ import annotations

import time
from dataclasses import dataclass

from mcp.server.auth.middleware.auth_context import get_access_token

from .config import Settings
from .gateway.backend_client import Backend
from .security.error_mask import ApiError
from .security.rate_limit import RateLimiter
from .store.jobs import Store


@dataclass
class Ctx:
    settings: Settings
    store: Store
    backend: Backend
    limiter: RateLimiter

    def user(self, scope: str) -> str:
        token = get_access_token()
        if token is None:
            raise ApiError("ERR_FORBIDDEN")
        if scope not in token.scopes:
            raise ApiError("ERR_FORBIDDEN")
        user = token.subject or token.client_id
        if not self.limiter.allow(user):
            raise ApiError("ERR_RATE_LIMIT")
        return user

    async def refresh_active(self, owner: str) -> int:
        """Actualiza el estado de los jobs abiertos y devuelve cuantos siguen en curso."""
        still = 0
        for job_id, production_id in self.store.active_jobs(owner):
            try:
                data = await self.backend.json("GET", f"/jobs/{production_id}")
                self.store.set_state(job_id, data["estado"])
                if data["estado"] in {"queued", "processing", "needs_input"}:
                    still += 1
            except ApiError:
                still += 1
        return still

    def daily_count(self, owner: str) -> int:
        return self.store.created_since(owner, time.time() - 86400)
