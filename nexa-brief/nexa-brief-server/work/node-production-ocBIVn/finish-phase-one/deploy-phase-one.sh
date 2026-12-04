#!/usr/bin/env bash
set -euo pipefail

project=$1
stage=$2
compose_override=$3
profile=$4
server=$project/nexa-brief-server
api=nexa-brief-api-1
web=nexa-brief-web-1

assert_idle() {
    curl -fsS --max-time 15 'http://127.0.0.1:8002/api/v1/explainer/jobs?active=true' |
        python3 -c 'import json,sys; value=json.load(sys.stdin); assert type(value) is list and not value'
    curl -fsS --max-time 15 'http://127.0.0.1:8002/api/v1/explainer/productions' |
        python3 -c 'import json,sys; value=json.load(sys.stdin); assert type(value) is list and all(j.get("state",j.get("status")) in {"ready","failed","incomplete","done","cancelled"} for j in value)'
}

assert_idle
test "$(stat -c %d "$server")" = "$(stat -c %d "$stage")"
test -r "$compose_override"
docker stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}' "$api" "$web"

python3 "$stage/apply-stage.py" "$stage" "$project" nexa-brief-server apply
python3 "$stage/apply-stage.py" "$stage" "$server" indexes check
actor_stage=$(docker exec "$api" mktemp -d /tmp/nexa-indexes-XXXXXX)
docker cp "$stage/apply-stage.py" "$api:$actor_stage/apply-stage.py"
docker cp "$stage/indexes-snapshot.json" "$api:$actor_stage/indexes-snapshot.json"
docker exec "$api" /app/.venv/bin/python "$actor_stage/apply-stage.py" "$actor_stage" "$profile" indexes check

context=$(mktemp -d "$stage/api-context-XXXXXX")
mkdir -p "$context/src"
for source in "$stage/candidate/nexa-brief-server/src"/*; do
    if [[ $(basename "$source") != templates ]]; then cp -a "$source" "$context/src/"; fi
done
old_api=$(docker inspect --format '{{.Image}}' "$api")
old_web=$(docker inspect --format '{{.Image}}' "$web")
docker image tag "$old_api" nexa-brief-api:before-native-recording
if docker image inspect "$old_web" >/dev/null 2>&1; then
    docker image tag "$old_web" nexa-brief-web:before-native-recording
fi
printf 'FROM nexa-brief-api:before-native-recording\nCOPY --chown=10001:10001 src/ /app/src/\n' > "$context/Dockerfile"
docker build --pull=false -q -t nexa-brief-api:native-recording "$context"

assert_idle
python3 "$stage/apply-stage.py" "$stage" "$server" indexes apply
docker exec "$api" /app/.venv/bin/python "$actor_stage/apply-stage.py" "$actor_stage" "$profile" indexes apply
docker image tag nexa-brief-api:native-recording nexa-brief-api:latest
cd "$project"
docker compose -p nexa-brief -f docker-compose.yml -f docker-compose.override.yml -f "$compose_override" \
    up -d --no-deps --no-build --wait --wait-timeout 150 api web
docker stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}' "$api" "$web"
