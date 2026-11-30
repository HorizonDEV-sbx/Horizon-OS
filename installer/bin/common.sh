# Funzioni comuni agli script dell'installer Horizon (eseguiti dal sistema live, con chroot nel target)
set -euo pipefail
LOG=/var/log/horizon-installer.log
HZ=/usr/lib/horizon/installer
source /usr/lib/horizon/third-party.conf

log()  { echo "[$(date +%T)] $(basename "$0"): $*" | tee -a "$LOG" >&2; }
die()  { log "ERRORE: $*"; exit 1; }

ROOT=${1:?uso: $0 ROOT ...}
[[ -d $ROOT/etc ]] || die "target non valido: $ROOT"

# Orologio: sui PC vecchi l'ora della scheda madre può essere sbagliata di anni e apt rifiuta i
# repository. Si prende l'ora dall'intestazione Date del mirror (HTTP, funziona anche con l'ora errata).
fix_clock() {
  local now web wsec diff min
  now=$(date +%s)
  web=$(curl -sI --max-time 15 "${MIRROR_URL:-http://archive.ubuntu.com/ubuntu/}" 2>/dev/null | tr -d '\r' \
        | sed -n 's/^[Dd]ate: //p' | head -1)
  if [[ -n $web ]] && wsec=$(date -d "$web" +%s 2>/dev/null); then
    diff=$(( now - wsec )); diff=${diff#-}
    if (( diff > 300 )); then
      log "orologio sbagliato ($(date -u '+%F %T') UTC): imposto l'ora del mirror ($web)"
      date -u -s "@$wsec" >/dev/null
      command -v hwclock >/dev/null && hwclock --systohc --utc 2>/dev/null || true
    fi
  else
    min=$(stat -c %Y "$HZ/common.sh" 2>/dev/null || echo 0)   # data di creazione della ISO
    if (( now < min )); then
      log "orologio indietro e nessuna ora dalla rete: uso la data della ISO"
      date -u -s "@$min" >/dev/null
    fi
  fi
}

# Rete e servizi nel chroot del target
prep_root() {
  fix_clock
  mkdir -p "$ROOT/run/systemd/resolve"
  cp -L /etc/resolv.conf "$ROOT/run/systemd/resolve/stub-resolv.conf"
  printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"; chmod +x "$ROOT/usr/sbin/policy-rc.d"
}
inroot() {
  chroot "$ROOT" /usr/bin/env -i HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive \
    PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@"
}
apt_retry() {
  local i out extra=()
  for i in 1 2 3; do
    # ultimo tentativo di "update": accetta comunque i Release con data nel futuro/scaduta
    [[ $1 == update && $i == 3 ]] && extra=(-o Acquire::Check-Date=false -o Acquire::Check-Valid-Until=false)
    out=$(inroot apt-get -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "${extra[@]}" "$@" 2>&1) \
      && { echo "$out" >>"$LOG"; return 0; }
    echo "$out" >>"$LOG"
    log "apt-get $* fallito (tentativo $i/3): $(echo "$out" | grep -E '^(E|W|Err):' | tail -2 | tr '\n' ' ')"
    sleep 5
  done
  if [[ $1 == update ]]; then
    log "Impossibile scaricare l'elenco dei pacchetti. Controlla la connessione a Internet (cavo o Wi-Fi) e la data e l'ora del PC, poi riprova."
  fi
  return 1
}
apt_install() { apt_retry -y install --no-install-recommends "$@"; }
read_list() { [[ -f $1 ]] && grep -hvE '^\s*(#|$)' "$1" | awk '{print $1}' || true; }
fetch() { curl -fsSL --retry 3 --max-time 600 -o "$2" "$1"; }
