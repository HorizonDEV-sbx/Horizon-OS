# Stage 60: app di Horizon OS (Specsheet, Neo Diagnostics, App Store, Kinect, VR Station, Cassaforte, Workspace, Horizon Account) e profili hardware Neo
chroot_mount

apt_install python3 python3-gi \
  python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtqml python3-pyside6.qtquick \
  python3-pyside6.qtquickcontrols2 qml6-module-qtquick-controls qml6-module-qtquick-layouts \
  qml6-module-qtquick-templates qml6-module-qtqml-workerscript \
  qml6-module-qtquick-dialogs pkexec vulkan-tools dmidecode \
  playerctl libnotify-bin libglib2.0-bin   # Horizon Workspace: musica, notifiche di approvazione, avvio app

AP=$SRC/apps
H=$CHROOT/usr/lib/horizon
rm -rf "$H/apps" "$H/qml" "$H/python"
mkdir -p "$H/apps" "$H/qml" "$H/python"
for app in specsheet neo-diagnostics appstore updater kinect vrstation vault workspace account uninstall softlock; do
  mkdir -p "$H/apps/$app"
  rsync -a --exclude system --exclude fast --exclude initramfs --exclude '__pycache__' --exclude '.godot' "$AP/$app/" "$H/apps/$app/"
