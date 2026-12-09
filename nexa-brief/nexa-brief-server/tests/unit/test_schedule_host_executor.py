import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
from types import SimpleNamespace

import pytest
from PIL import Image

from src.schedule.codex_subscription import ScheduleCodexRunner
from src.schedule.execution import EditorialTask, ExecutorRejected, executor_call
from src.schedule.executor_queue import ExecutorQueue
from src.schedule.host_executor import HostExecutor


def task(number: int, actor: str = "operator") -> EditorialTask:
    return EditorialTask(task_id=hashlib.sha256(str(number).encode()).hexdigest(), profile="test-profile",
                         actor=actor, provider="claude", model="sonnet", prompt=f"Prepare stage {number}")


async def wait_for(predicate, timeout=8):
    async def until():
        while not await predicate():
            await asyncio.sleep(0.015)
    await asyncio.wait_for(until(), timeout=timeout)


def test_codex_artifacts_are_bound_to_the_reported_thread(tmp_path):
    runner = ScheduleCodexRunner(tmp_path / "binary", tmp_path)
    runner.codex_home = tmp_path / "codex"
    thread = "synthetic-thread-001"
    folder = runner.codex_home / "generated_images" / thread
    folder.mkdir(parents=True)
    image = folder / "generated.png"
    Image.new("RGB", (640, 512), "#225577").save(image)
    assert base64.b64decode(runner._artifact(thread)).startswith(b"\xff\xd8\xff")
    output = tmp_path / "other.png"
    image.replace(output)
    image.symlink_to(output)
    with pytest.raises(OSError):
        runner._artifact(thread)


def test_image_model_limits_code_mode_and_local_file_tools(tmp_path, monkeypatch):
    runner = ScheduleCodexRunner(tmp_path / "binary", tmp_path)
    upstream_model = {"slug": "terra", "tool_mode": "code_mode_only", "shell_type": "unified_exec",
                      "apply_patch_tool_type": "freeform", "description": "Original description"}
    official_catalog = {"models": [upstream_model, {"slug": "sol"}]}
    monkeypatch.setattr("src.schedule.codex_subscription.subprocess.check_output",
                        lambda *args, **kwargs: json.dumps(official_catalog).encode())
    monkeypatch.setattr(runner, "available", lambda: True)
    assert runner.prepare_image_catalog(["terra"]) == {"terra"}
    catalog = runner._direct_image_catalog("terra", tmp_path)
    assert json.loads(catalog.read_text()) == {
        "models": [{**upstream_model, "tool_mode": "direct", "shell_type": "disabled", "apply_patch_tool_type": None}],
    }
    restarted = ScheduleCodexRunner(tmp_path / "binary", tmp_path)
    monkeypatch.setattr(restarted, "available", lambda: True)

    def unavailable_catalog(*args, **kwargs):
        raise OSError("Offline")

    monkeypatch.setattr("src.schedule.codex_subscription.subprocess.check_output", unavailable_catalog)
    assert restarted.prepare_image_catalog(["terra"]) == {"terra"}


async def test_images_share_the_queue_and_keep_their_result_after_restart(tmp_path):
    rendered = []

    async def generate_image(prompt, **kwargs):
        rendered.append(prompt)
        return SimpleNamespace(ok=True, last_message="durable-image")

    path = tmp_path / "worker" / "socket"
    runner = SimpleNamespace(available=lambda: True, supports_images=True, generate_image=generate_image)
    durable = tmp_path / "durable"
    executor = HostExecutor(socket_path=path, state_dir=durable, peer_uids=set(), profile="test-profile",
                            models={"codex": ["terra"], "claude": ["sonnet"]}, get_runner=lambda _: runner)
    image = task(20).model_copy(update={"provider": "codex", "model": "terra", "kind": "image"})
    stop = asyncio.Event()
    service = asyncio.create_task(executor.run(stop))

    async def call(op, **data):
        return await executor_call(path, os.getuid(), op, profile="test-profile", **data)

    async def ready():
        return path.exists()

    async def finished():
        return (await call("status", task_id=image.task_id))["state"] == "succeeded"

    try:
        await wait_for(ready)
        assert (await call("capabilities"))["image_generation"]["available"]
        with pytest.raises(ExecutorRejected, match="image_provider_not_allowed"):
            await call("enqueue", task=task(21).model_copy(update={"kind": "image"}).model_dump())
        await call("enqueue", task=image.model_dump())
        await wait_for(finished)
    finally:
        stop.set()
        await service
    reopened = ExecutorQueue(durable / "jobs.sqlite3")
    try:
        assert reopened.enqueue(image)["result"] == "durable-image"
        assert reopened.claim() is None
        assert rendered == [image.prompt]
    finally:
        reopened.close()


