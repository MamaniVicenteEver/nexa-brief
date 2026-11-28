"""Unico punto que habla con el servidor privado: lista blanca de rutas y credencial propia."""
from __future__ import annotations

import httpx

from ..config import Settings
from ..security.error_mask import ApiError

_ALLOWED = (
    ("GET", "/catalogo"),
    ("POST", "/jobs"),
    ("GET", "/jobs/"),
    ("POST", "/jobs/"),
)


class Backend:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = httpx.AsyncClient(base_url=f"{settings.backend_url}/api/v1/agente", timeout=30.0)

    def _token(self) -> str:
        try:
            return self._settings.backend_token_file.read_text(encoding="utf-8").strip()
        except OSError:
            raise ApiError("ERR_UNAVAILABLE") from None

    def _check(self, method: str, path: str) -> None:
        if not any(method == m and (path == p or (p.endswith("/") and path.startswith(p))) for m, p in _ALLOWED):
            raise ApiError("ERR_FORBIDDEN")

    async def request(self, method: str, path: str, json: dict | None = None) -> httpx.Response:
        self._check(method, path)
        try:
            response = await self._client.request(method, path, json=json, headers={"X-Nexa-Agente": self._token()})
        except httpx.HTTPError:
            raise ApiError("ERR_UNAVAILABLE") from None
        if response.status_code >= 400:
            detail = {}
            try:
                detail = response.json().get("detail", {})
            except ValueError:
                pass
            code = detail.get("codigo") if isinstance(detail, dict) else None
            raise ApiError(code or "ERR_UNAVAILABLE", detail.get("campos") if isinstance(detail, dict) else None)
        return response

    async def json(self, method: str, path: str, body: dict | None = None) -> dict:
        return (await self.request(method, path, body)).json()
