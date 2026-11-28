# Funzioni comuni agli script dell'installer Horizon (eseguiti dal sistema live, con chroot nel target)
set -euo pipefail
LOG=/var/log/horizon-installer.log
HZ=/usr/lib/horizon/installer
source /usr/lib/horizon/third-party.conf

log()  { echo "[$(date +%T)] $(basename "$0"): $*" | tee -a "$LOG" >&2; }
die()  { log "ERRORE: $*"; exit 1; }

ROOT=${1:?uso: $0 ROOT ...}
[[ -d $ROOT/etc ]] || die "target non valido: $ROOT"

# Rete e servizi nel chroot del target
prep_root() {
  mkdir -p "$ROOT/run/systemd/resolve"
  cp -L /etc/resolv.conf "$ROOT/run/systemd/resolve/stub-resolv.conf"
  printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"; chmod +x "$ROOT/usr/sbin/policy-rc.d"
}
inroot() {
  chroot "$ROOT" /usr/bin/env -i HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive \
    PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"
}
apt_retry() {
  local i
  for i in 1 2 3; do
    inroot apt-get -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "$@" >>"$LOG" 2>&1 && return 0
    log "apt-get $* fallito (tentativo $i/3)"; sleep 5
  done
  return 1
}
apt_install() { apt_retry -y install --no-install-recommends "$@"; }
read_list() { [[ -f $1 ]] && grep -hvE '^\s*(#|$)' "$1" | awk '{print $1}' || true; }
fetch() { curl -fsSL --retry 3 --max-time 600 -o "$2" "$1"; }
