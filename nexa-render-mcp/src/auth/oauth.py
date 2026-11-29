"""Minimal single-owner OAuth provider with dynamic registration and access-key consent.

The owner approves each connection by entering an access key from api_keys.json on the consent
page. No additional secret needs to be managed, and every token is tied to a user and scopes.
Tokens are stored as SHA-256 hashes.
"""
from __future__ import annotations

import hashlib
import html
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from mcp.server.auth.provider import (AccessToken, AuthorizationCode, AuthorizationParams, AuthorizeError,
                                      RefreshToken, TokenError, construct_redirect_uri)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyHttpUrl, ValidationError
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from .tokens import ApiKeyVerifier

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
        self._resource = str(AnyHttpUrl(f"{self._public}/mcp")).removesuffix("/")
        with self._lock:
            # Serialize startup migrations across processes as well as threads. SQLite DDL is
            # transactional, so a second process will inspect the schema only after this one commits.
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute(
                    "CREATE TABLE IF NOT EXISTS oauth_clients(client_id TEXT PRIMARY KEY, data TEXT NOT NULL)")
                self._db.execute(
                    """CREATE TABLE IF NOT EXISTS oauth_tokens(
                        hash TEXT PRIMARY KEY, kind TEXT NOT NULL, client_id TEXT NOT NULL,
                        scopes TEXT NOT NULL, expires_at INTEGER NOT NULL, subject TEXT NOT NULL,
                        family_id TEXT, resource TEXT)""")
                # Existing rows have neither session pairing nor an audience. Keep them intact,
                # leave the new columns NULL, and fail closed instead of guessing metadata.
                columns = {row[1] for row in self._db.execute("PRAGMA table_info(oauth_tokens)")}
                if "family_id" not in columns:
                    self._db.execute("ALTER TABLE oauth_tokens ADD COLUMN family_id TEXT")
                if "resource" not in columns:
                    self._db.execute("ALTER TABLE oauth_tokens ADD COLUMN resource TEXT")
                self._db.execute(
                    "CREATE INDEX IF NOT EXISTS oauth_tokens_family_idx ON oauth_tokens(family_id, client_id)")
                self._db.execute(
                    """CREATE TABLE IF NOT EXISTS oauth_pending(
                        id_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL,
                        params_json TEXT NOT NULL, created_at REAL NOT NULL)""")
                self._db.execute(
                    "CREATE INDEX IF NOT EXISTS oauth_pending_created_idx ON oauth_pending(created_at)")
                self._db.execute(
                    """CREATE TABLE IF NOT EXISTS oauth_authorization_codes(
                        code_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL, scopes_json TEXT NOT NULL,
                        expires_at REAL NOT NULL, code_challenge TEXT NOT NULL, redirect_uri TEXT NOT NULL,
                        redirect_uri_provided_explicitly INTEGER NOT NULL, resource TEXT, subject TEXT NOT NULL)""")
                self._db.execute(
                    "CREATE INDEX IF NOT EXISTS oauth_codes_expiry_idx ON oauth_authorization_codes(expires_at)")
                self._db.execute(
                    """CREATE TABLE IF NOT EXISTS oauth_consent_attempts(
                        attempt_id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at REAL NOT NULL,
                        status TEXT NOT NULL CHECK(status IN ('pending', 'failed')))""")
                self._db.execute(
                    "CREATE INDEX IF NOT EXISTS oauth_attempts_time_idx ON oauth_consent_attempts(occurred_at)")
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    # Clients ----------------------------------------------------------------
    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM oauth_clients WHERE client_id=?", (client_id,)).fetchone()
        return OAuthClientInformationFull.model_validate_json(row[0]) if row else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO oauth_clients(client_id, data) VALUES(?,?)",
                             (client_info.client_id, client_info.model_dump_json()))
            self._db.commit()

    # Authorization ----------------------------------------------------------
    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        if params.resource is not None:
            try:
                requested = str(AnyHttpUrl(params.resource)).removesuffix("/")
            except (TypeError, ValueError, ValidationError):
                raise AuthorizeError("invalid_request", "The requested resource is invalid.") from None
            if requested != self._resource:
                raise AuthorizeError("invalid_request", "The requested resource is not this server.")
        pending_id = secrets.token_urlsafe(24)
        self._store_pending(client.client_id or "", params, pending_id)
        return f"{self._public}/consent?id={pending_id}"

    def _store_pending(
        self, client_id: str, params: AuthorizationParams, pending_id: str, created_at: float | None = None,
    ) -> None:
        now = time.time() if created_at is None else created_at
        # Bind requests without an explicit resource to this server as well. A shared
        # database must not let another server approve the request under its audience.
        if params.resource is None:
            params = params.model_copy(update={"resource": self._resource})
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute("DELETE FROM oauth_pending WHERE created_at<=?", (now - PENDING_TTL,))
                self._db.execute("DELETE FROM oauth_authorization_codes WHERE expires_at<=?", (now,))
                self._db.execute(
                    "INSERT OR REPLACE INTO oauth_pending(id_hash, client_id, params_json, created_at) "
                    "VALUES(?,?,?,?)",
                    (_h(pending_id), client_id, params.model_dump_json(), now),
                )
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def _pending_entry(self, pending_id: str):
        now = time.time()
        with self._lock:
            row = self._db.execute(
                "SELECT client_id, params_json, created_at FROM oauth_pending WHERE id_hash=?",
                (_h(pending_id),),
            ).fetchone()
            if row is None:
                return None
            if now - row[2] >= PENDING_TTL:
                self._db.execute("DELETE FROM oauth_pending WHERE id_hash=?", (_h(pending_id),))
                self._db.commit()
                return None
        try:
            params = AuthorizationParams.model_validate_json(row[1])
        except (TypeError, ValueError, ValidationError):
            with self._lock:
                self._db.execute("DELETE FROM oauth_pending WHERE id_hash=?", (_h(pending_id),))
                self._db.commit()
            return None
        if not self._matches_resource(params.resource):
            return None
        return row[0], params, row[2]

    def _matches_resource(self, resource: str | None) -> bool:
        try:
            return resource is not None and str(AnyHttpUrl(resource)).removesuffix("/") == self._resource
        except (TypeError, ValueError, ValidationError):
            return False

    def _reserve_consent_attempt(self) -> int | None:
        now = time.time()
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute("DELETE FROM oauth_consent_attempts WHERE occurred_at<=?", (now - 600,))
                count = self._db.execute("SELECT COUNT(*) FROM oauth_consent_attempts").fetchone()[0]
                if count >= 5:
                    self._db.commit()
                    return None
                result = self._db.execute(
                    "INSERT INTO oauth_consent_attempts(occurred_at, status) VALUES(?, 'pending')", (now,)
                )
                attempt_id = result.lastrowid
                self._db.commit()
                return attempt_id
            except BaseException:
                self._db.rollback()
                raise

    def _finish_consent_attempt(self, attempt_id: int, failed: bool) -> None:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                if failed:
                    self._db.execute(
                        "UPDATE oauth_consent_attempts SET occurred_at=?, status='failed' WHERE attempt_id=?",
                        (time.time(), attempt_id),
                    )
                else:
                    self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def _approve_pending(self, pending_id: str, access_key: str, attempt_id: int) -> tuple[str | None, str | None]:
        """Atomically consume consent state and store a hashed authorization code."""
        pending_hash = _h(pending_id)
        now = time.time()
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT client_id, params_json, created_at FROM oauth_pending WHERE id_hash=?", (pending_hash,)
                ).fetchone()
                if row is None or now - row[2] >= PENDING_TTL:
                    if row is not None:
                        self._db.execute("DELETE FROM oauth_pending WHERE id_hash=?", (pending_hash,))
                    self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                    self._db.commit()
                    return None, "expired"

                # Recheck under the same database lock used by revocation. A key
                # removed after the initial check must not mint a fresh code.
                verified = self._keys.verify_token_sync(access_key)
                if verified is None:
                    self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                    self._db.commit()
                    return None, "invalid_key"
                params = AuthorizationParams.model_validate_json(row[1])
                if not self._matches_resource(params.resource):
                    self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                    self._db.commit()
                    return None, "expired"
                requested = params.scopes if params.scopes is not None else verified.scopes
                if any(scope not in verified.scopes for scope in requested):
                    self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                    self._db.commit()
                    return None, "scope"

                code = secrets.token_urlsafe(32)
                code_expires_at = now + CODE_TTL
                redirect_url = construct_redirect_uri(
                    str(params.redirect_uri), code=code, state=params.state,
                )
                deleted = self._db.execute("DELETE FROM oauth_pending WHERE id_hash=?", (pending_hash,))
                if deleted.rowcount != 1:
                    raise RuntimeError("The consent request was already consumed.")
                self._db.execute(
                    """INSERT INTO oauth_authorization_codes(
                        code_hash, client_id, scopes_json, expires_at, code_challenge, redirect_uri,
                        redirect_uri_provided_explicitly, resource, subject) VALUES(?,?,?,?,?,?,?,?,?)""",
                    (_h(code), row[0], json.dumps(list(requested)), code_expires_at, params.code_challenge,
                     str(params.redirect_uri), int(params.redirect_uri_provided_explicitly), params.resource,
                     verified.subject or verified.client_id),
                )
                self._db.execute("DELETE FROM oauth_consent_attempts WHERE attempt_id=?", (attempt_id,))
                self._db.commit()
                return redirect_url, None
            except BaseException:
                self._db.rollback()
                raise

    def consent_page(self, pending_id: str, error: str = "") -> HTMLResponse:
        note = f'<p class="err">{html.escape(error)}</p>' if error else ""
        return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Authorize connection</title>
