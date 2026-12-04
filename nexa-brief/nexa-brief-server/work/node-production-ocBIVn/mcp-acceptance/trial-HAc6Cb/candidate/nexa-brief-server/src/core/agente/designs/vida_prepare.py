"""Validate and compile a Vida action episode with synthetic silence, no dialogue."""
from __future__ import annotations
import copy
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path
from .native_asset_plan import _safe_strings
from .native_scene_preflight import validate

_COMPILE = r'''import {pathToFileURL} from 'node:url';
const m=await import(pathToFileURL(process.argv[1]));
const c=await m.loadEpisode(process.argv[2],{images:false});
console.log(JSON.stringify({duration:c.duration,scenes:c.scenes.map(s=>({id:s.id,start:s.t0,end:s.t1}))}));'''


def _no_speech(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if key == 'say': raise ValueError('Dialog requires real voice and timing')
            _no_speech(item)
    elif isinstance(value,list):
        for item in value:_no_speech(item)


def prepare(templates: Path, root: Path, video_id: str, episode: dict) -> tuple[dict,dict]:
    if not isinstance(episode,dict):raise ValueError('Invalid episode')
    if not isinstance(video_id,str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',video_id):
        raise ValueError('Invalid episode identity')
    try:
        encoded=json.dumps(episode,ensure_ascii=False,allow_nan=False,separators=(',', ':')).encode('utf-8')
    except (TypeError,ValueError,RecursionError) as exc:
        raise ValueError('Invalid episode data') from exc
    if len(encoded)>2_000_000:raise ValueError('Episode exceeds size limit')
    if not isinstance(episode.get('scenes'),list) or len(episode['scenes'])>100:
        raise ValueError('Invalid scene count')
    episode=copy.deepcopy(episode)
    # Paths and timing are owned by this backend, never supplied by the caller.
    if episode.get('resources') not in (None,{}):raise ValueError('External resource paths are forbidden')
    if episode.get('script'):raise ValueError('Dialog is not available in silent mode')
    _no_speech(episode);_safe_strings(episode)
    episode['id']=video_id
    episode['resources']={'timing':'timing.json','audioBase':'.','dialogue':'silence.wav'}
    if not validate(templates,'vida-en-escena',episode)['valid']:raise ValueError('Invalid episode schema')
    engine=templates/'node_action/vida-en-escena/_vida/tools/runtime.mjs'
    work=root/'work'
    if not engine.is_file() or work.is_symlink() or not work.is_dir():raise ValueError('Engine unavailable')
    with tempfile.TemporaryDirectory(prefix='.vida-check-',dir=work) as d:
        temp=Path(d)
        (temp/'episode.json').write_text(json.dumps(episode,ensure_ascii=False,allow_nan=False),encoding='utf-8')
        (temp/'timing.json').write_text('{"version":1,"fps":30,"lines":{}}',encoding='utf-8')
        try:
            proc=subprocess.run(['node','--input-type=module','-e',_COMPILE,str(engine),str(temp/'episode.json')],
                                capture_output=True,text=True,timeout=60,check=False)
        except (subprocess.TimeoutExpired,OSError) as exc:raise ValueError('Native compiler unavailable') from exc
        if proc.returncode:raise ValueError('Native compiler rejected episode')
        try: compiled=json.loads(proc.stdout.splitlines()[-1])
        except (ValueError,IndexError) as exc:raise ValueError('Invalid compiler result') from exc
    duration=compiled.get('duration')
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 0<duration<=600:
        raise ValueError('Invalid episode duration')
    scenes=compiled.get('scenes')
    if not isinstance(scenes,list) or not scenes:
        raise ValueError('Missing compiled scenes')
    seen=set(); previous=0.0
    for scene in scenes:
        if not isinstance(scene,dict): raise ValueError('Invalid compiled scene')
        ident=scene.get('id'); start=scene.get('start'); end=scene.get('end')
        if not isinstance(ident,str) or not ident or ident in seen: raise ValueError('Invalid compiled scene identity')
        if any(isinstance(t,bool) or not isinstance(t,(int,float)) or not math.isfinite(t) for t in (start,end)):
            raise ValueError('Invalid compiled scene time')
        if start < previous - 1e-6 or end <= start or end > duration + 1e-6:
            raise ValueError('Invalid compiled scene bounds')
        seen.add(ident); previous=end
    return episode,compiled
