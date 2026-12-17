"""Shared native editorial draft: no approval, publication or rendering."""
from __future__ import annotations
import json

from src.core.agente import flow


def scene_times(root, design):
    if design == 'promo-silhouette':
        data=json.loads((root/'assets/timeline.json').read_text(encoding='utf-8'))
        return [{'segmento':f's{i:02d}','scene_id':r['id'],'inicio_s':float(r['start']),'texto':r['type']} for i,r in enumerate(data['scenes'][:999],1)]
    if design in {'sovereign-reel', 'frontline-briefing'}:
        data=json.loads((root/'assets/scene.json').read_text(encoding='utf-8'))
        return [{'segmento':f's{i:02d}','scene_id':r['id'],'inicio_s':float(r['t0']),'texto':r.get('label','shot')} for i,r in enumerate(data['shots'][:999],1)]
    if design == 'vida-en-escena':
        data=json.loads((root/'work/vida-compiled.json').read_text(encoding='utf-8'))
        return [{'segmento':f's{i:02d}','scene_id':r['id'],'inicio_s':float(r['start']),'texto':'escena'} for i,r in enumerate(data['scenes'][:999],1)]
    raise ValueError('Unsupported design')


def context(rec, root):
    from src.core.agente import publication
    if root is None:raise flow.StageError([{'campo':'job','problema':'episode missing'}], 'ERR_WRONG_STAGE')
    result = publication.publication_context(root,design_id=rec['design'],category=rec['category_path'],
        example_payload=publication.publication_example(),segments=scene_times(root,rec['design']))
    if rec['category_path'] == 'node_visual' and 'thumbnail_library' in result:
        from src.core.thumbnails import catalog
        if example := catalog.collection('node_visual').get('examples', {}).get(rec['design']):
            result['thumbnail_library']['example'] = example
            result['ejemplo'].pop('miniatura', None)
            result['ejemplo']['recipe_thumbnails'] = example
    return result


async def deliver(producer, rec, body, write):
    from pydantic import ValidationError
    from src.core.agente import publication
    from src.core.explainer.publishing.package import PublishPackage
    root=flow.root_of(producer,rec)
    try:
        payload=publication.PublicationInput.model_validate(body)
        if payload.recipe_thumbnails is None and (payload.thumbnail is None or payload.thumbnail.chosen != 'A'):
            raise ValueError('Only text-only thumbnail is available for draft review')
        research=json.loads((root/'research.json').read_text(encoding='utf-8')).get('sources',[])
        rows=scene_times(root,rec['design'])
        starts={row['segmento']:row['inicio_s'] for row in rows}
        licenses=json.loads((root/'licencias.json').read_text(encoding='utf-8')).get('medios',[]) if (root/'licencias.json').is_file() else []
        if payload.recipe_thumbnails is not None:
            from src.core.thumbnails import proposals
            if payload.thumbnail is not None:
                raise ValueError('Send recipe proposals or classic thumbnails')
            try:
                selection = proposals.prepare(root, payload.recipe_thumbnails, category_id=rec['category_path'],
                                              design_id=rec['design'], licenses=licenses)
            except (OSError, ValueError) as exc:
                raise flow.StageError([{'campo': 'recipe_thumbnails', 'problema': str(exc)}]) from exc
            payload = payload.model_copy(update={'recipe_thumbnails': selection})
        package=publication.build_package_data(payload,category=rec['category_path'],segment_starts=starts,
                                               research=research,licenses=licenses)
        # Unreviewed image alternatives are briefs, not cleared image files.
        package['thumbnail']['with_image']['image']=None
        if package['thumbnail'].get('tabloid'):package['thumbnail']['tabloid']['image']=None
        PublishPackage.model_validate(package)
    except (ValidationError,ValueError,KeyError,OSError) as exc:
        raise flow.StageError([{'campo':'publicacion','problema':'invalid editorial draft or scene anchors'}]) from exc
    draft_path=root/'work/publication-draft.json'
    manifest_path=root/'manifest.json'
    previous_manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    previous_draft=json.loads(draft_path.read_text(encoding='utf-8')) if draft_path.is_file() else None
    manifest={**previous_manifest,'status':'requiere revisión humana','editorial_status':'draft',
              'human_approval_required':True,'ready_to_record':False}
    try:
        write(draft_path,package)
        write(manifest_path,manifest)
        await producer._update(rec['production_id'],agente_stage='publicacion',agente_wait='human_review',
                               state='incomplete',phase='revision',video_status='requiere revisión humana',
                               agente_msg='Review the scenes, media rights, editorial draft and thumbnails before approval.')
    except Exception:
        write(manifest_path,previous_manifest)
        if previous_draft is None:draft_path.unlink(missing_ok=True)
        else:write(draft_path,previous_draft)
        raise
    return {'estado':'needs_review','etapa':'revision','siguiente':'resultado','listo_para_grabar':False}
