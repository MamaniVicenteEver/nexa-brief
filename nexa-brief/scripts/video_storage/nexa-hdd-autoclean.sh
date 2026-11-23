#!/usr/bin/env bash
# Limpia el bit de volumen sucio del disco de respaldos de Nexa al arrancar,
# solo si el chequeo de ntfsfix termina sin error. No comprueba los archivos.
#
# Lo ejecuta nexa-hdd-autoclean.service antes de montar el disco (fstab).
# Siempre termina con código 0 para no bloquear el arranque (la entrada de fstab es nofail).
# Si el volumen queda sucio, el montaje falla de forma segura, como hasta ahora.
#
# Detección del bit sucio: ntfsinfo lo informa ("scheduled for check").
#   ntfsfix NO imprime ese texto; por eso no se usa para detectar.
# Prueba sin escribir nada:  sudo /usr/local/sbin/nexa-hdd-autoclean.sh --dry-run

set -u

UUID="6E2621FB2621C4C5"
DEV="/dev/disk/by-uuid/${UUID}"
STATE_DIR="/var/lib/nexa-hdd"
DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then
    DRY_RUN=1
fi

info() {
    logger -t nexa-hdd-autoclean -- "$*" 2>/dev/null || true
    echo "$*"
}

alert() {
    logger -p user.crit -t nexa-hdd-autoclean -- "ALERTA: $*" 2>/dev/null || true
    echo "ALERTA: $*" >&2
}

# Registra cada línea de una salida en el journal, para diagnosticar después.
log_block() {
    local title="$1" text="$2" line
    info "${title}:"
    while IFS= read -r line; do
        info "    ${line}"
    done <<<"${text}"
}

is_dirty() {
    grep -q "scheduled for check" <<<"$1"
}

if [[ ${EUID} -ne 0 ]]; then
    echo "Requiere root." >&2
    exit 0
fi

if [[ ! -e "${DEV}" ]]; then
    info "disco ${UUID} no presente; nada que hacer"
    exit 0
fi

dev="$(readlink -f "${DEV}")"

if findmnt -rn -S "${dev}" >/dev/null 2>&1; then
    info "${dev} ya esta montado; no se toca"
    exit 0
fi

mkdir -p "${STATE_DIR}"

info_out="$(ntfsinfo -m "${dev}" 2>&1)"
if ! is_dirty "${info_out}"; then
    info "ntfsinfo no reporta bit sucio; nada que limpiar"
    exit 0
fi
info "ntfsinfo reporta bit sucio"

check="$(ntfsfix --no-action "${dev}" 2>&1)"
rc=$?
log_block "ntfsfix --no-action (rc=${rc})" "${check}"

if [[ ${rc} -ne 0 ]] || grep -qiE "inconsisten|corrupt|error|cannot|unable" <<<"${check}"; then
    printf '%s\n' "${check}" > "${STATE_DIR}/ultimo-chequeo-fallido.txt"
    alert "el chequeo de ntfsfix no esta limpio (rc=${rc}); no se limpia el bit. Ver ${STATE_DIR}/ultimo-chequeo-fallido.txt"
    exit 0
fi

if [[ ${DRY_RUN} -eq 1 ]]; then
    info "PRUEBA: bit sucio y chequeo limpio. Se limpiaria con ntfsfix -d. No se escribio nada."
    exit 0
fi

info "bit sucio con chequeo limpio: limpiando con ntfsfix -d"
if ! clear_out="$(ntfsfix -d "${dev}" 2>&1)"; then
    printf '%s\n' "${clear_out}" > "${STATE_DIR}/ultimo-limpieza-fallida.txt"
    alert "ntfsfix -d fallo; el disco no se montara. Ver ${STATE_DIR}/ultimo-limpieza-fallida.txt"
    exit 0
fi

verify_out="$(ntfsinfo -m "${dev}" 2>&1)"
if is_dirty "${verify_out}"; then
    printf '%s\n' "${verify_out}" > "${STATE_DIR}/ultimo-verificacion-fallida.txt"
    alert "el bit sucio sigue puesto tras ntfsfix -d; el disco no se montara"
    exit 0
fi

printf '%s bit sucio limpiado\n' "$(date -Is)" >> "${STATE_DIR}/historial.log"
info "bit sucio limpiado y verificado; fstab puede montar el disco"
exit 0
