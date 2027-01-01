#!/bin/sh
# postinst di horizon-os-core (generato da build/mkcore.py)
set -e
[ "$1" = configure ] || exit 0
H=/usr/share/horizon

# File di Horizon che appartengono anche a pacchetti Ubuntu (es. impostazioni GTK)
[ -d $H/overrides ] && cp -a $H/overrides/. /

# Identità del sistema: /usr/lib/os-release è deviato (dpkg-divert) da base-files
[ -f $H/os-release ] && cp $H/os-release /usr/lib/os-release && ln -sf ../usr/lib/os-release /etc/os-release
[ -f $H/issue ] && cp $H/issue /etc/issue
# Variante scelta all'installazione (es. Horizon Workstation): ricolora i file appena aggiornati
[ -x /usr/lib/horizon/variant ] && /usr/lib/horizon/variant reapply || true

# Servizi: abilita solo quelli nuovi, così le scelte dell'utente restano
done_list=/var/lib/horizon/core-units.enabled
mkdir -p /var/lib/horizon; touch $done_list
for scope in system user; do
  [ -f $H/units-$scope ] || continue
  for u in $(cat $H/units-$scope); do
    grep -qx "$scope $u" $done_list && continue
    if [ $scope = system ]; then systemctl enable "$u" >/dev/null 2>&1 || true
    else systemctl --global enable "$u" >/dev/null 2>&1 || true; fi
    echo "$scope $u" >> $done_list
  done
done
[ -d /run/systemd/system ] && systemctl daemon-reload || true

# SoftLock: la voce del BIOS nel menu di GRUB la scrive 31_horizon-bios, non più quella di Ubuntu
if [ -f /etc/grub.d/30_uefi-firmware ] && ! dpkg-statoverride --list /etc/grub.d/30_uefi-firmware >/dev/null; then
  dpkg-statoverride --update --add root root 0644 /etc/grub.d/30_uefi-firmware || true
fi

# Browser scelto all'installazione: il file delle associazioni è appena stato sostituito, si rimette la scelta
b=$(cat /etc/horizon-browser 2>/dev/null || true)
if [ -n "$b" ] && [ -f "/usr/share/applications/$b" ]; then
  sed -i -E "s#^((x-scheme-handler/https?|text/html|application/xhtml\+xml)=).*#\1$b#" /etc/xdg/mimeapps.list || true
fi

gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true
update-desktop-database -q /usr/local/share/applications 2>/dev/null || true
[ -d /var/lib/sddm/.config ] && chown -R sddm:sddm /var/lib/sddm/.config 2>/dev/null || true
exit 0
