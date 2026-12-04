#!/usr/bin/env bash
set -euo pipefail

stage=$1
api=nexa-brief-api-1
gateway=nexabrief-render-mcp
context=$(mktemp -d "$stage/image-context-XXXXXX")
mkdir -p "$context/api" "$context/gateway"
cp -a "$stage/candidate/nexa-brief-server/src" "$context/api/src"
cp -a "$stage/candidate/nexa-render-mcp/src" "$context/gateway/src"

api_base=$(docker inspect --format '{{.Image}}' "$api")
gateway_base=$(docker inspect --format '{{.Image}}' "$gateway")
docker exec "$api" /app/.venv/bin/python -c 'from importlib.metadata import version; print(version("jsonschema"))'
docker image tag "$api_base" nexa-brief-api:before-native-mcp
docker image tag "$gateway_base" nexabrief-render-mcp:before-native-mcp
printf 'FROM nexa-brief-api:before-native-mcp\nCOPY --chown=10001:10001 src/ /app/src/\n' > "$context/api/Dockerfile"
printf 'FROM nexabrief-render-mcp:before-native-mcp\nCOPY --chown=1000:999 src/ /app/src/\n' > "$context/gateway/Dockerfile"
docker build --pull=false -q -t nexa-brief-api:native-mcp-candidate "$context/api"
docker build --pull=false -q -t nexabrief-render-mcp:native-mcp-candidate "$context/gateway"
