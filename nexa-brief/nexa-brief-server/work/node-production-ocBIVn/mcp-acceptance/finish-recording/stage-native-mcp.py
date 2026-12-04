"""Materialize MCP patches from the exact installed source into the SSD staging directory."""

import re
import shutil
import subprocess
import sys
from pathlib import Path


def apply(stage, role, project, patches):
    baseline = stage / 'baseline' / role
    destination = stage / 'candidate' / role
    destination.mkdir(parents=True, exist_ok=True)
    outputs = set()
    for patch in patches:
        source = patch.read_text()
        names = {path for path in re.findall(r'^(?:--- a|\+\+\+ b)/([^\s]+)$', source, flags=re.M)}
        for relative in names - outputs:
            file = project / relative
            if not file.is_relative_to(project) or '..' in Path(relative).parts or file.is_symlink():
                raise ValueError(f'Ruta no válida de parche: {relative}')
            if file.is_file():
                for root in (baseline, destination):
                    target = root / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file, target)
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-i', str(patch)], cwd=destination, check=True)
        outputs.update(names)
    return sorted(outputs)


if __name__ == '__main__':
    stage, project, gateway, bundle = map(Path, sys.argv[1:5])
    api = apply(stage, 'nexa-brief-server', project / 'nexa-brief-server',
                [bundle / 'backend.patch', bundle / 'enable-after-validation.patch'])
    mcp = apply(stage, 'nexa-render-mcp', gateway, [bundle / 'gateway.patch'])
    print(f'{len(api)} archivos de API y {len(mcp)} de MCP preparados en staging')
