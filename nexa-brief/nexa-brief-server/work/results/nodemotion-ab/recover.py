"""Recover current original Promo thumbnails, preserving authored data and old captures."""
import asyncio, argparse, hashlib, json
from pathlib import Path
from src.config.settings import settings
from src.config.profile_layout import layout_for_settings
from src.core.data import collection
from src.core import drafts, draft_thumbnails as thumbs
from src.core.draft_thumbnail_delivery import refresh_original_card, card_path
from src.schedule.adapters.nodemotion import _current_originals

parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
layout=layout_for_settings(settings)
if layout.root.name!='profesional' or layout.schema_version!=3: raise SystemExit('Se requiere el perfil Profesional v3')
report_dir=Path('work/results/nodemotion-ab');report_dir.mkdir(parents=True,exist_ok=True)
before=json.loads((report_dir/'before.json').read_text()); results=[]
async def main():
 for item in sorted(before['demos'],key=lambda x:x['template']):
  ident=item['draft_id'];row=collection('drafts').get(ident);draft=drafts.Draft.model_validate(row);job=drafts.load_job(ident)
  assert draft.original and draft.status=='prepared' and draft.details and draft.thumbnails
  result={'template':draft.template_id,'draft_id':ident,'before_selected':draft.thumbnails.selected,'before_status':draft.status}
  try:
   if args.apply:
    manifest=await refresh_original_card(draft,job)
    # Store derived fields only; preserve original text/design JSON byte-for-byte in the record.
    raw={**row['thumbnails'],'fingerprint':manifest.fingerprint,'option_fingerprints':manifest.option_fingerprints,'urls':manifest.urls,'renderer_version':manifest.renderer_version}
    await drafts._patch(ident,{'thumbnails':raw,'thumbnail_error':None})
    if manifest.selected=='A':
     jpg=thumbs.image_path(job,manifest,'A')
     job=job.model_copy(update={'artifacts':job.artifacts.model_copy(update={'thumbnail_path':jpg,'thumbnail_paths_by_output':{o:jpg for o in drafts.DEFAULT_RECORD_OUTPUTS}})})
     await drafts._save_job_async(ident,job)
   current=collection('drafts').get(ident);fresh=drafts.Draft.model_validate(current)
   assert fresh.details==draft.details and fresh.inputs==draft.inputs and fresh.preview_url==draft.preview_url and fresh.status==draft.status
   assert current['thumbnails']['options']==row['thumbnails']['options'] and current['thumbnails']['selected']==row['thumbnails']['selected']
   for key,sha in item['captures'].items(): assert hashlib.sha256(Path(key).read_bytes()).hexdigest()==sha
   root=job.artifacts.output_dir
   for key,sha in item['source_files'].items():assert hashlib.sha256((root/key).read_bytes()).hexdigest()==sha
   result.update(can_render=drafts.can_render(fresh,job),selected=fresh.thumbnails.selected,card=str(card_path(draft.template_id)),jpg=str(job.artifacts.thumbnail_path),version=fresh.thumbnails.option_fingerprints.get('A'),preserved_old_captures=len(item['captures']),sources_unchanged=True)
  except Exception as exc:result['error']=repr(exc)
  results.append(result);(report_dir/'after.json').write_text(json.dumps(results,indent=2,ensure_ascii=False));print(json.dumps(result,ensure_ascii=False),flush=True)
 # Check every editorial approval snapshot, including quality and revision links.
 now={r['session_id']:r for r in collection('promo_chat_sessions').list()}
 for old in before['commercial_reviews']:
  assert all(now[old['session_id']].get(k)==v for k,v in old.items()),old['session_id']
 print('ALL_COMMERCIAL_REVIEWS_UNCHANGED',len(before['commercial_reviews']),flush=True)
asyncio.run(main())
