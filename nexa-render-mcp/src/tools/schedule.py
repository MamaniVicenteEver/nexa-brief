"""Schedule tools share the server contract and never perform work in the gateway."""

from __future__ import annotations

import re
from typing import Any
from mcp.server.auth.middleware.auth_context import get_access_token
from ..security.error_mask import ApiError, masked_v2

_READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
_PRIVATE = {
    "video_id",
    "production_id",
    "editorial_production_id",
    "request_hash",
    "actor",
    "schedule_actor",
    "source_id",
    "record_job_id",
    "queue_entry_ids",
    "_design_key",
    "_category_key",
    "profile_path",
    "file_path",
    "thumbnail_url",
}
_SCHEDULE_SCOPES = {
    "schedule:read", "schedule:write", "schedule:publish", "schedule:image:read", "schedule:image:publish",
}


def _public(value, store):
    if isinstance(value, list):
        return [_public(item, store) for item in value]
    if isinstance(value, str) and re.search(
        r"(?:/(?:home|root|Users|tmp|var|app)/|Traceback|File \")", value
    ):
        return "Details unavailable; check the episode in Nexa."
    if not isinstance(value, dict):
        return value
    render_batch = isinstance(value.get("items"), list)
    result = {}
    for key, item in value.items():
        if (
            key in _PRIVATE
            or (key == "batch_id" and not render_batch)
            or (key.endswith("_path") and key != "category_path")
            or key.startswith("_")
        ):
            continue
        if key in {"scheduled_job_id", "reusable_job_id", "job_id"} and isinstance(
            item, str
        ):
            result[key] = store.alias_for("schedule_packaged_job", item, "rec")
        else:
            result[key] = _public(item, store)
    return result


