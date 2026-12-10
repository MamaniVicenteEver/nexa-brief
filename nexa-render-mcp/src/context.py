"""Shared request context for configuration, storage, backend access, and limits."""
from __future__ import annotations

import time
from dataclasses import dataclass

from mcp.server.auth.middleware.auth_context import get_access_token

from .config import Settings
from .gateway.backend_client import Backend
from .security.error_mask import ApiError
from .security.rate_limit import RateLimiter
from .store.jobs import Store
from .store.uploads import Uploads


@dataclass
class RequestContext:
    settings: Settings
    store: Store
    backend: Backend
    limiter: RateLimiter
    uploads: Uploads | None = None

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

    async def refresh_active_jobs(self, owner: str) -> int:
        """Refresh open jobs and return the number still in progress."""
        active_count = 0
        for job_id, production_id in self.store.active_jobs(owner):
            try:
                data = await self.backend.json("GET", f"/jobs/{production_id}")
                self.store.set_state(job_id, data["estado"])
                if data["estado"] in {"queued", "processing", "needs_input"}:
                    active_count += 1
            except ApiError:
                active_count += 1
        return active_count

    def count_jobs_last_day(self, owner: str) -> int:
        return self.store.created_since(owner, time.time() - 86400)


# Keep the old Python import available for code that imported this internal type.
Ctx = RequestContext
