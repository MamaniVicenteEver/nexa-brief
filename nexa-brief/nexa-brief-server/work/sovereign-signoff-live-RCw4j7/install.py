"""Install the scoped edit if the files still match the inspected production."""
import argparse
import os
import stat
import tempfile
from pathlib import Path


def pairs(role, templates, profile):
    demo = templates / 'node_visual/sovereign-reel'
    if role == 'engine':
        names = ('core/math.js', 'core/renderer.js', 'schema/scene.schema.json')
        return [(Path(name), demo / '_engine' / name) for name in names]
    scenes = [
        (Path('scenes/sovereign-reel.json'), demo / 'assets/scene.json'),
        (Path('scenes/sovereign-usa.json'), profile / 'productions/node_visual/sovereign-usa/assets/scene.json'),
    ]
    return scenes[:1] if role == 'demo' else scenes


def replace(path, payload):
    original = path.stat()
    file, temp = tempfile.mkstemp(prefix='.sovereign-', dir=path.parent)
    temp = Path(temp)
    try:
        with os.fdopen(file, 'wb') as out:
            out.write(payload)
            os.fchmod(out.fileno(), stat.S_IMODE(original.st_mode))
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def install(args):
    changes = []
    source, dest = ('candidate', 'baseline') if args.mode == 'restore' else ('baseline', 'candidate')
    for relative, target in pairs(args.role, args.templates, args.profile):
        previous = (args.stage / source / relative).read_bytes()
        next_bytes = (args.stage / dest / relative).read_bytes()
        if target != target.resolve() or target.stat().st_dev != args.device:
            raise ValueError(f'Ruta no canónica en el SSD: {target}')
        current = target.read_bytes()
        if current == next_bytes:
            continue
        if current != previous:
            raise ValueError(f'Cambios concurrentes en {target}')
        if not os.access(target.parent, os.W_OK):
            raise PermissionError(target.parent)
        changes.append((target, previous, next_bytes))
    if args.mode == 'check':
        print(f'{args.role}: {len(changes)} archivos verificados')
        return
    applied = []
    try:
        for target, previous, next_bytes in changes:
            if target.read_bytes() != previous:
                raise ValueError(f'Cambios concurrentes en {target}')
            replace(target, next_bytes)
            applied.append((target, previous, next_bytes))
    except BaseException:
        for target, previous, next_bytes in reversed(applied):
            if target.read_bytes() == next_bytes:
                replace(target, previous)
        raise
    print(f'{args.role}: {len(applied)} archivos actualizados')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    parser.add_argument('templates', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('device', type=int)
    parser.add_argument('role', choices=('engine', 'scenes', 'demo'))
    parser.add_argument('mode', choices=('check', 'apply', 'restore'))
    install(parser.parse_args())
