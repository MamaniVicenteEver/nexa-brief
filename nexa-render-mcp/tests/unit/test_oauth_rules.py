"""OAuth rules using only temporary databases and fictitious credentials."""
import asyncio
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from mcp.server.auth.provider import AuthorizationParams, AuthorizeError, TokenError
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.shared.auth import OAuthClientInformationFull
from pydantic import AnyHttpUrl
from starlette.requests import Request

from nexa_render_mcp.auth.oauth import NexaOAuthProvider
from nexa_render_mcp.auth.tokens import ApiKeyVerifier, hash_key


class _Request:
    method = "POST"

    def __init__(self, pending_id, key):
        self.pending_id = pending_id
        self.key = key

    async def form(self):
        return {"id": self.pending_id, "access_key": self.key}


def _provider(tmp_path, *, expires_at=None, allowed=("video:read",), requested=("video:read",)):
    keys = tmp_path / "keys.json"
    keys.write_text(json.dumps({"keys": [{
        "sha256": hash_key("test-key"), "user": "test-owner", "scopes": list(allowed),
        "expires_at": expires_at,
    }]}))
    provider = NexaOAuthProvider(tmp_path / "oauth.db", ApiKeyVerifier(keys), "http://localhost")
    client = OAuthClientInformationFull(
        client_id="test-client", redirect_uris=["http://localhost/callback"],
    )
    params = AuthorizationParams(
        scopes=list(requested) if requested is not None else None,
        code_challenge="test-challenge", redirect_uri="http://localhost/callback",
        redirect_uri_provided_explicitly=True, resource=None, state=None,
    )
    provider._store_pending(client.client_id, params, "pending")
    return provider, client


@pytest.mark.asyncio
async def test_consent_rejects_expired_access_key(tmp_path):
    provider, _ = _provider(tmp_path, expires_at=time.time() - 10)
    response = await provider.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 200
    assert b"Incorrect access key" in response.body
    assert provider._pending_entry("pending") is not None


@pytest.mark.asyncio
async def test_consent_rechecks_key_before_issuing_code(tmp_path, monkeypatch):
    provider, _ = _provider(tmp_path)
    original_verify = provider._keys.verify_token

    async def revoke_after_first_check(token):
        result = await original_verify(token)
        (tmp_path / "keys.json").write_text(json.dumps({"keys": []}))
        return result

    monkeypatch.setattr(provider._keys, "verify_token", revoke_after_first_check)
    response = await provider.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 200 and b"Incorrect access key" in response.body
    assert provider._db.execute("SELECT COUNT(*) FROM oauth_authorization_codes").fetchone()[0] == 0


@pytest.mark.asyncio
async def test_epoch_zero_is_an_expired_key(tmp_path):
    provider, _ = _provider(tmp_path, expires_at=0)
    assert await provider._keys.verify_token("test-key") is None


@pytest.mark.asyncio
async def test_expired_pending_request_cannot_be_approved(tmp_path):
    provider, client = _provider(tmp_path)
    with provider._lock:
        provider._db.execute(
            "UPDATE oauth_pending SET created_at=? WHERE id_hash=?",
            (time.time() - 601, hash_key("pending")),
        )
        provider._db.commit()
    response = await provider.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 400
    assert provider._pending_entry("pending") is None


@pytest.mark.asyncio
async def test_consent_rejects_permissions_not_granted_by_key(tmp_path):
    provider, _ = _provider(tmp_path, requested=("video:create",))
    response = await provider.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 200
    assert b"does not grant" in response.body
    assert provider._pending_entry("pending") is not None


@pytest.mark.asyncio
async def test_authorization_code_is_single_use_and_preserves_owner(tmp_path):
    provider, client = _provider(tmp_path)
    response = await provider.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 302
    code_value = parse_qs(urlparse(response.headers["location"]).query)["code"][0]
    with provider._lock:
        row = provider._db.execute(
            "SELECT code_hash FROM oauth_authorization_codes"
        ).fetchone()
    assert row == (hash_key(code_value),)
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None
    assert code.subject == "test-owner"
    issued = await provider.exchange_authorization_code(client, code)
    token = await provider.load_access_token(issued.access_token)
    assert token.subject == "test-owner" and token.scopes == ["video:read"]
    assert token.resource == "http://localhost/mcp"
    with pytest.raises(TokenError) as error:
        await provider.exchange_authorization_code(client, code)
    assert error.value.error == "invalid_grant"


