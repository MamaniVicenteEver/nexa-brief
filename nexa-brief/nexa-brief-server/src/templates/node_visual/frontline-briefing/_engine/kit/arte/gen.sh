#!/bin/bash
# gen.sh <id> [carpeta-salida]
# Genera UNA lámina con Codex local (image_gen nativo), una sesión por imagen; la imagen se toma de la carpeta de ESA sesión.
# - Lotes: LOTES.json de esta carpeta, o el de un video con LOTES=/ruta/LOTES.json (mismo formato: lotes.<id> = {style, size, subject}).
# - Estilos: ESTILO-<style>.txt de esta carpeta.
# - Salida: <carpeta-salida>/raw/<id>.png y <carpeta-salida>/logs/ (por defecto ./arte-out). Luego: tools/prep_art.py <salida>/raw assets/art
# En alfred-server el image_gen de Codex está bloqueado: ejecutar en la máquina local.
set -u
unset OPENAI_API_KEY CODEX_API_KEY OPENAI_BASE_URL
CODEX="${CODEX:-/usr/lib/chatgpt/resources/codex}"; MODEL="${MODEL:-gpt-6.1-terra}"; EFFORT="${EFFORT:-xhigh}"
D="$(cd "$(dirname "$0")" && pwd)"; ID="${1:?uso: gen.sh <id> [salida]}"; OUT="$(mkdir -p "${2:-./arte-out}" && cd "${2:-./arte-out}" && pwd)"
LOTES="${LOTES:-$D/LOTES.json}"; mkdir -p "$OUT/raw" "$OUT/logs"
read -r STYLE SIZE < <(python3 - "$LOTES" "$ID" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))['lotes'][sys.argv[2]]; print(s['style'], s['size'])
PY
)
SUBJ=$(python3 - "$LOTES" "$ID" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))['lotes'][sys.argv[2]]['subject'])
PY
)
ST=""; [[ -f "$D/ESTILO-$STYLE.txt" ]] && ST=$(cat "$D/ESTILO-$STYLE.txt")
PROMPT="Genera UNA imagen con tu herramienta nativa de generación de imágenes (una sola llamada, máxima calidad), formato $SIZE píxeles, con este brief visual:

$ST Subject: $SUBJ

No copies, no modifiques ni proceses la imagen; no escribas código; no uses API ni claves; no crees subagentes; no toques ningún archivo. Cuando la herramienta termine, responde solo: listo."
"$CODEX" exec --json -m "$MODEL" -c model_reasoning_effort="$EFFORT" -s read-only --skip-git-repo-check -C "$OUT" "$PROMPT" < /dev/null > "$OUT/logs/$ID.jsonl" 2>"$OUT/logs/$ID.err"
TID=$(grep -m1 -o '"thread_id":"[^"]*"' "$OUT/logs/$ID.jsonl" | cut -d'"' -f4)
IMG=$(ls -t "$HOME/.codex/generated_images/$TID"/*.png 2>/dev/null | head -1)
if [[ -n "$TID" && -f "$IMG" ]]; then cp "$IMG" "$OUT/raw/$ID.png"; echo "OK $ID $TID" >> "$OUT/logs/_hecho.txt"
else echo "FALLO $ID thread=$TID" >> "$OUT/logs/_hecho.txt"; exit 1; fi
