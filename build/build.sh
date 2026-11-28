#!/usr/bin/env bash
# Orchestratore della build di Horizon OS. Gira DENTRO il container (vedi Makefile).
#
#   build.sh            -> tutti gli stage
#   build.sh 30 90      -> solo gli stage con prefisso compreso fra 30 e 90
#   CLEAN=1 build.sh    -> cancella il chroot e riparte da zero
set -euo pipefail

export SRC=/src
export WORK=${WORK:-/work}
export CHROOT=$WORK/chroot
export ISODIR=$WORK/iso
export OUT=$SRC/out

source "$SRC/build/lib.sh"
source "$SRC/config/horizon.conf"
# ISO di aggiornamento di prova (make update-test): versione nuova, base = versione corrente
if [[ -n ${VERSION_OVERRIDE:-} ]]; then
  UPDATE_BASE=$HORIZON_VERSION; HORIZON_VERSION=$VERSION_OVERRIDE
  UPDATE_ISO_NAME="horizon-update-${HORIZON_VERSION}-${ARCH}.iso"
fi
export HORIZON_NAME HORIZON_ID HORIZON_VERSION HORIZON_ACCENT UBUNTU_CODENAME \
       UBUNTU_VERSION ARCH MIRROR SECURITY_MIRROR COMPONENTS ISO_LABEL ISO_NAME UPDATE_BASE UPDATE_ISO_NAME

FROM=${1:-00}; TO=${2:-99}

[[ $(uname -m) == x86_64 ]] || die "il build deve girare in un container linux/amd64"
[[ ${CLEAN:-0} == 1 ]] && { log "CLEAN=1: rimuovo $WORK/*"; chroot_umount 2>/dev/null || true; rm -rf "${WORK:?}"/*; }
mkdir -p "$WORK" "$OUT"
trap chroot_umount EXIT

for stage in "$SRC"/build/stages/[0-9][0-9]-*.sh; do
  n=$(basename "$stage" | cut -c1-2)
  (( 10#$n < 10#$FROM || 10#$n > 10#$TO )) && continue
  [[ -n ${VERSION_OVERRIDE:-} && $n != 85 && $n != 97 ]] && continue   # update-test: solo pacchetto e ISO
  log "=== stage $(basename "$stage") ==="
  start=$(date +%s)
  source "$stage"
  log "--- completato in $(( $(date +%s) - start ))s"
done

log "Fatto. Output in $OUT"