done
rsync -a "$AP/common/qml/" "$H/qml/"
install -m644 "$AP/common/python/horizon_common.py" "$AP/common/python/hzaccount.py" "$H/python/"
chmod 755 "$H"/apps/*/main.py "$H/apps/vrstation/vr.py" "$H/apps/vault/vault.py" "$H/apps/neo-diagnostics/engine.py" "$H/apps/appstore/helper.py" "$H/apps/appstore/containers.py" "$H/apps/updater/engine.py" "$H/apps/uninstall/engine.py" "$H/apps/softlock/engine.py" \
  "$H/apps/workspace/agent.py" "$H/apps/account/agent.py"
chmod -R u=rwX,go=rX "$H/apps" "$H/qml" "$H/python"

# Horizon Kinect: libreria che toglie le attese di krfb-virtualmonitor (LD_PRELOAD, solo per quel programma)
mkdir -p "$H/lib"
gcc -O2 -Wall -Werror -shared -fPIC -o "$H/lib/kinect-fast.so" "$AP/kinect/fast/kinect-fast.c"
strip "$H/lib/kinect-fast.so"
for sym in rfbGetScreen rfbMarkRectAsModified rfbProcessNewConnection rfbUpdateClient \
           _ZN6QTimer5startENSt6chrono8durationIlSt5ratioILl1ELl1000EEEE; do
  nm -D --undefined-only "$CHROOT/usr/bin/krfb-virtualmonitor" | grep -qw "$sym" \
    || die "krfb-virtualmonitor non usa più $sym: Kinect tornerebbe lento (apps/kinect/fast/kinect-fast.c)"
done

# Comandi
B=$CHROOT/usr/bin
wrapper() {  # nome  script
  cat > "$B/$1" <<EOF
#!/bin/sh
# Horizon OS: avvio di $1
export QT_QUICK_CONTROLS_STYLE=\${QT_QUICK_CONTROLS_STYLE:-org.kde.desktop}
# Senza GPU con nodo di rendering (es. VM) usa il rendering software di QtQuick
ls /dev/dri/renderD* >/dev/null 2>&1 || export QT_QUICK_BACKEND=software
exec /usr/bin/python3 $2 "\$@"
EOF
  chmod 755 "$B/$1"
}
wrapper horizon-specsheet            /usr/lib/horizon/apps/specsheet/main.py
wrapper horizon-neo-diagnostics-gui  /usr/lib/horizon/apps/neo-diagnostics/main.py
wrapper horizon-appstore             /usr/lib/horizon/apps/appstore/main.py
wrapper horizon-update-gui           /usr/lib/horizon/apps/updater/main.py
wrapper horizon-kinect               /usr/lib/horizon/apps/kinect/main.py
wrapper horizon-vr-station           /usr/lib/horizon/apps/vrstation/main.py
wrapper horizon-vault                /usr/lib/horizon/apps/vault/main.py
wrapper horizon-workspace            /usr/lib/horizon/apps/workspace/main.py
wrapper horizon-account              /usr/lib/horizon/apps/account/main.py
# SoftLock e Disinstalla sono schede di Impostazioni (1.0.2): questi comandi le aprono
for n in softlock uninstall; do
  printf '#!/bin/sh\n# Horizon OS: apre la scheda di Impostazioni\nexec systemsettings kcm_horizon_%s\n' "$n" > "$B/horizon-$n-gui"
  chmod 755 "$B/horizon-$n-gui"
done
cmake -S "$AP/settings" -B "$WORK/settings-build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DBUILD_TESTING=OFF >/dev/null
cmake --build "$WORK/settings-build" -j"$(nproc)" 2>&1 | tail -5
# Desktop 2.0 (shell/): programma, pannelli, effetto delle finestre, schermata di blocco
cmake -S "$SRC/shell" -B "$WORK/shell-build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr >/dev/null
cmake --build "$WORK/shell-build" -j4 2>&1 | grep -E "error|warning:|Built" || true
[[ -x $WORK/shell-build/horizon-shell ]] || die "horizon-shell non compilato"
DESTDIR=$CHROOT cmake --install "$WORK/shell-build" --strip >/dev/null
"$SRC/shell/system/installa.sh" "$SRC/shell" "$CHROOT"
[[ -f $CHROOT/usr/lib/x86_64-linux-gnu/qt6/qml/org/horizon/sky/libhorizonsky.so ]] || die "manca il modulo org.horizon.sky"
# Horizon Browser (1.2)
cmake -S "$AP/browser" -B "$WORK/browser-build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr >/dev/null
cmake --build "$WORK/browser-build" -j4 2>&1 | grep -E "error|warning:|Built" || true
[[ -x $WORK/browser-build/horizon-browser ]] || die "horizon-browser non compilato"
rm -rf "$CHROOT/usr/share/horizon/browser"
DESTDIR=$CHROOT cmake --install "$WORK/browser-build" --strip >/dev/null
rm -f "$CHROOT/usr/share/applications/org.horizon.softlock.desktop" "$CHROOT/usr/share/applications/org.horizon.uninstall.desktop" \
      "$CHROOT/usr/share/plasma/systemsettings/externalmodules/horizon-softlock-settings.desktop"
KCMS=$CHROOT/usr/lib/x86_64-linux-gnu/qt6/plugins/plasma/kcms/systemsettings
for n in softlock uninstall desktop; do
  so=$(find "$WORK/settings-build" -name "kcm_horizon_$n.so" | head -1)
  [[ -n $so ]] || die "manca la scheda kcm_horizon_$n"
  install -m644 "$so" "$KCMS/"; strip "$KCMS/kcm_horizon_$n.so"
done
ln -sf /usr/lib/horizon/apps/softlock/engine.py "$B/horizon-softlock"
ln -sf /usr/lib/horizon/apps/uninstall/engine.py "$B/horizon-uninstall"
ln -sf /usr/lib/horizon/apps/neo-diagnostics/engine.py "$B/horizon-neo-diagnostics"
ln -sf /usr/lib/horizon/apps/updater/engine.py "$B/horizon-update"

# Voci di menu e icone
install -m644 "$AP"/desktop/*.desktop "$CHROOT/usr/share/applications/"
# I file .deb si aprono con l'App Store (0.3.0)
mkdir -p "$CHROOT/etc/xdg"
cat > "$CHROOT/etc/xdg/mimeapps.list" <<'MIME'
[Default Applications]
application/vnd.debian.binary-package=org.horizon.appstore.desktop
application/x-deb=org.horizon.appstore.desktop
x-scheme-handler/http=org.horizon.browser.desktop
x-scheme-handler/https=org.horizon.browser.desktop
text/html=org.horizon.browser.desktop
application/xhtml+xml=org.horizon.browser.desktop
MIME
in_chroot update-desktop-database -q /usr/share/applications 2>/dev/null || true
ICONS=$CHROOT/usr/share/icons/hicolor
for svg in "$AP"/icons/*.svg; do
  n=$(basename "$svg" .svg)
  install -m644 "$svg" "$ICONS/scalable/apps/$n.svg"
  for s in 32 48 64 128 256; do rsvg-convert -w $s -h $s -o "$ICONS/${s}x${s}/apps/$n.png" "$svg"; done
done
in_chroot gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true

# Neo Diagnostics: servizio + timer (il servizio gira solo sui PC Neo), policy polkit
install -m644 "$AP"/neo-diagnostics/system/*.service "$AP"/neo-diagnostics/system/*.timer \
               "$AP"/appstore/system/*.service "$AP"/appstore/system/*.timer "$CHROOT/etc/systemd/system/"
mkdir -p "$CHROOT/usr/share/polkit-1/actions"
install -m644 "$AP"/neo-diagnostics/system/*.policy "$AP"/appstore/system/*.policy "$AP"/updater/system/*.policy "$AP"/uninstall/system/*.policy "$AP"/softlock/system/*.policy \
  "$CHROOT/usr/share/polkit-1/actions/"
in_chroot systemctl enable horizon-neo-diagnostics.timer horizon-flatpak-appstream.timer

# Disinstalla Horizon OS (1.0.0): la rimozione avviene all'avvio, dall'initramfs
install -Dm755 "$AP/uninstall/initramfs/hook" "$CHROOT/usr/share/initramfs-tools/hooks/horizon-uninstall"
install -Dm755 "$AP/uninstall/initramfs/horizon-uninstall" "$CHROOT/usr/share/initramfs-tools/scripts/local-bottom/horizon-uninstall"

# Aggiornamenti: chiave pubblica, unità utente (notifica), cartella ~/Aggiornamenti
mkdir -p "$CHROOT/usr/share/horizon/keys" "$CHROOT/usr/lib/systemd/user" "$CHROOT/usr/share/user-tmpfiles.d" \
         "$CHROOT/etc/skel/Aggiornamenti"
install -m644 "$SRC/config/keys/horizon-update.pub" "$CHROOT/usr/share/horizon/keys/"
install -m644 "$AP"/updater/system/horizon-update-*.{path,service,timer} "$CHROOT/usr/lib/systemd/user/"
install -m644 "$AP/updater/system/horizon-tmpfiles.conf" "$CHROOT/usr/share/user-tmpfiles.d/horizon.conf"
printf '[Desktop Entry]\nIcon=horizon-update\n' > "$CHROOT/etc/skel/Aggiornamenti/.directory"
in_chroot systemctl --global enable horizon-update-watch.path horizon-update-login.service horizon-update-online.timer
# Aggiornamenti automatici (0.3.0): servizio di sistema, una volta al giorno con il PC alla corrente
install -m644 "$AP"/updater/system/root/horizon-update-auto.{service,timer} "$CHROOT/etc/systemd/system/"
in_chroot systemctl enable horizon-update-auto.timer

# Horizon Workspace (0.3.1): agente per iPhone e Apple Watch, servizio utente nella sessione grafica
install -m644 "$AP/workspace/system/horizon-workspace-agent.service" "$CHROOT/usr/lib/systemd/user/"
in_chroot systemctl --global enable horizon-workspace-agent.service

# Horizon Account (0.3.2): account di sistema. Servizio utente (profilo, impostazioni sincronizzate, presenza),
# voce in Impostazioni → Sistema (modulo esterno di systemsettings), benvenuto al primo accesso,
# server predefinito (vuoto finché non c'è un server Horizon unico)
install -m644 "$AP/account/system/horizon-account-agent.service" "$CHROOT/usr/lib/systemd/user/"
in_chroot systemctl --global enable horizon-account-agent.service
mkdir -p "$CHROOT/usr/share/plasma/systemsettings/externalmodules" "$CHROOT/etc/xdg/autostart" "$CHROOT/usr/share/horizon"
install -m644 "$AP/account/system/horizon-account-settings.desktop" "$CHROOT/usr/share/plasma/systemsettings/externalmodules/"
install -m644 "$AP/account/system/horizon-account-welcome.desktop" "$CHROOT/etc/xdg/autostart/"
install -m644 "$SRC/config/account.conf" "$CHROOT/usr/share/horizon/account.conf"

# Horizon SoftLock (1.0.0): blocco contro l'installazione di un altro sistema, attivo di serie
install -m644 "$AP/softlock/system/horizon-softlock.service" "$CHROOT/etc/systemd/system/"
install -m644 "$AP"/softlock/system/horizon-softlock-notify.{path,service} "$CHROOT/usr/lib/systemd/user/"
install -m644 "$AP/softlock/system/61-horizon-softlock.rules" "$CHROOT/etc/udev/rules.d/"
install -m644 "$AP/softlock/system/40-horizon-softlock.rules" "$CHROOT/usr/share/polkit-1/rules.d/"
install -m755 "$AP/softlock/system/31_horizon-bios" "$CHROOT/etc/grub.d/"
in_chroot systemctl enable horizon-softlock.service
in_chroot systemctl --global enable horizon-softlock-notify.path

# Profili hardware Neo (Fase 7)
if [[ -d "$SRC/neo" ]]; then
  install -m755 "$SRC/neo/neo-profile" "$H/neo-profile"
  mkdir -p "$H/neo"
  install -m644 "$SRC"/neo/profiles/*.json "$H/neo/"
  install -m644 "$SRC/neo/horizon-neo-profile.service" "$CHROOT/etc/systemd/system/"
  install -m644 "$SRC/neo/60-horizon-iosched.rules" "$CHROOT/etc/udev/rules.d/"
  in_chroot systemctl enable horizon-neo-profile.service
fi

log "app Horizon installate"