@pytest.mark.asyncio
async def test_code_consumption_and_token_pair_issuance_roll_back_together(tmp_path, monkeypatch):
    provider, client = _provider(tmp_path)
    response = await provider.handle_consent(_Request("pending", "test-key"))
    code_value = parse_qs(urlparse(response.headers["location"]).query)["code"][0]
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None

    with monkeypatch.context() as patcher:
        patcher.setattr(
            provider, "_insert_token_pair_locked",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("simulated token insert failure")),
        )
        with pytest.raises(RuntimeError, match="simulated token insert failure"):
            await provider.exchange_authorization_code(client, code)

    # A failed token insert rolls back the code deletion, so retry can complete once.
    assert await provider.load_authorization_code(client, code_value) is not None
    issued = await provider.exchange_authorization_code(client, code)
    assert await provider.load_access_token(issued.access_token) is not None
    with pytest.raises(TokenError) as replay:
        await provider.exchange_authorization_code(client, code)
    assert replay.value.error == "invalid_grant"


@pytest.mark.asyncio
async def test_pending_and_authorization_code_survive_provider_restarts(tmp_path):
    provider_a, client = _provider(tmp_path)
    db_path = tmp_path / "oauth.db"
    keys_path = tmp_path / "keys.json"
    provider_a._db.close()

    provider_b = NexaOAuthProvider(db_path, ApiKeyVerifier(keys_path), "http://localhost")
    response = await provider_b.handle_consent(_Request("pending", "test-key"))
    assert response.status_code == 302
    code_value = parse_qs(urlparse(response.headers["location"]).query)["code"][0]
    provider_b._db.close()

    provider_c = NexaOAuthProvider(db_path, ApiKeyVerifier(keys_path), "http://localhost")
    code = await provider_c.load_authorization_code(client, code_value)
    assert code is not None
    issued = await provider_c.exchange_authorization_code(client, code)
    assert await provider_c.load_access_token(issued.access_token) is not None
    provider_c._db.close()

    provider_d = NexaOAuthProvider(db_path, ApiKeyVerifier(keys_path), "http://localhost")
    with pytest.raises(TokenError) as replay:
        await provider_d.exchange_authorization_code(client, code)
    assert replay.value.error == "invalid_grant"
    assert await provider_d.load_access_token(issued.access_token) is not None
    provider_d._db.close()


@pytest.mark.asyncio
async def test_pending_request_cannot_be_approved_by_another_resource(tmp_path):
    provider_a, client = _provider(tmp_path)
    provider_b = NexaOAuthProvider(tmp_path / "oauth.db", provider_a._keys, "https://other.example")

    rejected = await provider_b.handle_consent(_Request("pending", "test-key"))
    assert rejected.status_code == 400
    assert provider_b._pending_entry("pending") is None

    # Rejecting the wrong audience must not consume the original request.
    approved = await provider_a.handle_consent(_Request("pending", "test-key"))
    assert approved.status_code == 302
    code_value = parse_qs(urlparse(approved.headers["location"]).query)["code"][0]
    code = await provider_a.load_authorization_code(client, code_value)
    assert code.resource == "http://localhost/mcp"
    provider_b._db.close()
    provider_a._db.close()


@pytest.mark.asyncio
async def test_consent_attempt_limit_is_shared_between_provider_instances(tmp_path):
    provider_a, _ = _provider(tmp_path)
    provider_b = NexaOAuthProvider(tmp_path / "oauth.db", ApiKeyVerifier(tmp_path / "keys.json"),
                                   "http://localhost")

    for index in range(5):
        provider = provider_a if index % 2 == 0 else provider_b
        response = await provider.handle_consent(_Request("pending", "wrong-key"))
        assert b"Incorrect access key" in response.body

    blocked = await provider_b.handle_consent(_Request("pending", "test-key"))
    assert b"Too many attempts" in blocked.body


