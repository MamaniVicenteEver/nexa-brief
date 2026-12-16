"""Read the same operational report as the Programación view."""
from __future__ import annotations

from datetime import datetime

from pydantic import AwareDatetime

from ..security.error_mask import masked_v2


def register(mcp, fetch_status):
    @mcp.tool(name="estado_operativo", annotations={"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False})
    @masked_v2
    async def estado_operativo(
        category: str | None = None, from_at: AwareDatetime | None = None,
        until_at: AwareDatetime | None = None, limit: int = 25,
    ) -> dict:
        """Report preparation, recordings, recovery, publication and incidents.

        Use when asked for status or what happened overnight. Use node_actualidad
        for NodeNews. Pass explicit ISO timestamps with timezone offsets for a
        specific window; otherwise read the last and next 24 hours. Present
        Bolivia dates in America/La_Paz. The tool never schedules or retries.
        """
        params: dict[str, str | int] = {"limit": limit}
        if category is not None:
            params["category"] = category
        for name, value in (("from", from_at), ("to", until_at)):
            if isinstance(value, datetime):
                params[name] = value.isoformat()
        return await fetch_status(params)
