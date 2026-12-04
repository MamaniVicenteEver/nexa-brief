"""Run the existing Sovereign compiler without browser, media fetch or rendering."""
import json
import math
import subprocess
from pathlib import Path

_PROGRAM = r'''import {readFile} from 'node:fs/promises';import {pathToFileURL} from 'node:url';
const path=process.argv[1];const m=await import(pathToFileURL(path+'/core/renderer.js'));
const catalog=JSON.parse(await readFile(path+'/catalog.json','utf8'));
const palettes=JSON.parse(await readFile(path+'/presets/palettes.json','utf8'));
let text='';for await(const chunk of process.stdin)text+=chunk;
const result=m.compileScene(JSON.parse(text),{catalog,palettes});
console.log(JSON.stringify({duration:result.duration,warnings:result.warnings}));'''


def validate_compilation(templates: Path, scene: dict) -> None:
    engine=templates/'node_visual/sovereign-reel/_engine'
    if engine.is_symlink() or not (engine/'core/renderer.js').is_file():raise ValueError('Sovereign engine unavailable')
    payload=json.dumps(scene,ensure_ascii=False,allow_nan=False)
    if len(payload.encode('utf-8'))>400_000:raise ValueError('Scene too large')
    try:
        p=subprocess.run(['node','--input-type=module','-e',_PROGRAM,str(engine)],input=payload,
                         text=True,capture_output=True,check=False,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as exc:raise ValueError('Compiler unavailable') from exc
    if p.returncode:raise ValueError('Native compiler rejected the scene')
    try: report=json.loads(p.stdout.splitlines()[-1])
    except (ValueError,IndexError) as exc:raise ValueError('Invalid compiler response') from exc
    duration=report.get('duration')
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0 or report.get('warnings'):
        raise ValueError('Native compiler reported an invalid scene')