def register(mcp, ctx, backend):
    async def call(scope, method, path, *, body=None, params=None, publication=False):
        actor = ctx.user(scope)
        token = get_access_token()
        if token is None or not token.subject or token.subject != actor:
            raise ApiError("ERR_FORBIDDEN")
        scopes = set(token.scopes) & _SCHEDULE_SCOPES
        if publication and "schedule:publish" not in scopes:
            raise ApiError("ERR_FORBIDDEN")
        result = await backend.json(
            method, path, actor=actor, scopes=scopes, body=body, params=params
        )
        return _public(result, ctx.store)

    from . import operational_status

    async def fetch_status(params):
        return await call("schedule:read", "GET", "/status", params=params)

    operational_status.register(mcp, fetch_status)

    def image_scope(write=False):
        token = get_access_token()
        narrow = "schedule:image:publish" if write else "schedule:image:read"
        if token and narrow in token.scopes:
            return narrow
        return "schedule:write" if write else "schedule:read"

    def request_id(body):
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("request_id"), str)
            or not body["request_id"].strip()
        ):
            raise ApiError("ERR_INVALID_INPUT")
        return body

    def publication(body):
        return bool(
            body.get("publish_at") or body.get("publish_time") or body.get("targets")
        )

    def delivery_alias(delivery):
        real = delivery["delivery_id"]
        return {**delivery, "delivery_id": ctx.store.alias_for("schedule_image_delivery", real, "sdel")}

    def image_publication(publication_id):
        real = ctx.store.real_for("schedule_image_publication", publication_id)
        if real is None:
            raise ApiError("ERR_NOT_FOUND")
        return real

    @mcp.tool(name="schedule_list_image_posts", annotations=_READ)
    @masked_v2
    async def list_image_posts(
        offset: int = 0, limit: int = 24, query: str = "",
        category: str | None = None, state: str | None = None,
        from_at: str | None = None, until_at: str | None = None,
    ) -> dict:
        """List authorized images and carousels, including MCP jobs still in preparation."""
        params = {"offset": offset, "limit": limit, "query": query, "category": category,
                  "state": state, "from": from_at, "to": until_at}
        result = await call(image_scope(), "GET", "/image-posts",
                            params={key: value for key, value in params.items() if value is not None})
        for item in result["items"]:
            item["id"] = ctx.store.alias_for("schedule_image_item", item["id"], "simg")
            if item.get("publication_id"):
                item["publication_id"] = ctx.store.alias_for(
                    "schedule_image_publication", item["publication_id"], "spub"
                )
            item["deliveries"] = [delivery_alias(delivery) for delivery in item["deliveries"]]
            item.pop("post_id", None)
            item.pop("cover_asset_id", None)
        return result

    @mcp.tool(name="schedule_list_image_post_accounts", annotations=_READ)
    @masked_v2
    async def list_image_post_accounts(publication_id: str) -> dict:
        """List authorized accounts and formats for a rendered image publication."""
        scope = image_scope()
        ctx.user(scope)
        real = image_publication(publication_id)
        return await call(scope, "GET", f"/image-posts/{real}/accounts")

    @mcp.tool(name="schedule_image_post", annotations=_WRITE)
    @masked_v2
    async def schedule_image_post(
        publication_id: str, revision: int, request_id: str, targets: list[dict[str, Any]],
    ) -> dict:
        """Queue an approved image post. Each target needs platform, account_alias and
        scheduled_at (ISO 8601 with offset). Reuse the same UUID v4 request_id on retry.
        Dates are interpreted in America/La_Paz unless the target provides timezone.
        """
        scope = image_scope(write=True)
        ctx.user(scope)
        real = image_publication(publication_id)
        result = await call(
            scope, "POST", f"/image-posts/{real}/deliveries",
            publication=scope == "schedule:write",
            body={"revision": revision, "request_id": request_id, "targets": targets},
        )
        return {"deliveries": [delivery_alias(item) for item in result["deliveries"]]}

    @mcp.tool(name="schedule_cancel_image_delivery", annotations=_WRITE)
    @masked_v2
    async def cancel_image_delivery(delivery_id: str) -> dict:
        """Cancel an image delivery that has yet to be sent."""
        scope = image_scope(write=True)
        ctx.user(scope)
        real = ctx.store.real_for("schedule_image_delivery", delivery_id)
        if real is None:
            raise ApiError("ERR_NOT_FOUND")
        result = await call(
            scope, "POST", f"/image-posts/deliveries/{real}/cancel",
            publication=scope == "schedule:write",
        )
        return delivery_alias(result)

    @mcp.tool(name="schedule_list_episodes", annotations=_READ)
    @masked_v2
    async def list_episodes(
        offset: int = 0,
        limit: int = 50,
        query: str | None = None,
        status: str | None = None,
        category: str | None = None,
        from_at: str | None = None,
        until_at: str | None = None,
        undated: bool | None = None,
        actionable: bool | None = None,
    ) -> dict:
        """List episodes in the active profile. Paginate with offset and limit; query filters text."""
        params = {"offset": offset, "limit": limit}
        for key, value in (
            ("query", query),
            ("status", status),
            ("category", category),
            ("from", from_at),
            ("to", until_at),
            ("undated", undated),
            ("actionable", actionable),
        ):
            if value is not None:
                params[key] = value
        return await call("schedule:read", "GET", "/agenda", params=params)

    @mcp.tool(name="schedule_category_counts", annotations=_READ)
    @masked_v2
    async def category_counts() -> dict:
        """Get unpaginated ready-to-record and ready-to-publish totals by category."""
        return await call("schedule:read", "GET", "/category-counts")

    @mcp.tool(name="schedule_get_episode", annotations=_READ)
    @masked_v2
    async def get_episode(episode_id: str) -> dict:
        return await call("schedule:read", "GET", f"/episodes/{episode_id}")

    @mcp.tool(name="schedule_get_capabilities", annotations=_READ)
    @masked_v2
    async def get_capabilities() -> dict:
        return await call("schedule:read", "GET", "/capabilities")

    @mcp.tool(name="schedule_preview_request", annotations=_READ)
    @masked_v2
    async def preview_request(
        idea: str, category_path: str | None = None, design: str | None = None
    ) -> dict:
        return await call(
            "schedule:read",
            "POST",
            "/requests/preview",
            body={"idea": idea, "category_path": category_path, "design": design},
        )

    @mcp.tool(name="schedule_create_episode", annotations=_WRITE)
    @masked_v2
    async def create_episode(request: dict[str, Any]) -> dict:
        """Create an episode from preparation. request needs request_id and preparation with category_path, design and topic; optional prepare_at, record_at, publish_at, timezone, formats, targets, privacy. To record an existing video use schedule_create_recording. Reuse request_id for retries."""
        request_id(request)
        if "video_id" in request or not isinstance(request.get("preparation"), dict):
            raise ApiError("ERR_INVALID_INPUT")
        return await call(
            "schedule:write",
            "POST",
            "/episodes",
            body=request,
            publication=publication(request),
        )

    @mcp.tool(name="schedule_preview_episode_update", annotations=_READ)
    @masked_v2
    async def preview_episode_update(episode_id: str, changes: dict[str, Any]) -> dict:
        return await call(
            "schedule:read", "POST", f"/episodes/{episode_id}/preview", body=changes
        )

    @mcp.tool(name="schedule_update_episode", annotations=_WRITE)
    @masked_v2
    async def update_episode(episode_id: str, changes: dict[str, Any]) -> dict:
        return await call(
            "schedule:write",
            "PATCH",
            f"/episodes/{episode_id}",
            body=changes,
            publication=publication(changes),
        )

    @mcp.tool(name="schedule_episode_action", annotations=_WRITE)
    @masked_v2
    async def episode_action(
        episode_id: str, action: str, expected_version: int | None = None
    ) -> dict:
        body = {"action": action}
        if expected_version is not None:
            body["expected_version"] = expected_version
        return await call(
            "schedule:write", "POST", f"/episodes/{episode_id}/actions", body=body
        )

    @mcp.tool(name="schedule_list_render_candidates", annotations=_READ)
    @masked_v2
    async def list_render_candidates(
        offset: int = 0,
        limit: int = 50,
        query: str | None = None,
        category: str | None = None,
        include_blocked: bool = False,
        ready_only: bool = False,
    ) -> dict:
        params = {"offset": offset, "limit": limit, "include_blocked": include_blocked, "ready_only": ready_only}
        if query is not None:
            params["query"] = query
        if category is not None:
            params["category"] = category
        return await call("schedule:read", "GET", "/render-candidates", params=params)

    @mcp.tool(name="schedule_preview_recording", annotations=_READ)
    @masked_v2
    async def preview_recording(request: dict[str, Any]) -> dict:
        """Preview candidate_ids, record_at, timezone and formats without dispatching."""
        return await call(
            "schedule:read", "POST", "/render-batches/preview", body=request
        )

    @mcp.tool(name="schedule_create_recording", annotations=_WRITE)
    @masked_v2
    async def create_recording(request: dict[str, Any]) -> dict:
        """Plan recording with request_id, candidate_ids, record_at, timezone and formats.

        For a compatible 9:16 VPS render, select overnight=true and schedule at
        23:00–05:00 local time. Late jobs may use free slots until 06:00 by
        default. Pass recovery_until as HH:MM to choose another cutoff, or
        null to wait until the following night after 05:00.
        """
        return await call(
            "schedule:write", "POST", "/render-batches", body=request_id(request)
        )

    @mcp.tool(name="schedule_get_recording", annotations=_READ)
    @masked_v2
    async def get_recording(batch_id: str) -> dict:
        return await call("schedule:read", "GET", f"/render-batches/{batch_id}")

    def publication_request(request):
        body = dict(request)
        if "job_id" in body:
            job = ctx.store.real_for("schedule_packaged_job", body["job_id"])
            if not job:
                raise ApiError("ERR_NOT_FOUND")
            body["job_id"] = job
        return body

    @mcp.tool(name="schedule_list_publication_candidates", annotations=_READ)
    @masked_v2
    async def list_publication_candidates(
        offset: int = 0,
        limit: int = 50,
        query: str | None = None,
        category: str | None = None,
        include_blocked: bool = False,
        pending_only: bool = False,
    ) -> dict:
        """Discover finished packaged renders. Use pending_only to match the category counters."""
        params = {"offset": offset, "limit": limit, "include_blocked": include_blocked, "pending_only": pending_only}
        if query is not None:
            params["query"] = query
        if category is not None:
            params["category"] = category
        return await call(
            "schedule:read", "GET", "/publication-candidates", params=params
        )

    @mcp.tool(name="schedule_preview_publication", annotations=_READ)
    @masked_v2
    async def preview_publication(request: dict[str, Any]) -> dict:
        """Preview job_id, publish_at, timezone, targets, privacy and grace_minutes."""
        return await call(
            "schedule:read",
            "POST",
            "/publications/preview",
            body=publication_request(request),
        )

    @mcp.tool(name="schedule_create_publication", annotations=_WRITE)
    @masked_v2
    async def create_publication(request: dict[str, Any]) -> dict:
        """Schedule delivery with request_id, job_id, publish_at, timezone, targets and privacy."""
        return await call(
            "schedule:write",
            "POST",
            "/publications",
            body=publication_request(request_id(request)),
            publication=True,
        )

    def language_request(request):
        body = publication_request(request)
        if not isinstance(body.get("deliveries"), list):
            raise ApiError("ERR_INVALID_INPUT")
        body["deliveries"] = [publication_request(row) for row in body["deliveries"]]
        return body

    @mcp.tool(name="schedule_get_language_recordings", annotations=_READ)
    @masked_v2
    async def language_recordings(job_id: str) -> dict:
        """List recordings by locale and assigned accounts for a recording alias from schedule_list_publication_candidates."""
        real = publication_request({"job_id": job_id})["job_id"]
        return await call("schedule:read", "GET", f"/language-publications/{real}")

    @mcp.tool(name="schedule_preview_languages", annotations=_READ)
    @masked_v2
    async def preview_languages(request: dict[str, Any]) -> list:
        """Preview a job_id and deliveries. Each delivery uses a recording alias job_id, platform, target_id, format, first and privacy. Optional split, count, target_seconds, timezone, interval_minutes and overrides apply per account."""
        return await call("schedule:read", "POST", "/language-publications/preview", body=language_request(request))

    @mcp.tool(name="schedule_prepare_languages", annotations=_WRITE)
    @masked_v2
    async def prepare_languages(request: dict[str, Any]) -> list:
        """Prepare files for the reviewed calendar. Use schedule_get_video_parts on each returned draft id to check readiness."""
        return await call("schedule:write", "POST", "/language-publications/prepare", body=language_request(request))

    @mcp.tool(name="schedule_publish_languages", annotations=_WRITE)
    @masked_v2
    async def publish_languages(request: dict[str, Any]) -> list:
        """Schedule reviewed deliveries after explicit user approval. Include the prepared series_id in each delivery."""
        return await call("schedule:write", "POST", "/language-publications", body=language_request(request),
                          publication=True)

    @mcp.tool(name="schedule_preview_video_parts", annotations=_READ)
    @masked_v2
    async def preview_video_parts(request: dict[str, Any]) -> dict:
        """Preview a recording from schedule_list_publication_candidates. Set job_id, platform, account_alias and format. Use split=false for the full recording, or choose count, target_seconds, or boundaries_ms."""
        return await call("schedule:read", "POST", "/video-series/preview", body=publication_request(request))

    @mcp.tool(name="schedule_prepare_video_parts", annotations=_WRITE)
    @masked_v2
    async def prepare_video_parts(request: dict[str, Any]) -> dict:
        """Prepare a recording or its clips using the preview request. Returns an id and state. Poll schedule_get_video_parts until ready."""
        return await call("schedule:write", "POST", "/video-series", body=publication_request(request))

    @mcp.tool(name="schedule_get_video_parts", annotations=_READ)
    @masked_v2
    async def get_video_parts(series_id: str) -> dict:
        """Read the preparation status, cuts and scheduled delivery states."""
        return await call("schedule:read", "GET", f"/video-series/{series_id}")

    @mcp.tool(name="schedule_preview_video_parts_calendar", annotations=_READ)
    @masked_v2
    async def preview_video_parts_calendar(series_id: str, request: dict[str, Any]) -> list:
        """Preview dates given first, timezone, interval_minutes and overrides such as {"4": "2026-12-13T18:30"}. The first date is local to timezone unless it includes a UTC offset."""
        return await call("schedule:read", "POST", f"/video-series/{series_id}/calendar/preview", body=request)

    @mcp.tool(name="schedule_publish_video_parts", annotations=_WRITE)
    @masked_v2
    async def publish_video_parts(series_id: str, request: dict[str, Any]) -> list:
        """With explicit approval, queue a ready series using the previewed dates and an explicit privacy. Omit first only to start now. Request requires the schedule publishing scope."""
        return await call("schedule:write", "POST", f"/video-series/{series_id}/deliveries", body=request,
                          publication=True)

    @mcp.tool(name="schedule_move_video_part", annotations=_WRITE)
    @masked_v2
    async def move_video_part(series_id: str, part: int, at: str | None) -> list:
        """Move one pending part to a local date/time or reset it to the interval with null."""
        return await call("schedule:write", "PATCH", f"/video-series/{series_id}/parts/{part}",
                          body={"at": at}, publication=True)

    @mcp.tool(name="schedule_retry_video_part", annotations=_WRITE)
    @masked_v2
    async def retry_video_part(series_id: str, part: int) -> dict:
        """Retry a confirmed failure in a previously approved series."""
        return await call("schedule:write", "POST", f"/video-series/{series_id}/parts/{part}/retry",
                          publication=True)

    @mcp.tool(name="schedule_list_series", annotations=_READ)
    @masked_v2
    async def list_series() -> dict:
        return await call("schedule:read", "GET", "/series")

    @mcp.tool(name="schedule_get_series", annotations=_READ)
    @masked_v2
    async def get_series(series_id: str) -> dict:
        return await call("schedule:read", "GET", f"/series/{series_id}")

    @mcp.tool(name="schedule_preview_series", annotations=_READ)
    @masked_v2
    async def preview_series(request: dict[str, Any]) -> dict:
        """Preview upcoming occurrences using the same fields as schedule_create_series."""
        return await call(
            "schedule:read",
            "POST",
            "/series/preview",
            body=request_id(request),
            publication=publication(request),
        )

    @mcp.tool(name="schedule_create_series", annotations=_WRITE)
    @masked_v2
    async def create_series(request: dict[str, Any]) -> dict:
        """Create a series with request_id, name, timezone, weekdays, start_date, preparation and optional end_date, stage times, formats and targets."""
        return await call(
            "schedule:write",
            "POST",
            "/series",
            body=request_id(request),
            publication=publication(request),
        )

    @mcp.tool(name="schedule_preview_series_update", annotations=_READ)
    @masked_v2
    async def preview_series_update(series_id: str, changes: dict[str, Any]) -> dict:
        return await call(
            "schedule:read", "POST", f"/series/{series_id}/preview", body=changes
        )

    @mcp.tool(name="schedule_update_series", annotations=_WRITE)
    @masked_v2
    async def update_series(series_id: str, changes: dict[str, Any]) -> dict:
        return await call(
            "schedule:write",
            "PATCH",
            f"/series/{series_id}",
            body=changes,
            publication=publication(changes),
        )

    @mcp.tool(name="schedule_series_action", annotations=_WRITE)
    @masked_v2
    async def series_action(
        series_id: str,
        action: str,
        expected_version: int | None = None,
        cancel_pending: bool = False,
    ) -> dict:
        body = {"action": action, "cancel_pending": cancel_pending}
        if expected_version is not None:
            body["expected_version"] = expected_version
        return await call(
            "schedule:write", "POST", f"/series/{series_id}/actions", body=body
        )