<style>:root{{--bg:#fff;--fg:#14161a;--mut:#5b6270;--line:#d9dde4;--acc:#1f4fd8}}
@media (prefers-color-scheme:dark){{:root{{--bg:#101215;--fg:#eceef2;--mut:#98a0ae;--line:#2a2f38;--acc:#7da2ff}}}}
body{{background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif;margin:0;padding:24px 16px}}
main{{max-width:420px;margin:8vh auto}}input{{width:100%;box-sizing:border-box;padding:10px;border:1px solid var(--line);
border-radius:8px;background:transparent;color:inherit;font:inherit}}button{{margin-top:12px;padding:10px 16px;border:0;
border-radius:8px;background:var(--acc);color:#fff;font:inherit;cursor:pointer}}.err{{color:#c0392b}}p{{color:var(--mut)}}</style>
</head><body><main><h1>Authorize connection</h1>
<p>An application is requesting permission to create and check videos. Enter your access key to approve it.</p>{note}
<form method="post" action="/consent"><input type="hidden" name="id" value="{html.escape(pending_id)}">
<input type="password" name="access_key" autocomplete="off" required autofocus>
<button type="submit">Authorize</button></form></main></body></html>""")

    async def handle_consent(self, request: Request) -> Response:
        if request.method == "GET":
            pending_id = request.query_params.get("id", "")
            if self._pending_entry(pending_id) is None:
                return HTMLResponse("This authorization request has expired.", status_code=400)
            return self.consent_page(pending_id)
        form = await request.form()
        pending_id = str(form.get("id", ""))
        if self._pending_entry(pending_id) is None:
            return HTMLResponse("This authorization request has expired.", status_code=400)
        attempt_id = self._reserve_consent_attempt()
        if attempt_id is None:
            return self.consent_page(pending_id, "Too many attempts. Wait a few minutes.")
        access_key = str(form.get("access_key", "")).strip()
        try:
            verified = await self._keys.verify_token(access_key)
        except BaseException:
            self._finish_consent_attempt(attempt_id, failed=False)
            raise
        if verified is None:
            self._finish_consent_attempt(attempt_id, failed=True)
            return self.consent_page(pending_id, "Incorrect access key.")
        try:
            redirect_url, error = self._approve_pending(pending_id, access_key, attempt_id)
        except BaseException:
            # A failed approval transaction should not leave a reserved attempt behind.
            self._finish_consent_attempt(attempt_id, failed=False)
            raise
        if error == "expired":
            return HTMLResponse("This authorization request has expired.", status_code=400)
        if error == "scope":
            return self.consent_page(pending_id, "This key does not grant the requested permissions.")
        if error == "invalid_key":
            return self.consent_page(pending_id, "Incorrect access key.")
        return RedirectResponse(redirect_url, status_code=302)

    # Tokens -----------------------------------------------------------------
    def _insert_token_pair_locked(
        self, client_id: str, scopes: list[str], subject: str, family_id: str, resource: str,
    ) -> OAuthToken:
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(time.time())
        for token, kind, ttl in ((access, "access", ACCESS_TTL), (refresh, "refresh", REFRESH_TTL)):
            self._db.execute(
                "INSERT INTO oauth_tokens(hash, kind, client_id, scopes, expires_at, subject, family_id, resource) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (_h(token), kind, client_id, " ".join(scopes), now + ttl, subject, family_id, resource),
            )
        return OAuthToken(access_token=access, token_type="Bearer", expires_in=ACCESS_TTL,
                          scope=" ".join(scopes), refresh_token=refresh)

    def _issue(self, client_id: str, scopes: list[str], subject: str) -> OAuthToken:
        now = int(time.time())
        family_id = secrets.token_urlsafe(24)
        with self._lock:
            try:
                self._db.execute("DELETE FROM oauth_tokens WHERE expires_at < ?", (now,))
                issued = self._insert_token_pair_locked(client_id, scopes, subject, family_id, self._resource)
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise
        return issued

    async def load_authorization_code(self, client: OAuthClientInformationFull, authorization_code: str):
        with self._lock:
            row = self._db.execute(
                "SELECT client_id, scopes_json, expires_at, code_challenge, redirect_uri, "
                "redirect_uri_provided_explicitly, resource, subject "
                "FROM oauth_authorization_codes WHERE code_hash=?",
                (_h(authorization_code),),
            ).fetchone()
        if row is None or row[0] != client.client_id or row[2] < time.time():
            return None
        return AuthorizationCode(
            code=authorization_code, scopes=json.loads(row[1]), expires_at=row[2], client_id=row[0],
            code_challenge=row[3], redirect_uri=row[4],
            redirect_uri_provided_explicitly=bool(row[5]), resource=row[6], subject=row[7],
        )

    async def exchange_authorization_code(self, client, authorization_code: AuthorizationCode) -> OAuthToken:
        now = time.time()
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT client_id, scopes_json, expires_at, code_challenge, redirect_uri, "
                    "redirect_uri_provided_explicitly, resource, subject "
                    "FROM oauth_authorization_codes WHERE code_hash=?",
                    (_h(authorization_code.code),),
                ).fetchone()
                if row is None or row[0] != client.client_id or row[2] < now:
                    raise TokenError("invalid_grant", "The authorization code is invalid or expired.")
                if row[6] is not None:
                    try:
                        code_resource = str(AnyHttpUrl(row[6])).removesuffix("/")
                    except (TypeError, ValueError, ValidationError):
                        code_resource = None
                    if code_resource != self._resource:
                        raise TokenError("invalid_grant", "The authorization code is for a different resource.")
                deleted = self._db.execute(
                    "DELETE FROM oauth_authorization_codes WHERE code_hash=? AND client_id=? AND expires_at>=?",
                    (_h(authorization_code.code), client.client_id, now),
                )
                if deleted.rowcount != 1:
                    raise TokenError("invalid_grant", "The authorization code is invalid or expired.")
                family_id = secrets.token_urlsafe(24)
                issued = self._insert_token_pair_locked(
                    client.client_id or "", json.loads(row[1]), row[7], family_id, self._resource,
                )
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise
        return issued

    def _lookup(self, token: str, kind: str):
        with self._lock:
            return self._db.execute(
                "SELECT client_id, scopes, expires_at, subject, family_id, resource "
                "FROM oauth_tokens WHERE hash=? AND kind=?",
                (_h(token), kind)).fetchone()

    def _active_session_row(self, row, client_id: str | None = None) -> bool:
        return bool(row and row[2] >= time.time() and row[4] and row[5] == self._resource
                    and (client_id is None or row[0] == client_id))

    async def load_refresh_token(self, client, refresh_token: str):
        row = self._lookup(refresh_token, "refresh")
        if not self._active_session_row(row, client.client_id):
            return None
        return RefreshToken(token=refresh_token, client_id=row[0], scopes=row[1].split(), expires_at=row[2], subject=row[3])

    async def exchange_refresh_token(self, client, refresh_token: RefreshToken, scopes: list[str]) -> OAuthToken:
        if any(scope not in refresh_token.scopes for scope in scopes):
            raise TokenError("invalid_scope", "The requested permissions exceed this token's permissions.")
        now = int(time.time())
        with self._lock:
            try:
                row = self._db.execute(
                    "SELECT client_id, scopes, expires_at, subject, family_id, resource "
                    "FROM oauth_tokens WHERE hash=? AND kind='refresh'",
                    (_h(refresh_token.token),),
                ).fetchone()
                if (not self._active_session_row(row, client.client_id)
                        or refresh_token.client_id != client.client_id):
                    raise TokenError("invalid_grant", "The refresh token is invalid or expired.")
                stored_scopes = row[1].split()
                if any(scope not in stored_scopes for scope in scopes):
                    raise TokenError("invalid_scope", "The requested permissions exceed this token's permissions.")
                granted = scopes or stored_scopes
                result = self._db.execute("DELETE FROM oauth_tokens WHERE hash=? AND kind='refresh' AND client_id=? "
                                          "AND family_id=? AND resource=? AND expires_at>=?",
                                          (_h(refresh_token.token), client.client_id, row[4], row[5], now))
                if result.rowcount != 1:
                    raise TokenError("invalid_grant", "The refresh token is invalid or expired.")
                issued = self._insert_token_pair_locked(client.client_id, granted, row[3], row[4], row[5])
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise
        return issued

    async def load_access_token(self, token: str) -> AccessToken | None:
        row = self._lookup(token, "access")
        if self._active_session_row(row):
            return AccessToken(token=token, client_id=row[0], scopes=row[1].split(), expires_at=row[2],
                               subject=row[3], resource=row[5])
        direct_key = await self._keys.verify_token(token)
        if direct_key is not None:
            direct_key.resource = self._resource
        return direct_key

    async def revoke_token(self, token) -> None:
        with self._lock:
            row = self._db.execute("SELECT family_id, client_id FROM oauth_tokens WHERE hash=?",
                                   (_h(token.token),)).fetchone()
            if row and row[0]:
                self._db.execute("DELETE FROM oauth_tokens WHERE family_id=? AND client_id=?", row)
            else:
                # Legacy rows have no safe family mapping; delete only the submitted token.
                self._db.execute("DELETE FROM oauth_tokens WHERE hash=?", (_h(token.token),))
            self._db.commit()
