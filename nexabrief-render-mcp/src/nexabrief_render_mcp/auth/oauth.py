"""Servidor OAuth minimo para un solo dueno: registro dinamico, consentimiento con clave, tokens.

El dueno aprueba cada conexion pegando una de sus claves de acceso (las de api_keys.json) en la
pantalla de consentimiento. Asi no hay otro secreto que administrar y cada token queda ligado
a un usuario y a sus scopes. Los tokens se guardan como hash SHA-256.
"""
from __future__ import annotations

import hashlib
import html
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizationParams,
                                      RefreshToken, TokenError, construct_redirect_uri)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from .tokens import ApiKeyVerifier, hash_key

ACCESS_TTL = 3600
REFRESH_TTL = 30 * 86400
CODE_TTL = 300
PENDING_TTL = 600


def _h(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class NexaOAuthProvider:
    def __init__(self, db_path: Path, keys: ApiKeyVerifier, public_url: str):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(db_path), check_same_thread=False)
        self._lock = threading.Lock()
        self._keys = keys
        self._public = public_url.rstrip("/")
        self._pending: dict[str, tuple[OAuthClientInformationFull, AuthorizationParams, float]] = {}
        self._codes: dict[str, AuthorizationCode] = {}
        self._fails: list[float] = []
        with self._lock:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS oauth_clients(client_id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS oauth_tokens(
                    hash TEXT PRIMARY KEY, kind TEXT NOT NULL, client_id TEXT NOT NULL,
                    scopes TEXT NOT NULL, expires_at INTEGER NOT NULL, subject TEXT NOT NULL);
                """
            )

    # clientes ---------------------------------------------------------------
    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM oauth_clients WHERE client_id=?", (client_id,)).fetchone()
        return OAuthClientInformationFull.model_validate_json(row[0]) if row else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO oauth_clients(client_id, data) VALUES(?,?)",
                             (client_info.client_id, client_info.model_dump_json()))
            self._db.commit()

    # autorizacion -----------------------------------------------------------
    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        now = time.time()
        self._pending = {k: v for k, v in self._pending.items() if now - v[2] < PENDING_TTL}
        pending_id = secrets.token_urlsafe(24)
        self._pending[pending_id] = (client, params, now)
        return f"{self._public}/consent?id={pending_id}"

    def _locked_out(self) -> bool:
        now = time.time()
        self._fails = [t for t in self._fails if now - t < 600]
        return len(self._fails) >= 5

    def consent_page(self, pending_id: str, error: str = "") -> HTMLResponse:
        note = f'<p class="err">{html.escape(error)}</p>' if error else ""
        return HTMLResponse(f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Autorizar conexion</title>
<style>:root{{--bg:#fff;--fg:#14161a;--mut:#5b6270;--line:#d9dde4;--acc:#1f4fd8}}
@media (prefers-color-scheme:dark){{:root{{--bg:#101215;--fg:#eceef2;--mut:#98a0ae;--line:#2a2f38;--acc:#7da2ff}}}}
body{{background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif;margin:0;padding:24px 16px}}
main{{max-width:420px;margin:8vh auto}}input{{width:100%;box-sizing:border-box;padding:10px;border:1px solid var(--line);
border-radius:8px;background:transparent;color:inherit;font:inherit}}button{{margin-top:12px;padding:10px 16px;border:0;
border-radius:8px;background:var(--acc);color:#fff;font:inherit;cursor:pointer}}.err{{color:#c0392b}}p{{color:var(--mut)}}</style>
</head><body><main><h1>Autorizar conexion</h1>
<p>Una aplicacion pide permiso para crear y consultar videos. Pega tu clave de acceso para aprobarla.</p>{note}
<form method="post" action="/consent"><input type="hidden" name="id" value="{html.escape(pending_id)}">
<input type="password" name="clave" autocomplete="off" required autofocus>
<button type="submit">Autorizar</button></form></main></body></html>""")

    async def handle_consent(self, request: Request) -> Response:
        if request.method == "GET":
            pending_id = request.query_params.get("id", "")
            if pending_id not in self._pending:
                return HTMLResponse("Solicitud vencida.", status_code=400)
            return self.consent_page(pending_id)
        form = await request.form()
        pending_id = str(form.get("id", ""))
        entry = self._pending.get(pending_id)
        if entry is None:
            return HTMLResponse("Solicitud vencida.", status_code=400)
        if self._locked_out():
            return self.consent_page(pending_id, "Demasiados intentos. Espera unos minutos.")
        digest = hash_key(str(form.get("clave", "")).strip())
        match = next((e for e in self._keys._entries() if e.get("sha256") == digest), None)
        if match is None:
            self._fails.append(time.time())
            return self.consent_page(pending_id, "Clave incorrecta.")
        client, params, _ = self._pending.pop(pending_id)
        scopes = [s for s in (params.scopes or match["scopes"]) if s in match["scopes"]] or match["scopes"]
        code = secrets.token_urlsafe(32)
        self._codes[code] = AuthorizationCode(
            code=code, scopes=scopes, expires_at=time.time() + CODE_TTL, client_id=client.client_id or "",
            code_challenge=params.code_challenge, redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=params.resource, subject=match["user"])
        return RedirectResponse(construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state),
                                status_code=302)

    # tokens -----------------------------------------------------------------
    def _issue(self, client_id: str, scopes: list[str], subject: str) -> OAuthToken:
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(time.time())
        with self._lock:
            self._db.execute("DELETE FROM oauth_tokens WHERE expires_at < ?", (now,))
            for token, kind, ttl in ((access, "access", ACCESS_TTL), (refresh, "refresh", REFRESH_TTL)):
                self._db.execute("INSERT INTO oauth_tokens VALUES(?,?,?,?,?,?)",
                                 (_h(token), kind, client_id, " ".join(scopes), now + ttl, subject))
            self._db.commit()
        return OAuthToken(access_token=access, token_type="Bearer", expires_in=ACCESS_TTL,
                          scope=" ".join(scopes), refresh_token=refresh)

    async def load_authorization_code(self, client: OAuthClientInformationFull, authorization_code: str):
        code = self._codes.get(authorization_code)
        if code is None or code.client_id != client.client_id or code.expires_at < time.time():
            return None
        return code

    async def exchange_authorization_code(self, client, authorization_code: AuthorizationCode) -> OAuthToken:
        self._codes.pop(authorization_code.code, None)
        return self._issue(client.client_id or "", authorization_code.scopes, authorization_code.subject or "")

    def _lookup(self, token: str, kind: str):
        with self._lock:
            return self._db.execute(
                "SELECT client_id, scopes, expires_at, subject FROM oauth_tokens WHERE hash=? AND kind=?",
                (_h(token), kind)).fetchone()

    async def load_refresh_token(self, client, refresh_token: str):
        row = self._lookup(refresh_token, "refresh")
        if not row or row[0] != client.client_id or row[2] < time.time():
            return None
        return RefreshToken(token=refresh_token, client_id=row[0], scopes=row[1].split(), expires_at=row[2], subject=row[3])

    async def exchange_refresh_token(self, client, refresh_token: RefreshToken, scopes: list[str]) -> OAuthToken:
        granted = [s for s in scopes if s in refresh_token.scopes] or refresh_token.scopes
        with self._lock:
            self._db.execute("DELETE FROM oauth_tokens WHERE hash=?", (_h(refresh_token.token),))
            self._db.commit()
        return self._issue(refresh_token.client_id, granted, refresh_token.subject or "")

    async def load_access_token(self, token: str) -> AccessToken | None:
        row = self._lookup(token, "access")
        if row and row[2] >= time.time():
            return AccessToken(token=token, client_id=row[0], scopes=row[1].split(), expires_at=row[2], subject=row[3])
        return await self._keys.verify_token(token)  # claves de acceso directas

    async def revoke_token(self, token) -> None:
        with self._lock:
            self._db.execute("DELETE FROM oauth_tokens WHERE hash=?", (_h(token.token),))
            self._db.commit()