@pytest.mark.asyncio
async def test_concurrent_consent_posts_consume_pending_state_once(tmp_path):
    provider_a, client = _provider(tmp_path)
    provider_b = NexaOAuthProvider(tmp_path / "oauth.db", ApiKeyVerifier(tmp_path / "keys.json"),
                                   "http://localhost")

    def post(provider):
        return asyncio.run(provider.handle_consent(_Request("pending", "test-key")))

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(post, [provider_a, provider_b]))

    assert sorted(response.status_code for response in responses) == [302, 400]
    successful = next(response for response in responses if response.status_code == 302)
    code_value = parse_qs(urlparse(successful.headers["location"]).query)["code"][0]
    code = await provider_b.load_authorization_code(client, code_value)
    assert code is not None
    issued = await provider_a.exchange_authorization_code(client, code)
    with pytest.raises(TokenError) as replay:
        await provider_b.exchange_authorization_code(client, code)
    assert replay.value.error == "invalid_grant"
    assert await provider_b.load_access_token(issued.access_token) is not None


@pytest.mark.asyncio
async def test_refresh_scope_cannot_expand_and_token_is_single_use(tmp_path):
    provider, client = _provider(tmp_path)
    issued = provider._issue("test-client", ["video:read"], "test-owner")
    refresh = await provider.load_refresh_token(client, issued.refresh_token)
    with pytest.raises(TokenError) as error:
        await provider.exchange_refresh_token(client, refresh, ["video:create"])
    assert error.value.error == "invalid_scope"
    assert await provider.load_refresh_token(client, issued.refresh_token) is not None

    renewed = await provider.exchange_refresh_token(client, refresh, ["video:read"])
    assert (await provider.load_access_token(renewed.access_token)).subject == "test-owner"
    with pytest.raises(TokenError) as replay:
        await provider.exchange_refresh_token(client, refresh, ["video:read"])
    assert replay.value.error == "invalid_grant"


@pytest.mark.asyncio
@pytest.mark.parametrize("token_kind", ["access", "refresh"])
async def test_revoking_either_token_invalidates_its_session_only(tmp_path, token_kind):
    provider, client = _provider(tmp_path)
    session_a = provider._issue("test-client", ["video:read"], "test-owner")
    session_b = provider._issue("test-client", ["video:read"], "test-owner")
    access = await provider.load_access_token(session_a.access_token)
    refresh = await provider.load_refresh_token(client, session_a.refresh_token)

    await provider.revoke_token(access if token_kind == "access" else refresh)

    assert await provider.load_access_token(session_a.access_token) is None
    assert await provider.load_refresh_token(client, session_a.refresh_token) is None
    assert await provider.load_access_token(session_b.access_token) is not None
    assert await provider.load_refresh_token(client, session_b.refresh_token) is not None


@pytest.mark.asyncio
async def test_revoking_old_access_invalidates_rotated_tokens_in_same_session(tmp_path):
    provider, client = _provider(tmp_path)
    issued = provider._issue("test-client", ["video:read"], "test-owner")
    old_access = await provider.load_access_token(issued.access_token)
    refresh = await provider.load_refresh_token(client, issued.refresh_token)
    renewed = await provider.exchange_refresh_token(client, refresh, ["video:read"])

    await provider.revoke_token(old_access)

    assert await provider.load_access_token(issued.access_token) is None
    assert await provider.load_refresh_token(client, issued.refresh_token) is None
    assert await provider.load_access_token(renewed.access_token) is None
    assert await provider.load_refresh_token(client, renewed.refresh_token) is None


@pytest.mark.asyncio
async def test_refresh_rotation_rolls_back_if_pair_issuance_fails(tmp_path, monkeypatch):
    provider, client = _provider(tmp_path)
    issued = provider._issue("test-client", ["video:read"], "test-owner")
    refresh = await provider.load_refresh_token(client, issued.refresh_token)

    def fail_issue(*args, **kwargs):
        raise RuntimeError("simulated token insert failure")

    monkeypatch.setattr(provider, "_insert_token_pair_locked", fail_issue)
    with pytest.raises(RuntimeError, match="simulated token insert failure"):
        await provider.exchange_refresh_token(client, refresh, ["video:read"])

    # The prior refresh credential remains usable because deletion and replacement share a txn.
    assert await provider.load_refresh_token(client, issued.refresh_token) is not None
    assert await provider.load_access_token(issued.access_token) is not None


