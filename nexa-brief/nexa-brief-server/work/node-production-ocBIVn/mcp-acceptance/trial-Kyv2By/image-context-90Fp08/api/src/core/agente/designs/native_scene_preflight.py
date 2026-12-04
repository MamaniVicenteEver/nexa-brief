"""Pure, side-effect-free native scene preflight; not a producer or authorization.

Call with trusted packaged templates root and a JSON-compatible in-memory scene.
The result must not be used as proof of media availability, review or readiness.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
from jsonschema import Draft202012Validator

_SCHEMAS = {
    'vida-en-escena': ('node_action','vida-en-escena','_vida','schema','episode.schema.json'),
    'promo-silhouette': ('node_visual','promo-silhouette','schema','timeline.schema.json'),
    'sovereign-reel': ('node_visual','sovereign-reel','_engine','schema','scene.schema.json'),
}


def _schema(templates: Path, design: str) -> dict:
    if design not in _SCHEMAS:
        raise ValueError('Unsupported design')
    path = templates
    if path.is_symlink():
        raise ValueError('Invalid schema root')
    for part in _SCHEMAS[design]:
        path = path / part
        if path.is_symlink():
            raise ValueError('Invalid schema path')
    schema = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(schema, dict):
        raise ValueError('Invalid schema')
    # External references could trigger a network request; only local fragments are valid.
    def check(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if k in ('$ref', '$dynamicRef') and (not isinstance(v, str) or not v.startswith('#/')):
                    raise ValueError('External schema reference')
                check(v)
        elif isinstance(value, list):
            for v in value: check(v)
    check(schema)
    Draft202012Validator.check_schema(schema)
    return schema


def validate(templates: Path, design: str, scene: dict) -> dict:
    if not isinstance(scene, dict):
        return {'valid': False, 'issues': [{'field': '$', 'issue': 'Expected an object'}]}
    validator = Draft202012Validator(_schema(templates, design))
    errors = list(validator.iter_errors(scene))
    issues = [{'field': '.'.join(str(v) for v in error.absolute_path) or '$',
               'issue': 'Does not satisfy the scene schema'} for error in errors[:50]]
    if issues:
        return {'valid': False, 'issues': issues}
    if design == 'vida-en-escena':
        return {'valid': True, 'issues': []}  # Native compiler validates timing and semantics separately.
    duration = scene['duration']
    if isinstance(duration, bool) or not math.isfinite(duration):
        return {'valid': False, 'issues':[{'field':'duration','issue':'Duration must be finite'}]}
    collections = [('scenes','start','end'),('credits','start','end')] if design == 'promo-silhouette' else [('shots','t0','t1'),('transitions','t0','t1')]
    for key, start, end in collections:
        ids = set()
        for i, row in enumerate(scene.get(key, [])):
            a, b = row[start], row[end]
            if not (math.isfinite(a) and math.isfinite(b) and 0 <= a < b <= duration):
                issues.append({'field':f'{key}.{i}', 'issue':'Timing must be finite, ordered and within duration'})
            if key in ('scenes','shots'):
                ident = row['id']
                if ident in ids: issues.append({'field':f'{key}.{i}.id','issue':'Duplicate ID'})
                ids.add(ident)
    return {'valid': not issues, 'issues': issues[:50]}
