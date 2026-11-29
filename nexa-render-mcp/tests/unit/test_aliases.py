"""Tests for opaque aliases and job state in a temporary SQLite database."""
import multiprocessing
import re
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from nexa_render_mcp.security.validators import alias_ok
from nexa_render_mcp.store import jobs
from nexa_render_mcp.store.jobs import Store


def _create_alias_from_process(path, start_event, ready_queue, result_queue):
    store = Store(Path(path))
    try:
        ready_queue.put("ready")
        if not start_event.wait(timeout=15):
            raise TimeoutError("concurrent alias start was not released")
        result_queue.put(("ok", store.alias_for("design", "shared-real-design", "tpl")))
    except Exception as error:
        result_queue.put(("error", f"{type(error).__name__}: {error}"))
    finally:
        store._db.close()


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "estado" / "mcp.sqlite")


@pytest.fixture
def clock(monkeypatch):
    """Replace time.time in store/jobs.py to control created_at."""
    clock_state = {"t": 100.0}
    monkeypatch.setattr(jobs, "time", SimpleNamespace(time=lambda: clock_state["t"]))
    return clock_state


# Opaque aliases -------------------------------------------------------------

def test_same_real_returns_same_alias(store):
    first = store.alias_for("diseno", "plantilla-real-1", "tpl")
    second = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert first == second


def test_different_reals_get_different_aliases(store):
    a = store.alias_for("diseno", "plantilla-real-1", "tpl")
    b = store.alias_for("diseno", "plantilla-real-2", "tpl")
    assert a != b


def test_alias_for_same_real_is_atomic_across_processes(tmp_path):
    path = tmp_path / "shared" / "mcp.sqlite"
    initial = Store(path)
    initial._db.close()

    worker_count = 8
    context = multiprocessing.get_context("spawn")
    start_event = context.Event()
    ready_queue = context.Queue()
    result_queue = context.Queue()
    processes = [
        context.Process(target=_create_alias_from_process,
                        args=(str(path), start_event, ready_queue, result_queue))
        for _ in range(worker_count)
    ]
    started = []
    writer = None
    try:
        for process in processes:
            process.start()
            started.append(process)
        for _ in processes:
            assert ready_queue.get(timeout=30) == "ready"

        # Hold only SQLite's writer reservation. Legacy SELECTs can all observe
        # the empty table before their INSERTs proceed, while BEGIN IMMEDIATE
        # serializes the new implementation before its SELECT.
        writer = sqlite3.connect(path, timeout=30, isolation_level=None)
        writer.execute("BEGIN IMMEDIATE")
        start_event.set()
        time.sleep(0.5)
        writer.commit()
        results = [result_queue.get(timeout=30) for _ in processes]
    finally:
        start_event.set()
        if writer is not None:
            writer.close()
        for process in started:
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()
                process.join()
        ready_queue.close()
        ready_queue.join_thread()
        result_queue.close()
        result_queue.join_thread()

    assert all(process.exitcode == 0 for process in processes)
    errors = [value for kind, value in results if kind != "ok"]
    assert errors == []
    aliases = [value for kind, value in results]
    assert len(set(aliases)) == 1

    reopened = Store(path)
    try:
        assert reopened.alias_for("design", "shared-real-design", "tpl") == aliases[0]
        row_count = reopened._db.execute(
            "SELECT COUNT(*) FROM aliases WHERE kind=? AND real=?", ("diseno", "shared-real-design")
        ).fetchone()[0]
        assert row_count == 1
    finally:
        reopened._db.close()


def test_alias_has_prefix_and_six_hex_digits(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert re.fullmatch(r"tpl_[0-9a-f]{6}", alias)


@pytest.mark.parametrize(("kind", "prefix"), [("categoria", "cat"), ("diseno", "tpl"), ("personaje", "per")])
def test_alias_matches_security_validator_format(store, kind, prefix):
    alias = store.alias_for(kind, f"real-de-{kind}", prefix)
    assert alias_ok(kind, alias)


def test_real_for_returns_real_id(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert store.real_for("diseno", alias) == "plantilla-real-1"


def test_unknown_alias_returns_none(store):
    assert store.real_for("diseno", "tpl_000000") is None


def test_real_for_checks_kind(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert store.real_for("categoria", alias) is None


def test_english_alias_kind_reads_existing_spanish_sqlite_rows(tmp_path):
    path = tmp_path / "estado" / "mcp.sqlite"
    path.parent.mkdir(parents=True)
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE aliases(kind TEXT NOT NULL, alias TEXT PRIMARY KEY, real TEXT NOT NULL, UNIQUE(kind, real))")
    connection.execute("INSERT INTO aliases(kind, alias, real) VALUES(?,?,?)", ("diseno", "tpl_010203", "design-1"))
    connection.commit()
    connection.close()

    store = Store(path)

    assert store.real_for("design", "tpl_010203") == "design-1"
    assert store.alias_for("design", "design-1", "tpl") == "tpl_010203"


# Jobs -----------------------------------------------------------------------

def test_new_job_id_has_job_prefix_and_ten_hex_digits(store):
    job_id = store.new_job("ana", "prod-1")
    assert re.fullmatch(r"job_[0-9a-f]{10}", job_id)
    assert alias_ok("job", job_id)


def test_job_returns_production_id_to_owner(store):
    job_id = store.new_job("ana", "prod-1")
    job_data = store.job(job_id, "ana")
    assert job_data["production_id"] == "prod-1"
    assert job_data["last_state"] == "queued"


def test_job_from_another_owner_returns_none(store):
    job_id = store.new_job("ana", "prod-1")
    assert store.job(job_id, "bob") is None


def test_missing_job_returns_none(store):
    assert store.job("job_0123456789", "ana") is None


def test_set_state_updates_state(store):
    job_id = store.new_job("ana", "prod-1")
    store.set_state(job_id, "processing")
    assert store.job(job_id, "ana")["last_state"] == "processing"


def test_created_since_counts_only_owner_after_timestamp(store, clock):
    clock["t"] = 100.0
    store.new_job("ana", "prod-1")
    clock["t"] = 200.0
    store.new_job("ana", "prod-2")
    clock["t"] = 300.0
    store.new_job("bob", "prod-3")

    assert store.created_since("ana", 0) == 2
    assert store.created_since("ana", 150) == 1
    assert store.created_since("ana", 200) == 1  # The lower bound is inclusive.
    assert store.created_since("ana", 201) == 0
    assert store.created_since("bob", 0) == 1


def test_active_jobs_include_nonterminal_states(store):
    queued_job = store.new_job("ana", "prod-cola")
    processing_job = store.new_job("ana", "prod-proceso")
    store.set_state(processing_job, "processing")

    assert set(store.active_jobs("ana")) == {(queued_job, "prod-cola"), (processing_job, "prod-proceso")}


@pytest.mark.parametrize("final_state", ["completed", "failed", "needs_review"])
def test_active_jobs_exclude_terminal_states(store, final_state):
    active_job = store.new_job("ana", "prod-activo")
    finished_job = store.new_job("ana", "prod-final")
    store.set_state(finished_job, final_state)

    assert store.active_jobs("ana") == [(active_job, "prod-activo")]


def test_active_jobs_only_return_jobs_for_the_owner(store):
    store.new_job("ana", "prod-ana")
    bob = store.new_job("bob", "prod-bob")

    assert store.active_jobs("bob") == [(bob, "prod-bob")]
