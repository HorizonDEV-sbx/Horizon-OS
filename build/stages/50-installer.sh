# Stage 50: installer Calamares (sessione kiosk nel sistema live, nessuna modalità "Prova")
chroot_mount

I=$SRC/installer
apt_install calamares \
  qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-window \
  qml6-module-qtquick-templates qml6-module-qtqml-workerscript qml6-module-qt5compat-graphicaleffects \
  os-prober cryptsetup dosfstools e2fsprogs btrfs-progs xfsprogs gdisk efibootmgr \
  squashfs-tools rsync \
  ntfs-3g lvm2   # unpackfs (Recommends di calamares); ntfsresize per "accanto a Windows", LVM per i Linux da conservare

# Configurazione e branding
rm -rf "$CHROOT/etc/calamares"
mkdir -p "$CHROOT/etc/calamares/modules" "$CHROOT/etc/calamares/branding/horizon"
install -m644 "$I/calamares/settings.conf" "$CHROOT/etc/calamares/settings.conf"
install -m644 "$I"/calamares/modules/*.conf "$CHROOT/etc/calamares/modules/"
# "Installa e conserva tutto" (0.3.0.1): job Python horizonkeep e due configurazioni in più, aperte da run-installer
CM=$CHROOT/usr/lib/x86_64-linux-gnu/calamares/modules/horizonkeep
mkdir -p "$CM"
install -m644 "$I"/calamares/modules/horizonkeep/{module.desc,main.py} "$CM/"
for c in keep windows; do
  mkdir -p "$CHROOT/etc/calamares/$c/modules"
  install -m644 "$I/$c/settings.conf" "$CHROOT/etc/calamares/$c/"
  for f in "$I"/calamares/modules/*.conf; do ln -sf "../../modules/$(basename "$f")" "$CHROOT/etc/calamares/$c/modules/"; done
  ln -sfn ../branding "$CHROOT/etc/calamares/$c/branding"
done
rm -f "$CHROOT/etc/calamares/windows/modules/partition.conf"
install -m644 "$I/windows/partition.conf" "$CHROOT/etc/calamares/windows/modules/partition.conf"
install -m644 "$I/windows/welcomeq-windowsinfo.conf" "$CHROOT/etc/calamares/windows/modules/"
# run-installer apre Calamares con "-c": allora cerca i file QML solo lì dentro e senza "qml" non parte
for d in "" /keep /windows; do ln -sfn /usr/share/calamares/qml "$CHROOT/etc/calamares$d/qml"; done
[[ -d $CHROOT/usr/share/calamares/qml ]] || die "manca /usr/share/calamares/qml: l'installer non partirebbe"
# In modalità "conserva" il lavoro di partition e mount lo fa horizonkeep: senza questo Calamares si rifiuta di partire
for m in bootloader unpackfs; do
  sed -i '/^requiredModules:/d' "$CHROOT/usr/lib/x86_64-linux-gnu/calamares/modules/$m/module.desc"
done
install -m644 "$I"/calamares/branding/horizon/* "$CHROOT/etc/calamares/branding/horizon/"
BR=$CHROOT/etc/calamares/branding/horizon
sed -i "s/@VERSION@/$HORIZON_VERSION/g; s/@SHORT@/$HORIZON_RELEASE $HORIZON_CODENAME/g" "$BR/branding.desc"
LOGO_SVG=$SRC/branding/assets/logo.svg
rsvg-convert -w 512 -h 512 -o "$BR/logo.png" "$LOGO_SVG"
cp "$BR/logo.png" "$BR/logo-workstation.png"   # il logo di Sunrise è lo stesso per Workstation
install -m644 "$CHROOT/usr/share/wallpapers/Horizon/contents/images/wallpaper.jpg" "$BR/wallpaper.jpg"

# Script dell'installer, profili, software di terze parti
H=$CHROOT/usr/lib/horizon
mkdir -p "$H/installer/profiles"
install -m755 "$I"/bin/* "$H/installer/"
chmod 644 "$H/installer/common.sh"
install -m644 "$I"/profiles/* "$H/installer/profiles/"
mkdir -p "$H/installer/path"
install -m755 "$I"/path/* "$H/installer/path/"
install -m755 "$I/session/horizon-installer-session" "$H/installer/"
install -m644 "$SRC/config/third-party.conf" "$H/third-party.conf"

# Sessione Wayland dell'installer + hook casper che la seleziona per l'autologin live
mkdir -p "$CHROOT/usr/share/wayland-sessions"
install -m644 "$I/session/horizon-installer.desktop" "$CHROOT/usr/share/wayland-sessions/"
install -m755 "$I/session/16horizon_installer" "$CHROOT/usr/share/initramfs-tools/scripts/casper-bottom/"

# Servizio del primo avvio (Flatpak): presente nel sistema, abilitato solo dall'installer se serve
in_chroot systemctl disable horizon-firstboot.service 2>/dev/null || true

log "installer installato ($(in_chroot dpkg-query -W -f='${Version}' calamares))"
