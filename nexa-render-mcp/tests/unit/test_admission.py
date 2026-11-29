"""Quota admission is shared across v1 and v2 gateway workers."""
import asyncio
import sqlite3
import time
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP

from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.tools import admission, production, v2


@pytest.mark.asyncio
async def test_simultaneous_v1_and_v2_creation_cannot_bypass_daily_quota(tmp_path):
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def backend_request(method, path, body=None, *, idempotency_key=None):
        if path == "/capabilities":
            return {"idempotent_creation": 1}
        calls.append((method, path))
        entered.set()
        await release.wait()
        return {"job_id": "backend-job", "estado": "needs_input"}

    backend = SimpleNamespace(json=backend_request)
    first_store = Store(tmp_path / "mcp.db")
    second_store = Store(tmp_path / "mcp.db")
    category = first_store.alias_for("category", "node_atlas", "cat")
    design = first_store.alias_for("design", "node_atlas/example", "tpl")

    def context(store):
        return SimpleNamespace(
            user=lambda _scope: "same-owner", store=store, backend=backend,
            settings=SimpleNamespace(daily_video_limit=1, concurrent_job_limit=0),
            count_jobs_last_day=lambda owner: store.created_since(owner, time.time() - 86400),
        )

    mcp = FastMCP("test")
    production.register(mcp, context(first_store))
    v2.register(mcp, context(second_store))
    first = asyncio.create_task(mcp.call_tool("crear_video", {
        "categoria_id": category, "diseno_id": design, "tema": "Tema válido de prueba",
    }))
    await asyncio.wait_for(entered.wait(), 2)
    second = asyncio.create_task(mcp.call_tool("v2_create_video", {
        "category_id": category, "design_id": design, "topic": "Another valid topic",
    }))
    await asyncio.sleep(0.15)
    assert calls == [("POST", "/jobs")]
    release.set()
    results = await asyncio.wait_for(asyncio.gather(first, second, return_exceptions=True), 3)
    assert len(calls) == 1
    assert first_store.created_since("same-owner", time.time() - 86400) == 1
    assert any("ERR_QUOTA" in str(result) for result in results)


@pytest.mark.asyncio
async def test_cancelled_admission_releases_the_lock(tmp_path):
    first = Store(tmp_path / "mcp.db")
    second = Store(tmp_path / "mcp.db")
    entered = asyncio.Event()

    async def create():
        async with first.admission("owner"):
            entered.set()
            await asyncio.Event().wait()

    running = asyncio.create_task(create())
    await asyncio.wait_for(entered.wait(), 2)
    running.cancel()
    with pytest.raises(asyncio.CancelledError):
        await running
    async with asyncio.timeout(2):
        async with second.admission("owner"):
            pass


@pytest.mark.asyncio
async def test_lost_response_reuses_pending_key_after_store_reopens(tmp_path):
    path = tmp_path / "mcp.db"
    keys = []

    async def backend(_method, _path, _body=None, *, idempotency_key=None):
        if _path == "/capabilities":
            return {"idempotent_creation": 1}
        keys.append(idempotency_key)
        if len(keys) == 1:
            raise ApiError("ERR_UNAVAILABLE")
        return {"job_id": "existing-backend-job", "estado": "needs_input"}

    def context(store):
        return SimpleNamespace(store=store, backend=SimpleNamespace(json=backend),
                               settings=SimpleNamespace(daily_video_limit=1, concurrent_job_limit=0),
                               count_jobs_last_day=lambda owner: store.created_since(owner, time.time() - 86400))

    first = Store(path)
    with pytest.raises(ApiError):
        await admission.create_owned_job(context(first), "owner", {"tema": "example"})
    assert first.pending_count("owner") == 1
    first._db.close()

    reopened = Store(path)
    job_id, _ = await admission.create_owned_job(context(reopened), "owner", {"tema": "example"})
    assert keys[0] == keys[1]
    assert reopened.pending_count("owner") == 0
    assert reopened.job(job_id, "owner")["production_id"] == "existing-backend-job"
    assert reopened.created_since("owner", 0) == 1


@pytest.mark.asyncio
async def test_creation_fails_closed_when_backend_lacks_idempotency(tmp_path):
    store = Store(tmp_path / "mcp.db")
    calls = []

    async def backend(method, path, *args, **kwargs):
        calls.append((method, path))
        return {}

    ctx = SimpleNamespace(store=store, backend=SimpleNamespace(json=backend),
                          settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0))
    with pytest.raises(ApiError) as exc:
        await admission.create_owned_job(ctx, "owner", {"tema": "example"})
    assert exc.value.code == "ERR_UNAVAILABLE"
    assert calls == [("GET", "/capabilities")]
    assert store.pending_count("owner") == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(("status", "expected_pending"), [("not_found", 0), ("incomplete", 1), ("ready", 1)])
async def test_rejected_creation_only_clears_pending_when_backend_confirms_absence(tmp_path, status, expected_pending):
    store = Store(tmp_path / "mcp.db")

    async def backend(method, path, body=None, *, idempotency_key=None):
        if path == "/capabilities":
            return {"idempotent_creation": 1}
        if path == "/creation-status":
            return {"state": status}
        raise ApiError("ERR_INVALID_INPUT")

    ctx = SimpleNamespace(store=store, backend=SimpleNamespace(json=backend),
                          settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0))
    with pytest.raises(ApiError):
        await admission.create_owned_job(ctx, "owner", {"tema": "example"})
    assert store.pending_count("owner") == expected_pending


@pytest.mark.asyncio
async def test_rejection_after_uncertain_attempt_never_clears_pending(tmp_path):
    store = Store(tmp_path / "mcp.db")
    calls = []

    async def backend(method, path, body=None, *, idempotency_key=None):
        calls.append(path)
        if path == "/capabilities":
            return {"idempotent_creation": 1}
        if path == "/creation-status":
            pytest.fail("A later rejection cannot prove the first attempt was not in flight")
        raise ApiError("ERR_UNAVAILABLE" if calls.count("/jobs") == 1 else "ERR_INVALID_INPUT")

    ctx = SimpleNamespace(store=store, backend=SimpleNamespace(json=backend),
                          settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0))
    for _ in range(2):
        with pytest.raises(ApiError):
            await admission.create_owned_job(ctx, "owner", {"tema": "example"})
    assert store.pending_count("owner") == 1
    assert "/creation-status" not in calls


def test_pending_creation_schema_upgrade_treats_existing_attempt_as_uncertain(tmp_path):
    path = tmp_path / "mcp.db"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE pending_creations(owner TEXT NOT NULL, request_hash TEXT NOT NULL, "
                       "request_key TEXT NOT NULL UNIQUE, created_at REAL NOT NULL, PRIMARY KEY(owner,request_hash))")
    connection.execute("INSERT INTO pending_creations VALUES(?,?,?,?)", ("owner", "hash", "a" * 48, 1.0))
    connection.commit()
    connection.close()

    store = Store(path)
    assert store.mark_creation_attempt("owner", "hash", "a" * 48) == 2
