"""Apply shared creation quotas before persisting an MCP-owned job."""
from __future__ import annotations

import hashlib
import json
import time

from ..security.error_mask import ApiError


async def create_owned_job(ctx, owner: str, body: dict) -> tuple[str, dict]:
    """Serialize admission across protocol versions and local gateway workers."""
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    request_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    async with ctx.store.admission(owner):
        capabilities = await ctx.backend.json("GET", "/capabilities")
        if not isinstance(capabilities, dict) or capabilities.get("idempotent_creation") != 1:
            raise ApiError("ERR_UNAVAILABLE")
        pending = ctx.store.pending_creation(owner, request_hash)
        if pending is None:
            if (ctx.settings.daily_video_limit and ctx.count_jobs_last_day(owner) +
                    ctx.store.pending_count(owner, time.time() - 86400) >= ctx.settings.daily_video_limit):
                raise ApiError("ERR_QUOTA")
            if ctx.settings.concurrent_job_limit:
                active = await ctx.refresh_active_jobs(owner) + ctx.store.pending_count(owner)
                if hasattr(ctx.store, "active_image_jobs"):
                    from .image_posts import _refresh_images
                    active += await _refresh_images(ctx, owner) + ctx.store.image_pending_count(owner)
                if active >= ctx.settings.concurrent_job_limit:
                    raise ApiError("ERR_QUOTA")
        request_key = ctx.store.begin_creation(owner, request_hash)
        attempt = ctx.store.mark_creation_attempt(owner, request_hash, request_key)
        try:
            data = await ctx.backend.json("POST", "/jobs", body, idempotency_key=request_key)
        except ApiError as exc:
            if attempt == 1 and exc.code in {"ERR_INVALID_INPUT", "ERR_NOT_FOUND", "ERR_FORBIDDEN", "ERR_QUOTA"}:
                try:
                    lookup = {"request_key": request_key}
                    if body.get("categoria") == "node_motion":
                        lookup["motion"] = True
                    result = await ctx.backend.json("POST", "/creation-status", lookup)
                    if isinstance(result, dict) and result.get("state") == "not_found":
                        ctx.store.cancel_creation(owner, request_hash, request_key)
                except ApiError:
                    # Keep the pending attempt whenever the outcome remains uncertain.
                    pass
            raise
        job_id = ctx.store.finish_creation(owner, request_hash, data["job_id"], data["estado"])
    return job_id, data
