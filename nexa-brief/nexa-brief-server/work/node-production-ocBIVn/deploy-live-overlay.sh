#!/usr/bin/env bash
set -euo pipefail

server=$1
gateway=$2
stage=$3
override=$4
api=nexa-brief-api-1
mcp=nexabrief-render-mcp
test -r "$override"

assert_idle() {
    curl -fsS --max-time 20 'http://127.0.0.1:8002/api/v1/explainer/jobs?active=true' |
        python3 -c 'import json,sys; jobs=json.load(sys.stdin); assert isinstance(jobs,list) and not jobs'
    curl -fsS --max-time 20 'http://127.0.0.1:8002/api/v1/explainer/productions' |
        python3 -c 'import json,sys; jobs=json.load(sys.stdin); assert isinstance(jobs,list) and all(j.get("state",j.get("status")) in {"ready","failed","incomplete","done","cancelled"} for j in jobs)'
}

assert_idle
context=$(mktemp -d "$stage/runtime-overlay-XXXXXX")
mkdir -p "$context/api" "$context/mcp"
api_files=(
    src/adapters/showcase/catalog_navigation.py src/adapters/showcase/preview_availability.py
    src/core/agent/design_context.py src/presentation/api/routers/agente.py
    src/presentation/api/routers/explainer.py src/skills/explainer/categories/node_action.json
    src/skills/explainer/categories/node_visual.json
)

for file in "${api_files[@]}"; do install -D -m 644 "$server/$file" "$context/api/$file"; done
for category in nodeaction nodevisual; do
    install -d "$context/api/src/designs/$category"
    cp -a "$server/src/designs/$category/." "$context/api/src/designs/$category/"
done
for file in src/tools/v2.py src/gateway/backend_client.py; do
    install -D -m 644 "$gateway/$file" "$context/mcp/$file"
done

api_base=$(docker inspect --format '{{.Image}}' "$api")
mcp_base=$(docker inspect --format '{{.Image}}' "$mcp")
docker image tag "$api_base" nexa-brief-api:node-production-base
docker image tag "$mcp_base" nexabrief-render-mcp:node-production-base
printf 'FROM nexa-brief-api:node-production-base\nCOPY --chown=10001:10001 src/ /app/src/\n' > "$context/api/Dockerfile"
printf 'FROM nexabrief-render-mcp:node-production-base\nCOPY --chown=1000:999 src/ /app/src/\n' > "$context/mcp/Dockerfile"
docker build --pull=false -q -t nexa-brief-api:node-production "$context/api"
docker build --pull=false -q -t nexabrief-render-mcp:node-production "$context/mcp"

assert_idle
docker image tag nexa-brief-api:node-production nexa-brief-api:latest
docker image tag nexabrief-render-mcp:node-production nexabrief-render-mcp:latest
cd "$server/.."
docker compose -p nexa-brief -f docker-compose.yml -f docker-compose.override.yml -f "$override" \
    up -d --no-deps --no-build --wait --wait-timeout 150 api
cd "$gateway"
docker compose up -d --no-deps --no-build --wait --wait-timeout 120 mcp
