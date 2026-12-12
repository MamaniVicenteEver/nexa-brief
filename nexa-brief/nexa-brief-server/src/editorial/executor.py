"""Client of the existing isolated subscription executor."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from src.adapters.agent.factory import get_agent
from src.config.profile_layout import layout_for_settings
from src.config.settings import BASE_DIR, settings
from src.core.ports.agent_port import AgentIsolationUnavailableError
from src.schedule.execution import EFFORTS, ExecutorRejected, ExecutorUnavailable, executor_call

_model = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}$")
_DEVELOPMENT_SOCKET = BASE_DIR / "src" / ".editorial" / "socket"


def executor_path() -> Path | None:
    if settings.schedule_executor_socket is not None:
        return settings.schedule_executor_socket
    if _DEVELOPMENT_SOCKET.parent.is_dir():
        return _DEVELOPMENT_SOCKET
    return None


async def _remote(path: Path, operation: str, **fields) -> dict:
    return await executor_call(path, settings.schedule_executor_uid, operation,
                               profile=settings.storage_profile_id, **fields)


def _models(provider: str) -> list[str]:
    configured = {
        "codex": settings.schedule_editorial_models_codex,
        "claude": settings.schedule_editorial_models_claude,
    }.get(provider, "")
    return list(dict.fromkeys(model for item in configured.split(",") if _model.fullmatch(model := item.strip())))


def _verified_runner(provider: str):
    if layout_for_settings(settings).schema_version < 2:
        raise AgentIsolationUnavailableError("Schedule CLI preparation requires an isolated storage profile.")
    runner = get_agent(provider)
    if not runner.available():
        raise AgentIsolationUnavailableError(f"The isolated {provider} CLI is unavailable on this host.")
    return runner


def _capability(provider: str) -> dict:
    models = _models(provider)
    reason = "The isolated CLI or its models are not enabled for Schedule."
    if settings.schedule_editorial_enabled and models:
        try:
            _verified_runner(provider)
        except AgentIsolationUnavailableError:
            reason = "The isolated CLI has not been verified on the Schedule worker."
        else:
            reason = None
    return {"provider": provider, "models": models, "reasoning_efforts": list(EFFORTS[provider]),
            "available": reason is None, "reason": reason}


async def editorial_capabilities(*, authorized: bool = True) -> dict:
    path = executor_path()
    if path and authorized:
        try:
            capabilities = await _remote(path, "capabilities")
        except (ExecutorUnavailable, ExecutorRejected):
            capabilities = {"agents": _unavailable_agents("executor_unavailable")}
    elif path:
        capabilities = {"agents": _unavailable_agents("operator_required")}
    else:
        capabilities = {"agents": await asyncio.to_thread(lambda: [_capability(provider) for provider in EFFORTS])}
    images = capabilities.get("image_generation") or {
        "available": False, "designs": [], "reason": "La generación de imágenes requiere el ejecutor local de Codex.",
    }
    return {**capabilities, "image_generation": images}


def _unavailable_agents(reason: str) -> list[dict]:
    return [{"provider": name, "models": [], "reasoning_efforts": list(efforts), "available": False, "reason": reason}
            for name, efforts in EFFORTS.items()]