@pytest.mark.asyncio
async def test_oauth_tokens_are_bound_to_issuing_audience(tmp_path):
    provider_a, client = _provider(tmp_path)
    issued = provider_a._issue("test-client", ["video:read"], "test-owner")
    refresh = await provider_a.load_refresh_token(client, issued.refresh_token)
    verifier = ApiKeyVerifier(tmp_path / "keys.json")
    provider_b = NexaOAuthProvider(tmp_path / "oauth.db", verifier, "https://different.example")

    assert await provider_b.load_access_token(issued.access_token) is None
    assert await provider_b.load_refresh_token(client, issued.refresh_token) is None
    with pytest.raises(TokenError) as caught:
        await provider_b.exchange_refresh_token(client, refresh, ["video:read"])
    assert caught.value.error == "invalid_grant"

    # Reading through another provider does not invalidate the credential for its audience.
    assert await provider_a.load_access_token(issued.access_token) is not None
    assert await provider_a.load_refresh_token(client, issued.refresh_token) is not None


@pytest.mark.asyncio
async def test_legacy_token_rows_are_preserved_but_rejected_without_metadata(tmp_path):
    db_path = tmp_path / "oauth.db"
    legacy_access = "legacy-access-token"
    legacy_refresh = "legacy-refresh-token"
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE oauth_tokens(
            hash TEXT PRIMARY KEY, kind TEXT NOT NULL, client_id TEXT NOT NULL,
            scopes TEXT NOT NULL, expires_at INTEGER NOT NULL, subject TEXT NOT NULL)""")
        db.executemany(
            "INSERT INTO oauth_tokens VALUES(?,?,?,?,?,?)",
            [
                (hash_key(legacy_access), "access", "test-client", "video:read", int(time.time()) + 3600,
                 "test-owner"),
                (hash_key(legacy_refresh), "refresh", "test-client", "video:read", int(time.time()) + 3600,
                 "test-owner"),
            ],
        )

    provider, client = _provider(tmp_path)

    assert await provider.load_access_token(legacy_access) is None
    assert await provider.load_refresh_token(client, legacy_refresh) is None
    with provider._lock:
        rows = provider._db.execute(
            "SELECT kind, family_id, resource FROM oauth_tokens ORDER BY kind"
        ).fetchall()
    assert rows == [("access", None, None), ("refresh", None, None)]


def test_legacy_schema_migration_is_safe_when_processes_start_together(tmp_path):
    db_path = tmp_path / "oauth.db"
    keys_path = tmp_path / "keys.json"
    keys_path.write_text(json.dumps({"keys": []}))
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE oauth_tokens(
            hash TEXT PRIMARY KEY, kind TEXT NOT NULL, client_id TEXT NOT NULL,
            scopes TEXT NOT NULL, expires_at INTEGER NOT NULL, subject TEXT NOT NULL)""")

    def open_provider():
        return NexaOAuthProvider(db_path, ApiKeyVerifier(keys_path), "http://localhost")

    with ThreadPoolExecutor(max_workers=2) as pool:
        providers = list(pool.map(lambda _: open_provider(), range(2)))

    try:
        for provider in providers:
            with provider._lock:
                columns = {row[1] for row in provider._db.execute("PRAGMA table_info(oauth_tokens)")}
            assert {"family_id", "resource"} <= columns
    finally:
        for provider in providers:
            provider._db.close()


@pytest.mark.asyncio
async def test_token_resource_is_bound_to_this_mcp(tmp_path):
    provider, client = _provider(tmp_path)
    direct = await provider.load_access_token("test-key")
    assert direct.resource == "http://localhost/mcp"
    _, params, _ = provider._pending_entry("pending")
    params.resource = "https://another.example/mcp"
    with pytest.raises(AuthorizeError) as caught:
        await provider.authorize(client, params)
    assert caught.value.error == "invalid_request"

    verifier = SimpleNamespace(verify_token=provider.load_access_token)
    middleware = BearerAuthBackend(verifier, resource_server_url=AnyHttpUrl("http://localhost/mcp"))
    request = Request({"type": "http", "headers": [(b"authorization", b"Bearer test-key")]})
    credentials, user = await middleware.authenticate(request)
    assert "video:read" in credentials.scopes
    assert user.access_token.subject == "test-owner"
    wrong_resource = BearerAuthBackend(verifier, resource_server_url=AnyHttpUrl("https://another.example/mcp"))
    assert await wrong_resource.authenticate(request) is None
