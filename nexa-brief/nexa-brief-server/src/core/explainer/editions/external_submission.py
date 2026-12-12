"""Persist validated external editorial output and resume the existing producer."""
from __future__ import annotations

import re
import uuid

from src.core.editions.schemas import Edition
from src.core.explainer.editions.checkpoints import Checkpoints
from src.core.explainer.editions.external_editorial import validate_external_output
from src.core.explainer.editions.io import read, safe, write
from src.core.explainer.editions.repository import ACTIVE, now
from src.core.explainer.editions.resolver import _source_revision
from src.core.prepared_video_deletion import guards_project
from src.core.task_ownership import task_is_owned


@guards_project('video_id')
async def submit_external(service, video_id, locale, source_revision, source_hash, payload, *, reuse_existing=False):
    """Store one validated output under the edition lock before queuing work."""
    from src.core.explainer.editions.service import EditionError

    video, market, layout, fresh = service._prepare(video_id, locale)
    output, errors = validate_external_output(video.path, fresh, source_revision, source_hash, payload)
    if errors:
        return {"accepted": False, "errors": errors}
    key = service.repository.key(video_id, market.locale)
    async with service.repository.store.coordination('localization-' + key):
        if reuse_existing:
            from .io import active_revision

            active = active_revision(video.path, market.locale)
            if active and read(safe(active, "edition.json"))["source_revision"] == source_revision:
                return {"accepted": True, "locale": market.locale, "status": "ready", "revision": active.name}
        jobs = sorted(service.repository.jobs(video_id, market.locale), key=lambda row: row['updated_at'])
        if any(row['status'] in ACTIVE for row in jobs):
            raise EditionError('Ya hay una edición activa para este video e idioma', 409)
        row = jobs[-1] if jobs and jobs[-1]['status'] == 'failed' else None
        stage = service._stage(video, row) if row else None
        if row and (task_is_owned('localization', row['job_id']) or not (stage / 'edition.json').is_file()):
            raise EditionError('El trabajo anterior no se puede recuperar', 409)
        if row:
            edition = Edition.model_validate(read(safe(stage, 'edition.json')))
            if edition.source_revision != _source_revision(video.path) or edition.locale != market.locale:
                raise EditionError('El original cambió; solicita un contexto actualizado', 409)
            checkpoints = Checkpoints(stage, edition)
            checkpoints.verify()
            output, errors = validate_external_output(video.path, edition, source_revision, source_hash, payload)
            if errors:
                return {"accepted": False, "errors": errors}
        else:
            revisions = safe(video.path, 'languages', market.locale, 'revisions')
            taken = [int(p.name[4:]) for p in revisions.glob('rev-*') if re.fullmatch(r'rev-\d+', p.name)]
            taken += [int(j['revision'][4:]) for j in jobs if re.fullmatch(r'rev-\d+', j['revision'])]
            revision = f'rev-{max(taken, default=0) + 1:03d}'
            edition = fresh.model_copy(update={'revision': revision, 'paths': fresh.paths.model_copy(update={
                name: value.replace('/rev-001/', f'/{revision}/') for name, value in fresh.paths.model_dump().items()})})
            job_id = uuid.uuid4().hex
            stage = safe(layout.runtime_dir, 'localization', job_id)
            stage.mkdir(mode=0o700, parents=True)
            write(stage / 'edition.json', edition.model_dump(by_alias=True))
            write(stage / 'usage-context.json', {'schema_version': 1, 'locale': edition.locale, 'revision': edition.revision})
            checkpoints = Checkpoints(stage, edition)
            checkpoints.initialize()
            row = {'job_id': job_id, 'kind': 'localization', 'video_id': video_id, 'locale': edition.locale,
                   'packaging_required': True, 'revision': revision, 'status': 'failed', 'stage': 'editorial',
                   'percent': 18, 'error': None, 'created_at': now(), 'updated_at': now(), 'external_editorial': True}
            await service.repository.collection('jobs').insert(row)
            await service.repository.locale(video_id, edition.locale, job_id=job_id, status='failed', source_revision=edition.source_revision)
        write(safe(stage, 'agent', 'edition.output.json'), output.model_dump())
        checkpoints.save('agent', source_hash, ['agent/edition.output.json'])
        await service.repository.update(row['job_id'], external_editorial=True, resumable=True)
    await service.resume(row['job_id'])
    return {'accepted': True, 'locale': market.locale, 'status': 'queued', 'revision': row['revision']}
