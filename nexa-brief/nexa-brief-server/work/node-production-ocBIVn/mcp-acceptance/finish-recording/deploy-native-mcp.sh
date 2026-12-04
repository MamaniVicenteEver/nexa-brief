#!/usr/bin/env bash
set -euo pipefail

project=$1
gateway=$2
stage=$3
tools=$4
override=$5

idle() {
    curl -fsS --max-time 15 'http://127.0.0.1:8002/api/v1/explainer/jobs?active=true' |
        python3 -c 'import json,sys; assert json.load(sys.stdin)==[]'
    curl -fsS --max-time 15 'http://127.0.0.1:8002/api/v1/explainer/productions' |
        python3 -c 'import json,sys; assert all(j.get("state",j.get("status")) in {"ready","failed","incomplete","done","cancelled"} for j in json.load(sys.stdin))'
}

test "$(stat -c %d "$stage")" = "$(stat -c %d "$project")"
test -f "$stage/accepted"
diff -q "$stage/accepted" <(docker image inspect --format '{{.Id}}' nexa-brief-api:native-mcp-candidate nexabrief-render-mcp:native-mcp-candidate)
idle
python3 "$tools/apply-stage.py" "$stage" "$project" nexa-brief-server check
python3 "$tools/apply-stage.py" "$stage" "$(dirname "$gateway")" nexa-render-mcp check
python3 "$tools/apply-stage.py" "$stage" "$project" nexa-brief-server apply
python3 "$tools/apply-stage.py" "$stage" "$(dirname "$gateway")" nexa-render-mcp apply

docker image tag nexa-brief-api:native-mcp-candidate nexa-brief-api:latest
docker image tag nexabrief-render-mcp:native-mcp-candidate nexabrief-render-mcp:latest
cd "$project"
docker compose -p nexa-brief -f docker-compose.yml -f docker-compose.override.yml -f "$override" \
    up -d --no-deps --no-build --wait --wait-timeout 150 api
cd "$gateway"
docker compose up -d --no-deps --no-build --wait --wait-timeout 90 mcp
