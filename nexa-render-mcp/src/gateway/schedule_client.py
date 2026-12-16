"""Narrow authenticated client for the Schedule API; never accepts arbitrary URLs."""

from __future__ import annotations

import re
import httpx
from ..security.error_mask import ApiError

_ID = r"[A-Za-z0-9_-]{1,128}"
_ALLOWED = {
    "GET": (
        r"/agenda",
        r"/status",
        r"/category-counts",
        rf"/language-publications/{_ID}",
        rf"/language-destinations/{_ID}",
        r"/video-series",
        r"/video-series/[a-f0-9]{40}",
        r"/capabilities",
        r"/image-posts",
        rf"/image-posts/{_ID}/accounts",
        r"/render-candidates",
        r"/publication-candidates",
        r"/series",
        rf"/episodes/{_ID}",
        rf"/render-batches/{_ID}",
        rf"/series/{_ID}",
    ),
    "POST": (
        r"/requests/preview",
        r"/language-publications(?:/preview|/prepare)?",
        r"/video-series(?:/preview)?",
        r"/video-series/[a-f0-9]{40}/(?:calendar/preview|deliveries|parts/[0-9]{1,2}/retry)",
        r"/episodes",
        rf"/episodes/{_ID}/preview",
        rf"/episodes/{_ID}/actions",
        r"/render-batches/preview",
        r"/render-batches",
        r"/publications/preview",
        r"/publications",
        rf"/image-posts/{_ID}/deliveries",
        rf"/image-posts/deliveries/{_ID}/cancel",
        r"/series",
        r"/series/preview",
        rf"/series/{_ID}/preview",
        rf"/series/{_ID}/actions",
    ),
    "PATCH": (rf"/episodes/{_ID}", rf"/series/{_ID}", r"/video-series/[a-f0-9]{40}/parts/[0-9]{1,2}"),
}
_SCOPES = {"schedule:read", "schedule:write", "schedule:publish", "schedule:image:read", "schedule:image:publish"}


class ScheduleBackend:
    def __init__(self, settings):
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=f"{settings.backend_url}/api/v1/schedule", timeout=30.0
        )

    async def json(
        self,
        method: str,
        path: str,
        *,
        actor: str,
        scopes: set[str],
        body=None,
        params=None,
    ):
        if not any(re.fullmatch(pattern, path) for pattern in _ALLOWED.get(method, ())):
            raise ApiError("ERR_FORBIDDEN")
        if not isinstance(actor, str) or not re.fullmatch(
            r"[A-Za-z0-9_.@-]{1,200}", actor
        ):
            raise ApiError("ERR_FORBIDDEN")
        scopes = set(scopes) & _SCOPES
        if not scopes:
            raise ApiError("ERR_FORBIDDEN")
        try:
            token = self._settings.schedule_token_file.read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            raise ApiError("ERR_UNAVAILABLE") from None
        if not token or "\n" in token or "\r" in token:
            raise ApiError("ERR_UNAVAILABLE")
        try:
            response = await self._client.request(
                method,
                path,
                json=body,
                params=params,
                headers={
                    "X-Nexa-Schedule": token,
                    "X-Nexa-Schedule-Actor": actor,
                    "X-Nexa-Schedule-Scopes": " ".join(sorted(scopes)),
                },
            )
        except httpx.HTTPError:
            raise ApiError("ERR_UNAVAILABLE") from None
        if response.status_code >= 400:
            code = {
                400: "ERR_INVALID_INPUT",
                401: "ERR_FORBIDDEN",
                403: "ERR_FORBIDDEN",
                404: "ERR_NOT_FOUND",
                409: "ERR_CONFLICT",
                422: "ERR_INVALID_INPUT",
                429: "ERR_RATE_LIMIT",
                503: "ERR_UNAVAILABLE",
            }.get(response.status_code, "ERR_UNAVAILABLE")
            fields = None
            if path.startswith(("/video-series", "/language-publications")) and response.status_code in {409, 422}:
                try:
                    message = response.json().get("detail")
                except ValueError:
                    message = None
                if isinstance(message, str) and not re.search(r"/(?:home|root|tmp|var|app)/", message):
                    fields = [{"field": "series", "issue": message[:300]}]
            raise ApiError(code, fields)
        try:
            return response.json()
        except ValueError:
            raise ApiError("ERR_UNAVAILABLE") from None
