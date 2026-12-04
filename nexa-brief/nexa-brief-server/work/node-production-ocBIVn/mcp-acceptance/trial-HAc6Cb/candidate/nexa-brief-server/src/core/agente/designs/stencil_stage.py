"""Private Stencil scaffold primitive. Not registered as a producer adapter.

No user-supplied path is accepted. Caller must use the selected profile layout,
a server-generated video ID, and an already validated/materialized scene.
"""
from __future__ import annotations
import ctypes
import errno
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from .native_asset_plan import plan

_VIDEO_ID = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')


def _rename_noreplace(src: Path, dst: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    try: renameat2 = libc.renameat2
    except AttributeError: raise OSError(errno.ENOSYS, 'Atomic no-replace rename unavailable') from None
    renameat2.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(src), -100, os.fsencode(dst), 1):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def create_stencil(layout, templates: Path, video_id: str, scene: dict, title: str) -> Path:
    if layout.schema_version < 2 or not isinstance(video_id, str) or not _VIDEO_ID.fullmatch(video_id):
        raise ValueError('Invalid profile or video identity')
    if not isinstance(scene, dict) or scene.get('format') != '16x9' or 'audio' not in scene or scene['audio'] is not None:
        raise ValueError('A validated silent 16x9 scene is required')
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise ValueError('Invalid title')
    scene, _ = plan(templates, 'promo-silhouette', scene, lambda _: None)
    payload = json.dumps(scene, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    if len(payload.encode('utf-8')) > 2_000_000:
        raise ValueError('Scene exceeds size limit')
    root = layout.productions_dir
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Invalid productions root')
    category = root / 'node_visual'
    category.mkdir(mode=0o700, exist_ok=True)
    if category.is_symlink() or not category.is_dir():
        raise ValueError('Invalid category root')
    tmp = Path(tempfile.mkdtemp(prefix='.stencil-', dir=category))
    try:
        assets = tmp / 'assets'; assets.mkdir(mode=0o700)
        (assets/'timeline.json').write_text(payload+'\n', encoding='utf-8')
        meta = {'video_id': video_id, 'title': title, 'category':'node_visual',
                'design':'promo-silhouette', 'engine':'stencil', 'status':'en preparación'}
        (tmp/'manifest.json').write_text(json.dumps(meta, ensure_ascii=False)+'\n', encoding='utf-8')
        timeline_url = '/api/v1/explainer/files/productions/node_visual/'+video_id+'/assets/timeline.json'
        html = '''<!doctype html><html lang="es"><meta charset="utf-8"><script src="/api/v1/explainer/files/_tools/player/finish-cards/bootstrap.js" data-design="promo-silhouette"></script><script>
const t=new URL('/api/v1/explainer/files/bundled/node_visual/promo-silhouette/index.html',location.origin);
for(const k of ['format','controls','autoplay','t','loop']) { const v=new URLSearchParams(location.search).get(k); if(v!==null)t.searchParams.set(k,v); }
t.searchParams.set('timeline', TIMELINE); location.replace(t.href);
</script></html>'''.replace('TIMELINE', json.dumps(timeline_url))
        (tmp/'index.html').write_text(html, encoding='utf-8')
        target = category / video_id
        _rename_noreplace(tmp, target)
        return target
    finally:
        if tmp.exists(): shutil.rmtree(tmp)


def initialize_stencil(root: Path, rec: dict, *, verify_existing: bool = False) -> None:
    """Prepare an empty episode for later timeline delivery; bind recovery to the job."""
    import hashlib
    if (rec.get('design') != 'promo-silhouette' or rec.get('category_path') != 'node_visual'
            or not _VIDEO_ID.fullmatch(str(rec.get('video_id',''))) or root.name != rec['video_id']
            or root.parent.name != 'node_visual' or root.parent.is_symlink() or root.is_symlink()):
        raise ValueError('Invalid producer identity')
    identity={'video_id':rec['video_id'], 'production_id':rec['production_id'],
              'request_digest':rec.get('mcp_request_digest')}
    if verify_existing:
        marker=root/'work'/'mcp-scaffold.json'
        if marker.is_symlink() or not marker.is_file() or json.loads(marker.read_text()) != identity:
            raise ValueError('Existing episode does not belong to this job')
        if (root/'manifest.json').is_symlink() or not (root/'index.html').is_file():
            raise ValueError('Incomplete episode')
        return
    if root.exists(): raise FileExistsError('Episode already exists')
    root.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.parent.is_symlink(): raise ValueError('Invalid category root')
    tmp=Path(tempfile.mkdtemp(prefix='.stencil-',dir=root.parent))
    try:
        (tmp/'assets').mkdir(mode=0o700);(tmp/'work').mkdir(mode=0o700)
        (tmp/'work/mcp-scaffold.json').write_text(json.dumps(identity)+'\n',encoding='utf-8')
        (tmp/'manifest.json').write_text(json.dumps({'video_id':rec['video_id'],'title':rec['topic'],
            'category':'node_visual','design':'promo-silhouette','engine':'stencil','status':'en preparación'},ensure_ascii=False)+'\n')
        url='/api/v1/explainer/files/productions/node_visual/'+rec['video_id']+'/assets/timeline.json'
        page='''<!doctype html><html lang="es"><meta charset="utf-8"><script src="/api/v1/explainer/files/_tools/player/finish-cards/bootstrap.js" data-design="promo-silhouette"></script><script>
const t=new URL('/api/v1/explainer/files/bundled/node_visual/promo-silhouette/index.html',location.origin);
for(const k of ['format','controls','autoplay','t','loop']){const v=new URLSearchParams(location.search).get(k);if(v!==null)t.searchParams.set(k,v)}
t.searchParams.set('timeline',TIMELINE);location.replace(t.href);
</script></html>'''.replace('TIMELINE',json.dumps(url))
        (tmp/'index.html').write_text(page,encoding='utf-8')
        _rename_noreplace(tmp,root)
    finally:
        if tmp.exists():shutil.rmtree(tmp)


def initialize_sovereign(root: Path, rec: dict, *, verify_existing: bool = False) -> None:
    """Initialize an isolated Sovereign episode using only its canonical player."""
    if (rec.get('design') != 'sovereign-reel' or rec.get('category_path') != 'node_visual'
            or not _VIDEO_ID.fullmatch(str(rec.get('video_id',''))) or root.name != rec['video_id']
            or root.parent.name != 'node_visual' or root.parent.is_symlink() or root.is_symlink()):
        raise ValueError('Invalid producer identity')
    identity={'video_id':rec['video_id'],'production_id':rec['production_id'],'request_digest':rec.get('mcp_request_digest')}
    if verify_existing:
        marker=root/'work/mcp-scaffold.json'
        if marker.is_symlink() or not marker.is_file() or json.loads(marker.read_text()) != identity:
            raise ValueError('Existing episode does not belong to this job')
        if (root/'manifest.json').is_symlink() or not (root/'index.html').is_file():raise ValueError('Incomplete episode')
        return
    if root.exists(): raise FileExistsError('Episode already exists')
    root.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.parent.is_symlink():raise ValueError('Invalid category root')
    tmp=Path(tempfile.mkdtemp(prefix='.sovereign-',dir=root.parent))
    try:
        (tmp/'assets').mkdir(mode=0o700);(tmp/'work').mkdir(mode=0o700)
        (tmp/'work/mcp-scaffold.json').write_text(json.dumps(identity)+'\n',encoding='utf-8')
        manifest={'video_id':rec['video_id'],'title':rec['topic'],'category':'node_visual',
                  'design':'sovereign-reel','engine':'sovereign','status':'en preparación'}
        (tmp/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False)+'\n',encoding='utf-8')
        (tmp/'assets/config.json').write_text(json.dumps({'scene':'assets/scene.json','audio':None,
            'design':'sovereign-reel','engine':'sovereign'})+'\n',encoding='utf-8')
        page='''<!doctype html><html lang="es"><meta charset="utf-8"><script src="/api/v1/explainer/files/_tools/player/finish-cards/bootstrap.js" data-design="sovereign-reel"></script><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#000}body{display:grid;place-items:center}canvas{display:block}[hidden]{display:none}</style><body><audio preload="auto"></audio><canvas data-sovereign aria-label="Video Sovereign"></canvas><button id="play" hidden>Play</button><p id="status" hidden></p><script type="module" src="/api/v1/explainer/files/bundled/node_visual/sovereign-reel/_engine/player.js"></script></body></html>'''
        (tmp/'index.html').write_text(page,encoding='utf-8')
        _rename_noreplace(tmp,root)
    finally:
        if tmp.exists():shutil.rmtree(tmp)


