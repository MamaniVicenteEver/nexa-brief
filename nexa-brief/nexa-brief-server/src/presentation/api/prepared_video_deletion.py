"""HTTP contract for deletion of an unrendered project."""

import asyncio

from fastapi import Header, HTTPException
from pydantic import BaseModel, Field

from src.core import prepared_video_deletion as deletion
from src.presentation.api.security import require_internal


class PreparedVideoDeletionPreview(BaseModel):
    project_id: str
    title: str
    snapshot: str
    blockers: list[str]
    path_count: int
    resuming: bool


class PreparedVideoDeletionRequest(BaseModel):
    snapshot: str = Field(pattern=r"^[0-9a-f]{64}$")


async def require_deletion_access(
    x_nexa_internal: str | None = Header(default=None, alias="X-Nexa-Internal"),
) -> None:
    require_internal(x_nexa_internal)


async def preview(kind: str, project_id: str):
    try:
        return await asyncio.to_thread(deletion.preview, kind, project_id)
    except deletion.DeletionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc


async def delete(kind: str, project_id: str, body: PreparedVideoDeletionRequest):
    try:
        await deletion.delete(kind, project_id, body.snapshot)
    except deletion.DeletionError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
