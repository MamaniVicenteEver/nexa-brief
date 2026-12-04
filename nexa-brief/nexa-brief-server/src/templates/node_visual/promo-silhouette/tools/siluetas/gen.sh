#!/bin/bash
# Uso: gen.sh <id> [<id> ...]
# Variables: LIB (biblioteca del perfil), CODEX, MODEL (gpt-6-luna), EFFORT (xhigh).
# Genera una silueta con Codex (gpt-6-luna, esfuerzo xhigh, herramienta nativa image_gen) a partir de specs.json.
# La imagen se toma de la carpeta de ESA sesión de Codex (thread_id del evento JSON), nunca de otra.
unset OPENAI_API_KEY CODEX_API_KEY OPENAI_BASE_URL
CODEX="${CODEX:-$(command -v codex || echo /usr/lib/chatgpt/resources/codex)}"
MODEL="${MODEL:-gpt-6-luna}"; EFFORT="${EFFORT:-xhigh}"
D="$(cd "$(dirname "$0")" && pwd)"
LIB="${LIB:-${NEXA_PROFILE_DIR:-$HOME/.local/share/nexa-brief/profiles/profesional}/resources/siluetas}"
RAW="$LIB/raw"; LOGS="$LIB/logs"   # los medios van al perfil, nunca a src/
mkdir -p "$RAW" "$LOGS"
if [[ $# -gt 1 ]]; then for i in "$@"; do "$0" "$i" & done; wait; exit 0; fi
ID="$1"
read -r SIZE < <(python3 -c "import json;print(json.load(open('$D/specs.json'))['$ID']['size'])")
SUBJ=$(python3 -c "import json;print(json.load(open('$D/specs.json'))['$ID']['subject'])")
STYLE=$(cat "$D/estilo.txt")
PROMPT="Genera UNA imagen con tu herramienta nativa de generación de imágenes (una sola llamada), formato $SIZE píxeles, con este brief visual:

$STYLE Subject: $SUBJ

No copies, no modifiques ni proceses la imagen; no escribas código; no uses API ni claves; no crees subagentes; no toques ningún archivo. Cuando la herramienta termine, responde solo: listo."
"$CODEX" exec --json -m "$MODEL" -c model_reasoning_effort="$EFFORT" -s read-only --skip-git-repo-check -C "$D" "$PROMPT" < /dev/null > "$LOGS/$ID.jsonl" 2>"$LOGS/$ID.err"
TID=$(grep -m1 -o '"thread_id":"[^"]*"' "$LOGS/$ID.jsonl" | cut -d'"' -f4)
IMG=$(ls -t "$HOME/.codex/generated_images/$TID"/*.png 2>/dev/null | head -1)
if [[ -n "$TID" && -f "$IMG" ]]; then cp "$IMG" "$RAW/$ID.png"; echo "OK $ID $TID" >> "$LOGS/_hecho.txt"
else echo "FALLO $ID thread=$TID" >> "$LOGS/_hecho.txt"; exit 1; fi