def initialize_vida(root: Path, rec: dict, *, verify_existing: bool = False) -> None:
    """Create an episode with an explicitly silent clock; no speech is synthesized."""
    import wave
    if (rec.get('design') != 'vida-en-escena' or rec.get('category_path') != 'node_action'
            or not _VIDEO_ID.fullmatch(str(rec.get('video_id',''))) or root.name != rec['video_id']
            or root.parent.name != 'node_action' or root.parent.is_symlink() or root.is_symlink()):
        raise ValueError('Invalid producer identity')
    identity={'video_id':rec['video_id'],'production_id':rec['production_id'],'request_digest':rec.get('mcp_request_digest')}
    if verify_existing:
        marker=root/'work/mcp-scaffold.json'
        if (root/'work').is_symlink() or (root/'assets').is_symlink():
            raise ValueError('Invalid episode paths')
        if marker.is_symlink() or not marker.is_file() or json.loads(marker.read_text()) != identity:
            raise ValueError('Existing episode does not belong to this job')
        required=[root/'manifest.json',root/'index.html',root/'assets/config.json',
                  root/'assets/timing.json',root/'assets/silence.wav']
        if any(path.is_symlink() or not path.is_file() for path in required):
            raise ValueError('Incomplete episode')
        config=json.loads((root/'assets/config.json').read_text(encoding='utf-8'))
        if config.get('episode')!='assets/episode.json' or config.get('audio',{}).get('src')!='assets/silence.wav':
            raise ValueError('Inconsistent episode configuration')
        return
    if root.exists():raise FileExistsError('Episode already exists')
    root.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.parent.is_symlink():raise ValueError('Invalid category root')
    tmp=Path(tempfile.mkdtemp(prefix='.vida-',dir=root.parent))
    try:
        (tmp/'assets').mkdir(mode=0o700);(tmp/'work').mkdir(mode=0o700)
        (tmp/'work/mcp-scaffold.json').write_text(json.dumps(identity)+'\n',encoding='utf-8')
        manifest={'video_id':rec['video_id'],'title':rec['topic'],'category':'node_action','design':'vida-en-escena',
                  'engine':'vida','status':'en preparación','audio_description':'silencio generado, sin diálogo'}
        (tmp/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False)+'\n',encoding='utf-8')
        (tmp/'assets/config.json').write_text(json.dumps({'episode':'assets/episode.json','audio':{'src':'assets/silence.wav'}})+'\n',encoding='utf-8')
        (tmp/'assets/timing.json').write_text('{"version":1,"fps":30,"lines":{}}\n',encoding='utf-8')
        with wave.open(str(tmp/'assets/silence.wav'),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000)
            # Provisional one-second silent clock: deliver_scene replaces this with
            # an exact-length track only after native compilation succeeds.
            f.writeframesraw(b'\x00'*(8000*2))
        page='''<!doctype html><html lang="es"><meta charset="utf-8"><script src="/api/v1/explainer/files/_tools/player/finish-cards/bootstrap.js" data-design="vida-en-escena"></script><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#e8ded0}body{display:grid;place-items:center}canvas{display:block;object-fit:contain}[hidden]{display:none}</style><body><audio preload="auto"></audio><canvas data-vida aria-label="Vida en Escena"></canvas><button id="play" hidden>Play</button><p id="status" hidden></p><script type="module" src="/api/v1/explainer/files/bundled/node_action/vida-en-escena/_vida/player.js"></script></body></html>'''
        (tmp/'index.html').write_text(page,encoding='utf-8')
        _rename_noreplace(tmp,root)
    finally:
        if tmp.exists():shutil.rmtree(tmp)
