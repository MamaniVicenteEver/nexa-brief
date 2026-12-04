"""Shared short-script validation for external native visual designs."""
import math
import re
from src.core.agente import flow

_ID=re.compile(r'^[a-z][a-z0-9_]{1,29}$')
_FACT=re.compile(r'^fact-[a-zA-Z0-9_-]{1,64}$')
_CLAIM=re.compile(r'^[A-Z][A-Z0-9_-]{0,15}$')
_TEXT={'text':2500,'act':30,'tone':80,'on_screen_question':120,'delivery_note':240,'chapter':120,'visual_intent':300}


def validate(segments):
    if not isinstance(segments,list) or not 1 <= len(segments) <= 150:
        raise flow.StageError([{'campo':'segmentos','problema':'provide 1–150 script segments'}])
    allowed=set(_TEXT)|{'id','intensity','fact_ids','claim_ids','loop'}
    clean=[];seen=set()
    for row in segments:
        if not isinstance(row,dict) or set(row)-allowed or not isinstance(row.get('id'),str) or not _ID.fullmatch(row['id']) or row['id'] in seen:
            raise flow.StageError([{'campo':'segmentos','problema':'invalid or duplicate segment'}])
        seen.add(row['id']); out={'id':row['id']}
        for key,limit in _TEXT.items():
            value=row.get(key)
            if value is not None:
                out[key]=flow.clean(value,key,max_len=limit)
        if not out.get('text'): raise flow.StageError([{'campo':'segmentos.text','problema':'text is required'}])
        if row.get('intensity') is not None:
            value=row['intensity']
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=1:
                raise flow.StageError([{'campo':'segmentos.intensity','problema':'invalid intensity'}])
            out['intensity']=value
        for key,pattern in [('fact_ids',_FACT),('claim_ids',_CLAIM)]:
            value=row.get(key)
            if value is not None:
                if not isinstance(value,list) or len(value)>50 or any(not isinstance(x,str) or not pattern.fullmatch(x) for x in value):
                    raise flow.StageError([{'campo':'segmentos.'+key,'problema':'invalid identifiers'}])
                out[key]=list(value)
        if row.get('loop') is not None:
            if row['loop'] not in {'abre','cierra','ninguno'}:raise flow.StageError([{'campo':'segmentos.loop','problema':'invalid loop'}])
            out['loop']=row['loop']
        clean.append(out)
    return clean
