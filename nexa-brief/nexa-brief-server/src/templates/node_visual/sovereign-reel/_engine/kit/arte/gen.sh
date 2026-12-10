#!/bin/bash
# Sovereign · genera las láminas de un video con Codex (herramienta nativa image_gen) desde work/arte/specs.json.
# Uso: gen.sh <carpeta-del-video> [id ...]      Sin ids: genera las piezas que aún no están en work/arte/raw/.
# Variables: HOST (alias ssh del servidor donde vive el video; vacío = esta máquina), CODEX, MODEL (gpt-6.1-terra),
#            EFFORT (high), JOBS (4 en paralelo).
# Cada imagen se toma SOLO de la carpeta de su sesión de Codex (thread_id del primer evento JSON) y se guarda como
# <video>/work/arte/raw/<id>.png; el registro de Codex queda en work/arte/logs/<id>.jsonl. Nada se copia a otro sitio.
# specs.json: {"styles": {nombre: texto}, "items": {id: {"size": "1672x941", "subject": "...", "style"?: nombre, "chroma"?: true}}}
# Las piezas con "chroma" salen sobre verde #00FF00 y se recortan después con tools/prep_art.py --key.
set -u
unset OPENAI_API_KEY CODEX_API_KEY OPENAI_BASE_URL
CODEX="${CODEX:-$(command -v codex || echo /usr/lib/chatgpt/resources/codex)}"
MODEL="${MODEL:-gpt-6.1-terra}"; EFFORT="${EFFORT:-high}"; JOBS="${JOBS:-4}"; HOST="${HOST:-}"
PROD="${1:?carpeta del video}"; shift
run() { if [[ -n "$HOST" ]]; then ssh "$HOST" "$1"; else bash -c "$1"; fi; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
run "cat '$PROD/work/arte/specs.json'" > "$TMP/specs.json" || exit 1
run "cat '$PROD/work/arte/estilo.txt'" > "$TMP/estilo.txt" || exit 1
run "mkdir -p '$PROD/work/arte/raw' '$PROD/work/arte/logs'"
if [[ $# -gt 0 ]]; then IDS=("$@"); else
  HAVE="$(run "ls '$PROD/work/arte/raw'")"
  mapfile -t IDS < <(HAVE="$HAVE" python3 -c 'import json,os;h=set(os.environ["HAVE"].split());[print(k) for k in json.load(open("'"$TMP"'/specs.json"))["items"] if k+".png" not in h]')
fi
echo "Piezas: ${#IDS[@]} (${IDS[*]})"
gen_one() {
  local ID="$1" PROMPT TID IMG
  PROMPT="$(python3 - "$TMP" "$ID" <<'PY'
import json, sys
tmp, i = sys.argv[1], sys.argv[2]
d = json.load(open(f"{tmp}/specs.json")); it = d["items"][i]
style = d["styles"].get(it.get("style", ""), "") or open(f"{tmp}/estilo.txt").read().strip()
print(f"Genera UNA imagen con tu herramienta nativa de generación de imágenes (una sola llamada), formato {it['size']} píxeles, "
      f"proporción 16:9 apaisada, con este brief visual:\n\nEstilo: {style}\n\nSujeto: {it['subject']}\n\n"
      "No copies, no modifiques ni proceses la imagen; no escribas código; no uses API ni claves; no crees subagentes; "
      "no toques ningún archivo. Cuando la herramienta termine, responde solo: listo.")
PY
)"
  "$CODEX" exec --json -m "$MODEL" -c model_reasoning_effort="$EFFORT" -s read-only --skip-git-repo-check -C "$TMP" "$PROMPT" < /dev/null > "$TMP/$ID.jsonl" 2> "$TMP/$ID.err"
  TID="$(grep -m1 -o '"thread_id":"[^"]*"' "$TMP/$ID.jsonl" | cut -d'"' -f4)"
  IMG="$(ls -t "$HOME/.codex/generated_images/$TID"/*.png 2>/dev/null | head -1)"
  if [[ -n "$TID" && -f "$IMG" ]]; then
    if [[ -n "$HOST" ]]; then ssh "$HOST" "cat > '$PROD/work/arte/raw/$ID.png'" < "$IMG"; ssh "$HOST" "cat > '$PROD/work/arte/logs/$ID.jsonl'" < "$TMP/$ID.jsonl"
    else cp "$IMG" "$PROD/work/arte/raw/$ID.png"; cp "$TMP/$ID.jsonl" "$PROD/work/arte/logs/$ID.jsonl"; fi
    echo "OK $ID $TID"
  else echo "FALLO $ID thread=$TID $(tail -c 300 "$TMP/$ID.err" | tr '\n' ' ')"; fi
}
export -f gen_one run; export TMP CODEX MODEL EFFORT HOST PROD
printf '%s\n' "${IDS[@]}" | xargs -P "$JOBS" -I{} bash -c 'gen_one "$1"' _ {}
