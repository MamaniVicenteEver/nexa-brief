"""Chat de preparación de promociones; no inicia render."""
from fastapi import APIRouter, HTTPException, Query, Depends
from src.core.nodemotion.promo.models import CreateSession, SendMessage, ApproveSession, ReplacePromoMediaRequest
from src.core.nodemotion.promo.service import PromoChatService

from src.presentation.api import prepared_video_deletion as project_deletion
from src.presentation.api.prepared_video_deletion import (
    PreparedVideoDeletionPreview, PreparedVideoDeletionRequest,
)
from fastapi.responses import Response

router = APIRouter(prefix='/promos', tags=['promos'])
service = PromoChatService()


def _error(exc):
    raise HTTPException(status_code=404 if isinstance(exc, LookupError) else 409 if 'revisión' in str(exc) or 'borrador' in str(exc) else 400, detail=str(exc)) from exc

@router.get('/agents')
def get_agents():
    return service.agents()

@router.get('/sessions')
def list_sessions(template_id: str = Query(...)):
    try:
        return {'sessions': service.list(template_id), 'archived_draft_ids': service.archived_draft_ids(template_id)}
    except ValueError as exc:
        _error(exc)

@router.post('/sessions')
async def create_session(body: CreateSession):
    try:
        return await service.create(body.template_id, body.message, body.provider)
    except ValueError as exc:
        _error(exc)

@router.get('/sessions/{session_id}')
def get_session(session_id: str):
    try:
        return service.get(session_id)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.delete('/sessions/{session_id}', status_code=204)
async def delete_session(session_id: str):
    try:
        await service.archive(session_id)
    except (ValueError, LookupError) as exc:
        _error(exc)


@router.get('/drafts/{draft_id}/resources')
def get_legacy_draft_resources(draft_id: str):
    from src.core.nodemotion.promo.content import read_legacy_resources
    result = read_legacy_resources(draft_id)
    if result is None:
        raise HTTPException(status_code=404, detail="No se encontraron los recursos de este prototipo Promo")
    return result


@router.get('/sessions/{session_id}/content')
def get_session_content(session_id: str):
    from src.core.nodemotion.promo.content import read_content
    try:
        return read_content(service, session_id)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.post('/sessions/{session_id}/messages')
async def send_message(session_id: str, body: SendMessage):
    try:
        return await service.send(session_id, body.message)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.post('/sessions/{session_id}/media')
async def replace_session_media(session_id: str, body: ReplacePromoMediaRequest):
    try:
        return await service.replace_media(session_id, body.revision, body.scene, body.slot, body.asset_id)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.post('/sessions/{session_id}/approve')
async def approve_session(session_id: str, body: ApproveSession):
    try:
        return await service.approve(session_id, body.revision)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.post('/sessions/from-draft/{draft_id}')
async def import_draft(draft_id: str):
    try:
        return await service.import_legacy(draft_id)
    except (ValueError, LookupError) as exc:
        _error(exc)

@router.post('/sessions/{session_id}/retry')
async def retry_session(session_id: str):
    try:
        return await service.retry(session_id)
    except (ValueError, LookupError) as exc:
        _error(exc)


@router.get("/sessions/{session_id}/project/deletion-preview", response_model=PreparedVideoDeletionPreview,
            dependencies=[Depends(project_deletion.require_deletion_access)])
async def preview_project_deletion(session_id: str):
    return await project_deletion.preview("promo", session_id)


@router.delete("/sessions/{session_id}/project", status_code=204, response_class=Response,
               dependencies=[Depends(project_deletion.require_deletion_access)])
async def delete_project(session_id: str, body: PreparedVideoDeletionRequest):
    await project_deletion.delete("promo", session_id, body)
    return Response(status_code=204)
