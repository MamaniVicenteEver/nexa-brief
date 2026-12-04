"""Add a direct dependency using the jsonschema version already pinned in uv.lock."""

import sys
from pathlib import Path
import tomllib


path = Path(sys.argv[1])
original = path.read_text(encoding='utf-8')
packages = tomllib.loads(original)['package']
package = next(row for row in packages if row['name'] == 'jsonschema')
if not (4, 23) <= tuple(map(int, package['version'].split('.')[:2])) < (5, 0):
    raise SystemExit('La versión fijada no cumple jsonschema>=4.23,<5')

header = '[[package]]\nname = "nexa-brief"\n'
left, separator, remainder = original.partition(header)
if not separator:
    raise SystemExit('No aparece el paquete del servidor en el lock')
core, separator, right = remainder.partition('[[package]]')
for anchor, line in [
    ('    { name = "httpx" },\n', '    { name = "jsonschema" },\n'),
    ('    { name = "httpx", specifier = ">=0.28.1" },\n', '    { name = "jsonschema", specifier = ">=4.23,<5" },\n'),
]:
    if line not in core:
        if core.count(anchor) != 1:
            raise SystemExit('No se reconoce el orden de dependencias del lock')
        core = core.replace(anchor, anchor + line, 1)
updated = left + header + core + separator + right
root = next(row for row in tomllib.loads(updated)['package'] if row['name'] == 'nexa-brief')
assert any(item['name'] == 'jsonschema' for item in root['dependencies'])
assert {'name': 'jsonschema', 'specifier': '>=4.23,<5'} in root['metadata']['requires-dist']
path.write_text(updated, encoding='utf-8')