async def test_socket_queue_for_ten_concurrent_actors(tmp_path):
    started, finished = [], []
    current = 0

    async def run(prompt, **kwargs):
        nonlocal current
        current += 1
        assert current == 1
        started.append(prompt)
        await asyncio.sleep(0.012)
        finished.append(prompt)
        current -= 1
        return SimpleNamespace(ok=True, last_message=json.dumps({"payload": {"prompt": prompt}}))

    runner = SimpleNamespace(available=lambda: True, run=run)
    path = tmp_path / "socket-dir" / "worker.sock"
    executor = HostExecutor(socket_path=path, state_dir=tmp_path / "durable", peer_uids=set(),
        profile="test-profile", models={"codex": [], "claude": ["sonnet"]}, get_runner=lambda provider: runner)
    stop = asyncio.Event()
    service = asyncio.create_task(executor.run(stop))

    async def call(op, **data):
        return await executor_call(path, os.getuid(), op, profile="test-profile", **data)

    async def ready():
        return path.exists()

    async def submit(entry):
        return await call("enqueue", task=entry.model_dump())

    async def all_done():
        return (await call("capabilities"))["queue"].get("succeeded") == 50

    try:
        await wait_for(ready)
        items = [task(number, f"user-{number % 10}") for number in range(50)]
        submitted = await asyncio.gather(*(submit(entry) for entry in items))
        repeated = await asyncio.gather(*(submit(entry) for entry in items))
        assert {row["task_id"] for row in submitted} == {row["task_id"] for row in repeated}
        with pytest.raises(ExecutorRejected, match="task_id_conflict"):
            await submit(items[0].model_copy(update={"prompt": "Different prompt"}))
        with pytest.raises(ExecutorRejected, match="model_not_allowed"):
            await submit(task(100).model_copy(update={"model": "unknown"}))
        with pytest.raises(ExecutorRejected, match="profile_forbidden"):
            await executor_call(path, os.getuid(), "capabilities", profile="another-profile")
        await wait_for(all_done)
        assert len(started) == len(finished) == len(set(started)) == 50
        assert (await call("status", task_id=items[0].task_id))["attempts"] == 1
    finally:
        stop.set()
        await service


async def test_wal_preserves_result_and_unclaimed_tasks_after_sigkill(tmp_path):
    db = tmp_path / "jobs.sqlite3"
    entries = [task(number, f"user-{number % 10}") for number in range(25)]
    queue = ExecutorQueue(db)
    for entry in entries:
        queue.enqueue(entry)
    completed, _ = queue.claim()
    queue.finish(completed.task_id, result="durable result")
    queue.close()

    child = await asyncio.create_subprocess_exec(sys.executable, "-c", "\n".join([
        "import sys, time", "from pathlib import Path",
        "from src.schedule.executor_queue import ExecutorQueue",
        "queue = ExecutorQueue(Path(sys.argv[1]))", "matched, attempts = queue.claim()",
        "print(matched.task_id, flush=True)", "time.sleep(30)",
    ]), str(db), cwd=Path(__file__).resolve().parents[2], stdout=asyncio.subprocess.PIPE)
    try:
        in_flight = (await asyncio.wait_for(child.stdout.readline(), 8)).decode().strip()
        assert in_flight == entries[1].task_id
    finally:
        if child.returncode is None:
            child.send_signal(signal.SIGKILL)
        await child.wait()
    assert child.returncode == -signal.SIGKILL

    queue = ExecutorQueue(db)
    try:
        assert queue.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert queue.get(entries[0].task_id)["result"] == "durable result"
        assert queue.get(in_flight)["state"] == "running"
        queue.recover()
        assert queue.counts() == {"queued": 24, "succeeded": 1}
        active, attempts = queue.claim()
        assert (active.task_id, attempts) == (in_flight, 2)
        queue.finish(active.task_id, result="recovered")
        assert queue.get(in_flight)["result"] == "recovered"
        assert queue.claim()[0] == entries[2]
    finally:
        queue.close()


def test_cancel_and_limits_survive_restart(tmp_path):
    queue = ExecutorQueue(tmp_path / "jobs.sqlite3")
    try:
        for number in range(12):
            queue.enqueue(task(number))
        with pytest.raises(ExecutorRejected, match="actor_queue_full"):
            queue.enqueue(task(12))
        queue.cancel(task(0).task_id)
        queue.enqueue(task(12))
        item, _ = queue.claim()
        assert item.task_id == task(1).task_id
        queue.cancel(item.task_id)
        queue.finish(item.task_id, result="A late completion")
        queue.recover()
        assert queue.get(item.task_id)["state"] == "cancelled"
        assert queue.get(item.task_id)["result"] is None
    finally:
        queue.close()
