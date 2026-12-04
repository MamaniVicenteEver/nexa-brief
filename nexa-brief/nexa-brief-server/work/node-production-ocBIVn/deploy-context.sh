#!/usr/bin/env bash
set -euo pipefail

server=$1
gateway=$2
stage=$3
api=nexa-brief-api-1
mcp=nexabrief-render-mcp

api_files=(src/presentation/api/routers/agente.py src/presentation/api/routers/explainer.py src/adapters/showcase/preview_availability.py)
mcp_files=(src/tools/v2.py src/gateway/backend_client.py)

assert_running_source_matches() {
    local base=$1 container=$2 file running local_source
    shift 2
    for file in "$@"; do
        running=$(docker exec "$container" sha256sum "/app/$file" | cut -d ' ' -f 1)
        local_source=$(sha256sum "$base/$file" | cut -d ' ' -f 1)
        if [[ "$running" != "$local_source" ]]; then
            printf 'Hay versiones distintas de %s en %s y su checkout\n' "$file" "$container" >&2
            return 1
        fi
    done
}

assert_no_video_work() {
    local port=$1
    curl -fsS --max-time 20 "http://127.0.0.1:${port}/api/v1/explainer/jobs?active=true" |
        python3 -c 'import json,sys; jobs=json.load(sys.stdin); assert isinstance(jobs,list) and not jobs, "Hay grabaciones activas"'
    curl -fsS --max-time 20 "http://127.0.0.1:${port}/api/v1/explainer/productions" |
        python3 -c 'import json,sys; jobs=json.load(sys.stdin); assert isinstance(jobs,list) and all(j.get("state",j.get("status")) in {"ready","failed","incomplete","done","cancelled"} for j in jobs), "Hay producciones activas"'
}

assert_no_video_work 8002
assert_running_source_matches "$server" "$api" "${api_files[@]}"
assert_running_source_matches "$gateway" "$mcp" "${mcp_files[@]}"
test ! -e "$server/src/core/agent/design_context.py"
patch --dry-run -d "$server/src" -p1 < "$stage/backend/live-showcase.patch"
patch --dry-run -d "$server/src" -p1 < "$stage/mcp-context/patches/backend-router.patch"
patch --dry-run -d "$gateway/src" -p1 < "$stage/mcp-context/patches/gateway-allowlist.patch"
patch --dry-run -d "$gateway/src" -p1 < "$stage/mcp-context/patches/gateway-v2.patch"

install -m 664 "$stage/mcp-context/src/core/agent/design_context.py" "$server/src/core/agent/design_context.py"
patch -d "$server/src" -p1 < "$stage/backend/live-showcase.patch"
patch -d "$server/src" -p1 < "$stage/mcp-context/patches/backend-router.patch"
patch -d "$gateway/src" -p1 < "$stage/mcp-context/patches/gateway-allowlist.patch"
patch -d "$gateway/src" -p1 < "$stage/mcp-context/patches/gateway-v2.patch"

for file in "${api_files[@]}" src/core/agent/design_context.py; do
    docker cp "$server/$file" "$api:/app/$file"
done
for category in nodeaction nodevisual; do
    docker cp "$server/src/designs/$category/." "$api:/app/src/designs/$category"
done
for file in "${mcp_files[@]}"; do
    docker cp "$gateway/$file" "$mcp:/app/$file"
done

python3 - "$server/src/templates/node_visual/promo-silhouette/data/config.json" <<'PY'
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import sys

file = Path(sys.argv[1])
data = json.loads(file.read_text())
base = '/api/v1/explainer/stencil-library/'
data['library'].update(base=base, catalog=base + 'nodevisual-sil-catalog/file')
with NamedTemporaryFile(mode='w', encoding='utf-8', dir=file.parent, delete=False) as output:
    json.dump(data, output, ensure_ascii=False, indent=2)
    output.write('\n')
    os.fchmod(output.fileno(), file.stat().st_mode & 0o777)
    name = output.name
os.replace(name, file)
PY

assert_no_video_work 8002
docker restart "$api"
for ((n=0; n<20; n++)); do
    if curl -fsS --max-time 2 http://127.0.0.1:8002/api/v1/categories/node_visual >/dev/null 2>&1; then break; fi
    sleep 1
done
curl -fsS --max-time 6 http://127.0.0.1:8002/api/v1/categories/node_visual >/dev/null
docker restart "$mcp"
