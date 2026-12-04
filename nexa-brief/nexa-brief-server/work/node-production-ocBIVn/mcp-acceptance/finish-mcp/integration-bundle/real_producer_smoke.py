#!/usr/bin/env python3
"""Real producer/router + scratch JSON profile; optional read-only browser previews.

Run inside an isolated test container with patched code and canonical templates
mounted read-only. NEXA_SMOKE_ROOT must point at an isolated writable SSD scratch
folder; no active profile, secrets or HDD mounts. No model, recording or publish.
"""
from __future__ import annotations
import argparse
import asyncio
import importlib.util
import json
import os
import tempfile
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('--vida-fixture',required=True,help='Synthetic, non-private episode JSON')
parser.add_argument('--skip-browser',action='store_true',help='Only producer/router check; preview remains untested')
args=parser.parse_args()
base=Path(os.environ.get('NEXA_SMOKE_ROOT','')).expanduser()
if not base.is_absolute() or not base.is_dir() or base.is_symlink():
    raise SystemExit('NEXA_SMOKE_ROOT must be an existing absolute isolated SSD directory')
fixture=Path(args.vida_fixture)
if not fixture.is_file():raise SystemExit('Synthetic Vida fixture missing')

async def main(profile: Path):
    # Set before importing application modules; the isolated container must not
    # mount the active profile or real credentials.
    os.environ['NEXA_PROFILE_DIR']=str(profile)
    os.environ['NEXA_VIDEO_STORAGE_DIR']='profile'
    os.environ['NEXA_LOCAL_API_URL']='http://127.0.0.1:1'
    os.environ['NEXA_AGENTE_TOKEN_FILE']=str(profile/'unused-agent-token')
    from src.config.settings import settings
    from src.core.explainer.producer import ExplainerProducer
    from src.core.agente import flow
    from src.presentation.api.routers import agente
    from src.core.data import collection
    if Path(settings.storage_profile_dir).resolve()!=profile.resolve() or settings.storage_layout_version!=3:
        raise RuntimeError('Scratch profile was not selected')
    producer=ExplainerProducer(agent_getter=lambda _:None)
    agente.get_producer=lambda:producer
    # The browser-review task requires a running API. Keep the job visibly in
    # review and test its real player separately below; never mark it ready.
    async def defer_review(p,rec,root,*,duration):
        manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
        manifest.update(status='en revisión',duration_seconds=duration)
        (root/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False)+'\n',encoding='utf-8')
        await p._update(rec['production_id'],agente_stage='publicacion',agente_wait='input',
                        state='incomplete',phase='revision',agente_post='done')
        return {'estado':'processing','etapa':'revision','siguiente':'consultar_trabajo'}
    flow.start_post=defer_review
    # Isolated fixture only: a registered empty library is enough for a plain
    # Stencil scene. It is not evidence that production silhouettes load.
    lib=profile/'resources/siluetas';lib.mkdir(parents=True)
    (lib/'catalogo-nodevisual.json').write_text('{"items":{}}\n',encoding='utf-8')
    await collection('content_resources').upsert({'asset_id':'nodevisual-sil-catalog','video_id':'fixture',
        'kind':'image','storage_key':'resources/siluetas/catalogo-nodevisual.json'},match=('asset_id',))
    examples=[
      ('node_visual','promo-silhouette',{'name':'Prueba sintética','theme':'red-black','format':'16x9','duration':10,'audio':None,
        'scenes':[{'id':'one','type':'plain','start':0,'end':10,'bg':'ink'}],
        'credits':[{'start':1,'end':9,'lines':['PRUEBA']}]}),
      ('node_visual','sovereign-reel',{'engine':'sovereign','duration':10,'shots':[{'id':'one','t0':0,'t1':10,'layers':[{'type':'solid','color':'#334455'}]}],'assets':{}}),
      ('node_action','vida-en-escena',json.loads(fixture.read_text(encoding='utf-8'))),
    ]
    records=[]
    failures=[]
    for i,(category,design,scene) in enumerate(examples,1):
        try:
            body=agente.JobRequest(category=category,design=design,topic='Prueba sintética '+str(i),details='Ensayo sin grabación')
            key=('%048x'%i)
            before=len(producer.list())
            first=await agente.create_job(body,idempotency_key=key)
            again=await agente.create_job(body,idempotency_key=key)
            assert first['job_id']==again['job_id'] and len(producer.list())==before+1
            pid=first['job_id'];record=producer.get(pid);root=flow.root_of(producer,record)
            assert root.resolve().is_relative_to(profile.resolve())
            await agente.submit_research(pid,{'markdown':'Investigación de prueba. '*40,'fuentes':[]})
            await agente.submit_script(pid,{'segmentos':[{'id':'s01','text':'Una descripción sintética de prueba.'}], 'publicacion':{}})
            await agente.submit_media(pid,{'imagenes':[],'clips':[]})
            output=await agente.submit_scenes(pid,scene)
            assert output['estado']=='processing' and producer.get(pid)['agente_stage']=='publicacion'
            from src.core.agente.publication import publication_example
            draft=publication_example();draft['miniatura']['elegida']='A'
            editorial=await agente.submit_publication(pid,draft)
            assert editorial['estado']=='needs_review' and editorial['listo_para_grabar'] is False
            result=await agente.get_job_result(pid)
            assert result['estado']=='needs_review' and result['listo_para_grabar'] is False
            records.append((design,pid,root))
            print(design,'real producer + idempotent create + native scene + editorial draft OK',flush=True)
        except Exception as exc:
            failures.append(design)
            print(design,'FAILED',type(exc).__name__,str(exc)[:180],flush=True)
    if args.skip_browser:
        print('BROWSER NOT TESTED (--skip-browser)',flush=True)
    else:
        from playwright.async_api import async_playwright
        recorder=settings.templates_dir/'_tools/nodemotion/promo/compiler/render_promo.py'
        spec=importlib.util.spec_from_file_location('nexa_recorder_smoke',recorder)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        httpd=module.serve(settings.templates_dir)
        try:
            async with async_playwright() as pw:
                options={'headless':True,'args':['--no-sandbox']}
                if settings.playwright_chromium_executable_path:options['executable_path']=settings.playwright_chromium_executable_path
                browser=await pw.chromium.launch(**options)
                try:
                    for design,pid,root in records:
                        page=await browser.new_page(viewport={'width':1280,'height':720})
                        errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                        async def local_only(route):
                            if route.request.url.startswith('http://127.0.0.1:'):await route.continue_()
                            else:await route.abort()
                        await page.route('**/*',local_only)
                        try:
                            path=f'/productions/{producer.get(pid)["folder"]}/{producer.get(pid)["video_id"]}/index.html?t=1'
                            await page.goto(f'http://127.0.0.1:{httpd.server_address[1]}'+path,wait_until='domcontentloaded')
                            await page.wait_for_function('window.__promo && window.__promo.scenes().length > 0',timeout=60000)
                            if design=='promo-silhouette':
                                ok=await page.evaluate("() => window.__promoInfo?.engine==='stencil' && !!window.__promoInfo.library && window.__promoInfo.libraryFailed.length===0")
                                if not ok:raise RuntimeError('Stencil fixture library failed')
                            if errors:raise RuntimeError('Player page error: '+errors[0][:200])
                            print(design,'player booted in browser (no recording)',flush=True)
                        finally:await page.close()
                finally:await browser.close()
        finally:
            httpd.shutdown();httpd.server_close();httpd.worker_thread.join(timeout=2)
    await producer.shutdown()
    if failures:raise RuntimeError('Smoke failed for: '+', '.join(failures))

with tempfile.TemporaryDirectory(prefix='nexa-mcp-scratch-',dir=base) as tmp:
    profile=Path(tmp)/'profile';profile.mkdir()
    (profile/'profile.json').write_text(json.dumps({'id':'mcp-smoke','schema_version':3})+'\n',encoding='utf-8')
    config=profile/'config';config.mkdir()
    categories={
      'node_action':{'display_name':'NodeAction','status':'active','engine':'explainer_kit','folder':'node_action','designs':['vida-en-escena']},
      'node_visual':{'display_name':'NodeVisual','status':'active','engine':'explainer_kit','folder':'node_visual','designs':['promo-silhouette','sovereign-reel']},
    }
    (config/'niches.json').write_text(json.dumps({'niches':{},'categories':categories})+'\n',encoding='utf-8')
    for name in ('data','logs','productions','resources','sandbox'): (profile/name).mkdir()
    asyncio.run(main(profile))
