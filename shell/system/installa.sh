#!/bin/bash
# Mette al loro posto i file del desktop (non il programma compilato).  installa.sh SORGENTE RADICE
# Usato sia dalla costruzione del sistema sia dalla macchina di sviluppo.
set -euo pipefail
S=$1; R=${2%/}
install -d "$R/usr/share/horizon/shell/qml" "$R/usr/share/kwin-wayland/effects" "$R/usr/share/icons/hicolor/scalable/apps" "$R/usr/share/applications" "$R/usr/lib/systemd/user/plasma-plasmashell.service.d"
rm -rf -- "$R/usr/share/horizon/shell/qml" "$R/usr/share/kwin-wayland/effects/horizon-orizzonte"
cp -r "$S/qml" "$R/usr/share/horizon/shell/qml"
cp -r "$S/effects/horizon-orizzonte" "$R/usr/share/kwin-wayland/effects/"
install -m644 "$S"/icons/*.svg "$R/usr/share/icons/hicolor/scalable/apps/"
install -m644 "$S/system/org.horizon.shell.desktop" "$R/usr/share/applications/"
install -m644 "$S/system/plasma-plasmashell.conf" "$R/usr/lib/systemd/user/plasma-plasmashell.service.d/horizon.conf"
rm -rf -- "$R/usr/share/plasma/shells/org.horizon.desktop"
install -d "$R/usr/share/plasma/shells"
cp -r "$S/lockscreen" "$R/usr/share/plasma/shells/org.horizon.desktop"
install -d "$R/etc/xdg"
# La schermata di blocco cerca qui il suo pacchetto
printf '[Shell]\nShellPackage=org.horizon.desktop\n' > "$R/etc/xdg/plasmashellrc"
find "$R/usr/share/horizon/shell" "$R/usr/share/kwin-wayland/effects/horizon-orizzonte" "$R/usr/share/plasma/shells/org.horizon.desktop" -type d -exec chmod 755 {} + -o -type f -exec chmod 644 {} +
