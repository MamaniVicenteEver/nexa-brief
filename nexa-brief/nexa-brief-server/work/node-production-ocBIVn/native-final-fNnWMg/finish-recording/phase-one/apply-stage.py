"""Apply the staged files only where their original bytes still match."""

import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


TAG = b'<script src="/api/v1/explainer/files/_tools/player/finish-cards/bootstrap.js"></script>'
VIDA_LEGACY = b'/api/v1/explainer/files/sandbox/nodeaction/_vida/player.js'
VIDA_CANONICAL = b'/api/v1/explainer/files/bundled/node_action/vida-en-escena/_vida/player.js'


def update(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    fd, name = tempfile.mkstemp(prefix='.nexa-install-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), mode)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def sources(stage, root, role):
    base = stage / 'candidate' / role
    for source in sorted(p for p in base.rglob('*') if p.is_file()):
        rel = source.relative_to(base)
        target = root / role / rel
        baseline = stage / 'baseline' / role / rel
        previous = stage / 'previous' / role / rel
        if any(p.is_symlink() for p in (target, *target.parents) if p.is_relative_to(root)):
            raise ValueError(f'Ruta con enlace simbólico: {target}')
        actual = target.read_bytes() if target.is_file() else None
        candidate = source.read_bytes()
        before = baseline.read_bytes() if baseline.is_file() else None
        if actual == candidate:
            continue
        if actual != before and (not previous.is_file() or actual != previous.read_bytes()):
            raise ValueError(f'Hay cambios ajenos en {rel}')
        yield target, candidate


def indexes(entries, root):
    for entry in entries:
        target = Path(entry['file'])
        if not target.is_absolute() or not target.is_relative_to(root) or target.name != 'index.html':
            continue
        if target != target.resolve():
            raise ValueError(f'Ruta con enlace simbólico: {target}')
        source = target.read_bytes()
        if TAG in source:
            if target.parent.name in {'vida-en-escena', 'vida-en-escena-heladeria'} and VIDA_LEGACY in source:
                original = source.replace(TAG, b'', 1)
                if hashlib.sha256(original).hexdigest() != entry['sha256'] or source.count(VIDA_LEGACY) != 1:
                    raise ValueError(f'Cambió el motor de la entrada: {target}')
                yield target, source.replace(VIDA_LEGACY, VIDA_CANONICAL, 1)
            continue
        if hashlib.sha256(source).hexdigest() != entry['sha256']:
            raise ValueError(f'Cambió el index original: {target}')
        if source.count(b'<head>') == 1:
            yield target, source.replace(b'<head>', b'<head>' + TAG, 1)
        elif target.parent.name == 'promo-silhouette-campana' and source.count(b'<html lang="es">') == 1:
            yield target, source.replace(b'<html lang="es">', b'<html lang="es"><head>' + TAG + b'</head>', 1)
        else:
            raise ValueError(f'No se reconoce el encabezado de {target}')


if __name__ == '__main__':
    stage, root, role, mode = sys.argv[1:]
    stage, root = Path(stage), Path(root)
    if role == 'indexes':
        changes = list(indexes(json.loads((stage / 'indexes-snapshot.json').read_text()), root))
    elif role in {'nexa-brief-server', 'nexa-brief-web', 'nexa-render-mcp'}:
        changes = list(sources(stage, root, role))
    else:
        raise SystemExit('Sección no autorizada')
    if mode == 'apply':
        for target, data in changes:
            update(target, data)
    print(f'{role}: {len(changes)} archivos {"aplicados" if mode == "apply" else "comprobados"}', flush=True)
