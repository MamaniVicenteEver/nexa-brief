"""Run subscription CLI jobs on the trusted host, over a private Unix socket."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Callable
import fcntl
import json
import logging
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile

from pydantic import ValidationError

from src.core.ports.agent_port import AgentScope, AgentUnavailableError
from .execution import EFFORTS, IMAGE_DESIGNS, MAX_FRAME, RPC_TIMEOUT, EditorialTask, ExecutorRejected, frame, peer_uid
from .executor_queue import ExecutorQueue

log = logging.getLogger(__name__)
_ID = re.compile(r"[0-9a-f]{64}", re.ASCII)


class HostExecutor:
    def __init__(self, *, socket_path: Path, state_dir: Path, peer_uids: set[int], profile: str,
                 models: dict[str, list[str]], get_runner: Callable, timeout: int = 900):
        self.socket_path = socket_path
        self.state_dir = state_dir
        self.peer_uids = peer_uids | {os.getuid()}
        self.profile = profile
        self.models = models
        self.get_runner = get_runner
        self.timeout = timeout
        self.wake = asyncio.Event()
        self.shutting_down = False
        self.active: tuple[str, asyncio.Task] | None = None

    def _runner(self, provider: str):
        runner = self.get_runner(provider)
        if not runner.available():
            raise AgentUnavailableError("The host runner is unavailable.")
        return runner

    def _capabilities(self) -> dict:
        agents = []
        images = False
        for provider, efforts in EFFORTS.items():
            models = self.models[provider]
            reason = None if models else "model_not_configured"
            if models:
                try:
                    runner = self._runner(provider)
                    if provider == "codex":
                        images = getattr(runner, "supports_images", False)
                except AgentUnavailableError:
                    reason = "isolation_unavailable"
            agents.append({"provider": provider, "models": models, "reasoning_efforts": list(efforts),
                           "available": reason is None, "reason": reason})
        return {"profile": self.profile, "agents": agents,
                "image_generation": {"available": images, "designs": list(IMAGE_DESIGNS) if images else []}}

    async def _dispatch(self, request: dict) -> dict:
        op = request.get("op")
        if request.get("profile") != self.profile:
            raise ExecutorRejected("profile_forbidden")
        if op == "capabilities":
            return {**await asyncio.to_thread(self._capabilities), "queue": self.queue.counts()}
        if op == "enqueue":
            task = EditorialTask.model_validate(request.get("task"))
            if task.profile != self.profile:
                raise ExecutorRejected("profile_forbidden")
            if task.model not in self.models[task.provider] or (
                    task.effort is not None and task.effort not in EFFORTS[task.provider]):
                raise ExecutorRejected("model_not_allowed")
            if task.kind == "image":
                if task.provider != "codex":
                    raise ExecutorRejected("image_provider_not_allowed")
                try:
                    runner = await asyncio.to_thread(self._runner, task.provider)
                except AgentUnavailableError:
                    raise ExecutorRejected("isolation_unavailable") from None
                if not getattr(runner, "supports_images", False):
                    raise ExecutorRejected("image_generation_unavailable")
            result = self.queue.enqueue(task)
            self.wake.set()
            return result
        task_id = request.get("task_id")
        if not isinstance(task_id, str) or not _ID.fullmatch(task_id):
            raise ExecutorRejected("invalid_task_id")
        if op == "status":
            result = self.queue.get(task_id)
        elif op == "cancel":
            result = self.queue.cancel(task_id)
            if self.active and self.active[0] == task_id and result and result["state"] == "cancelled":
                self.active[1].cancel()
        else:
            raise ExecutorRejected("unsupported_operation")
        if result is None:
            raise ExecutorRejected("task_not_found")
        return result

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            if peer_uid(writer.get_extra_info("socket")) not in self.peer_uids:
                return
            try:
                request = json.loads(await asyncio.wait_for(reader.readline(), timeout=RPC_TIMEOUT))
                if not isinstance(request, dict):
                    raise ValueError("Invalid request")
                data = await self._dispatch(request)
                response = {"ok": True, "data": data}
            except ExecutorRejected as exc:
                response = {"ok": False, "error": exc.code}
            except (ValidationError, ValueError, RecursionError, asyncio.TimeoutError):
                response = {"ok": False, "error": "invalid_request"}
            except Exception:
                log.exception("Editorial executor request failed")
                response = {"ok": False, "error": "executor_error"}
            output = frame(response)
            writer.write(output if len(output) <= MAX_FRAME else frame({"ok": False, "error": "result_too_large"}))
            await asyncio.wait_for(writer.drain(), timeout=RPC_TIMEOUT)
        except (OSError, asyncio.TimeoutError):
            pass
        finally:
            writer.close()

    async def _execute(self, task: EditorialTask, attempt: int):
        try:
            runner = await asyncio.to_thread(self._runner, task.provider)
            logs = self.state_dir / "logs" / task.task_id
            logs.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="task-", dir=self.state_dir / "work") as directory:
                if task.kind == "image":
                    method = runner.generate_image
                elif task.kind == "research" and task.provider == "codex":
                    method = getattr(runner, "research", runner.run)
                else:
                    method = runner.run
                result = await method(task.prompt, cwd=Path(directory), log_path=logs / f"attempt-{attempt}.jsonl",
                                      timeout_seconds=self.timeout, scope=AgentScope(writable_dir=".", read_only=True,
                                                                                   model=task.model, reasoning_effort=task.effort))
            if result.ok and len(result.last_message) <= 450_000 and len(frame({"result": result.last_message})) < MAX_FRAME - 1024:
                self.queue.finish(task.task_id, result=result.last_message)
            elif result.ok:
                self.queue.finish(task.task_id, error="result_too_large")
            else:
                message = result.last_message.casefold()
                if result.timed_out:
                    code = "provider_timeout"
                elif (any(value in message for value in ("not logged in", "login required", "unauthorized", "401"))
                      or ("expired" in message and ("oauth" in message or "token" in message))):
                    code = "login_required"
                elif any(value in message for value in ("rate limit", "usage limit", "quota", "429")):
                    code = "quota_limited"
                elif "model_not_found" in message or "not supported when using codex" in message:
                    code = "model_not_allowed"
                else:
                    code = "provider_failed"
                self.queue.finish(task.task_id, error=code)
        except AgentUnavailableError:
            self.queue.finish(task.task_id, error="isolation_unavailable")
        except Exception:
            log.exception("Editorial task failed: %s", task.task_id)
            self.queue.finish(task.task_id, error="executor_error")

    async def _work(self):
        while True:
            self.wake.clear()
            item = self.queue.claim()
            if item is None:
                await self.wake.wait()
                continue
            task, attempt = item
            active = asyncio.create_task(self._execute(task, attempt))
            self.active = (task.task_id, active)
            try:
                await active
            except asyncio.CancelledError:
                row = self.queue.get(task.task_id)
                if self.shutting_down or row["state"] != "cancelled":
                    raise
            finally:
                self.active = None

    def _set_access(self, path: Path, mode: int, access: str):
        peers = self.peer_uids - {os.getuid()}
        if not peers:
            path.chmod(mode)
            return
        owner = "rwx" if mode & stat.S_IXUSR else "rw-"
        grants = ",".join([f"u::{owner}", *(f"u:{uid}:{access}" for uid in sorted(peers)), "g::---", "o::---"])
        subprocess.run(["/usr/bin/setfacl", "--set", grants, str(path)], check=True, timeout=5)

    async def run(self, stopping: asyncio.Event):
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        mode = self.state_dir.lstat()
        if mode.st_uid != os.getuid() or not stat.S_ISDIR(mode.st_mode) or mode.st_mode & 0o077:
            raise ValueError("The executor state directory must be owned and private.")
        (self.state_dir / "work").mkdir(mode=0o700, exist_ok=True)
        with (self.state_dir / "executor.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.queue = ExecutorQueue(self.state_dir / "jobs.sqlite3")
            try:
                self.queue.recover()
                await self._serve(stopping)
            finally:
                self.queue.close()

    async def _serve(self, stopping: asyncio.Event):
        directory = self.socket_path.parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = directory.lstat()
        if info.st_uid != os.getuid() or not stat.S_ISDIR(info.st_mode):
            raise ValueError("The socket directory must be owned by the executor.")
        self._set_access(directory, 0o700, "--x")
        if self.socket_path.exists() or self.socket_path.is_symlink():
            info = self.socket_path.lstat()
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError("The socket path is occupied.")
            self.socket_path.unlink()
        server = await asyncio.start_unix_server(self._handle, path=str(self.socket_path), limit=MAX_FRAME, start_serving=False)
        try:
            self._set_access(self.socket_path, 0o600, "rw-")
            await server.start_serving()
            worker = asyncio.create_task(self._work())
            stop = asyncio.create_task(stopping.wait())
            try:
                await asyncio.wait((worker, stop), return_when=asyncio.FIRST_COMPLETED)
                if worker.done():
                    worker.result()
            finally:
                self.shutting_down = True
                stop.cancel()
                worker.cancel()
                await asyncio.gather(stop, worker, return_exceptions=True)
        finally:
            server.close()
            await server.wait_closed()
            self.socket_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--state-dir", required=True, type=Path)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--peer-uid", action="append", type=int, default=[])
    parser.add_argument("--claude-model", action="append", default=[])
    parser.add_argument("--codex-model", action="append", default=[])
    parser.add_argument("--codex-native", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    # Read only the service's runtime configuration in the host process.
    os.environ["NEXA_SCHEDULE_EXECUTOR_HOST"] = "1"
    from src.adapters.agent.factory import get_agent
    from src.config.settings import settings

    settings.storage_profile_dir = args.state_dir.resolve()
    settings.storage_layout_version = 3
    settings.schedule_editorial_enabled = True
    codex = None
    if args.codex_native is not None:
        from .codex_subscription import ScheduleCodexRunner

        args.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        codex = ScheduleCodexRunner(args.codex_native, args.state_dir)
        if not codex.verify():
            log.warning("The native Codex isolation check failed; Claude remains available")
        elif not codex.prepare_image_catalog(args.codex_model):
            log.warning("No validated image models are available in the local Codex catalog")

    def runner(provider: str):
        return codex if provider == "codex" and codex is not None else get_agent(provider)

    executor = HostExecutor(socket_path=args.socket, state_dir=args.state_dir,
        peer_uids=set(args.peer_uid), profile=args.profile, get_runner=runner,
        models={"claude": args.claude_model, "codex": args.codex_model}, timeout=settings.schedule_editorial_timeout_seconds)

    async def run():
        stopping = asyncio.Event()
        for signum in (signal.SIGINT, signal.SIGTERM):
            asyncio.get_running_loop().add_signal_handler(signum, stopping.set)
        await executor.run(stopping)

    asyncio.run(run())


if __name__ == "__main__":
    main()
