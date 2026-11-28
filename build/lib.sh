# Funzioni comuni per gli stage di build
set -euo pipefail

log()  { printf '\033[1;35m[horizon]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[horizon] ERRORE:\033[0m %s\n' "$*" >&2; exit 1; }

# Legge una lista di pacchetti ignorando commenti e righe vuote
read_list() { grep -hvE '^\s*(#|$)' "$@" | awk '{print $1}' | sort -u; }

chroot_mount() {
  for d in dev dev/pts proc sys run; do mkdir -p "$CHROOT/$d"; done
  mountpoint -q "$CHROOT/dev"     || mount --bind /dev "$CHROOT/dev"
  mountpoint -q "$CHROOT/dev/pts" || mount --bind /dev/pts "$CHROOT/dev/pts"
  mountpoint -q "$CHROOT/proc"    || mount -t proc proc "$CHROOT/proc"
  mountpoint -q "$CHROOT/sys"     || mount -t sysfs sys "$CHROOT/sys"
  mountpoint -q "$CHROOT/run"     || mount -t tmpfs tmpfs "$CHROOT/run"
  # DNS nel chroot: /etc/resolv.conf è un link a systemd-resolved (/run/systemd/resolve/...),
  # quindi forniamo il resolv.conf del container dentro il tmpfs /run del chroot.
  # Nessun servizio deve avviarsi durante la build (rimosso dallo stage 90)
  printf '#!/bin/sh\nexit 101\n' > "$CHROOT/usr/sbin/policy-rc.d"; chmod +x "$CHROOT/usr/sbin/policy-rc.d"
  mkdir -p "$CHROOT/run/systemd/resolve"
  cp -L /etc/resolv.conf "$CHROOT/run/systemd/resolve/stub-resolv.conf"
  [[ -e "$CHROOT/etc/resolv.conf" || -L "$CHROOT/etc/resolv.conf" ]] || \
    ln -s ../run/systemd/resolve/stub-resolv.conf "$CHROOT/etc/resolv.conf"
}

chroot_umount() {
  for d in run sys proc dev/pts dev; do
    mountpoint -q "$CHROOT/$d" && umount -lf "$CHROOT/$d" || true
  done
}

in_chroot() {
  chroot "$CHROOT" /usr/bin/env -i \
    HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
    DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 \
    "$@"
}

apt_install() {
  # Le liste APT vengono cancellate dallo stage 90: riaggiornale se uno stage gira da solo
  compgen -G "$CHROOT/var/lib/apt/lists/*_Packages" >/dev/null || in_chroot apt-get update
  in_chroot apt-get install -y --no-install-recommends "$@"
}
