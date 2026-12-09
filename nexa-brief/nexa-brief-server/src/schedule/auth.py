"""Access policy for the web and the authenticated Schedule MCP adapter."""

from __future__ import annotations

import hmac
import re

from fastapi import HTTPException, Request

from src.config.settings import settings
from src.presentation.api.image_post_access import ImageSession, image_session_for_mcp
from src.presentation.api.security import require_internal

SCHEDULE_SCOPES = frozenset({"schedule:read", "schedule:write", "schedule:publish"})
IMAGE_SCHEDULE_SCOPES = frozenset({"schedule:image:read", "schedule:image:publish"})
_ACTOR = re.compile(r"[A-Za-z0-9_.+@:-]{1,200}", re.ASCII)


async def require_schedule(request: Request) -> None:
    token = request.headers.get("X-Nexa-Schedule")
    if token is None:
        require_internal(request.headers.get("X-Nexa-Internal"))
        request.state.schedule_origin = "web"
        actor = request.headers.get("X-Nexa-Schedule-User", "")
        request.state.schedule_actor = actor if _ACTOR.fullmatch(actor) else "web"
        request.state.schedule_editorial_operator = bool(
            settings.nexa_internal_token and _ACTOR.fullmatch(actor) and request.headers.get("X-Nexa-Schedule-Role") == "admin"
        )
        request.state.schedule_scopes = SCHEDULE_SCOPES
        return

    token_file = settings.schedule_mcp_token_file
    profile = settings.schedule_mcp_profile
    if not token_file or not profile or profile != settings.storage_profile_id:
        raise HTTPException(403, "Schedule integration is unavailable for this profile.")
    try:
        with token_file.open("rb") as stream:
            expected = stream.read(4097).strip()
    except OSError as exc:
        raise HTTPException(403, "Schedule integration is unavailable.") from exc
    if not 32 <= len(expected) <= 4096 or not hmac.compare_digest(token.encode("utf-8"), expected):
        raise HTTPException(403, "Schedule service authentication required.")

    actor = request.headers.get("X-Nexa-Schedule-Actor", "")
    scopes = frozenset(request.headers.get("X-Nexa-Schedule-Scopes", "").split())
    actors = {value.strip() for value in settings.schedule_mcp_actors.split(",") if value.strip()}
    if not _ACTOR.fullmatch(actor) or actor not in actors or not scopes <= (SCHEDULE_SCOPES | IMAGE_SCHEDULE_SCOPES):
        raise HTTPException(403, "Schedule access is not authorized.")
    inspection = request.method in {"GET", "HEAD"} or request.url.path.endswith("/preview")
    required = {"schedule:read" if inspection else "schedule:write"}
    if request.url.path == "/api/v1/schedule/image-posts" or request.url.path.startswith("/api/v1/schedule/image-posts/"):
        required.add("schedule:image:read" if inspection else "schedule:image:publish")
    if not (required & scopes):
        raise HTTPException(403, "Schedule action scope is required.")
    request.state.schedule_origin = "mcp"
    request.state.schedule_actor = actor
    request.state.schedule_scopes = scopes
    request.state.schedule_editorial_operator = "schedule:write" in scopes


def require_publication(request: Request) -> None:
    if "schedule:publish" not in getattr(request.state, "schedule_scopes", ()):
        raise HTTPException(403, "Schedule publishing scope is required.")


def require_image_publication(request: Request) -> None:
    if "schedule:image:publish" in getattr(request.state, "schedule_scopes", ()):
        return
    require_publication(request)


def image_identity(request: Request) -> ImageSession:
    if request.state.schedule_origin == "mcp":
        return image_session_for_mcp(request.state.schedule_actor)
    email = request.state.schedule_actor.strip().casefold()
    if "@" not in email:
        raise HTTPException(401, "Se requiere una sesión de usuario válida.")
    return ImageSession(email, "admin" if request.state.schedule_editorial_operator else "editor")


def require_editorial_operator(request: Request) -> None:
    if not request.state.schedule_editorial_operator:
        raise HTTPException(403, "Editorial subscription access requires a Schedule operator.")
