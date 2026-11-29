# Stage 50: installer Calamares (sessione kiosk nel sistema live, nessuna modalità "Prova")
chroot_mount

I=$SRC/installer
apt_install calamares \
  qml6-module-qtquick-controls qml6-module-qtquick-layouts qml6-module-qtquick-window \
  qml6-module-qtquick-templates qml6-module-qtqml-workerscript qml6-module-qt5compat-graphicaleffects \
  os-prober cryptsetup dosfstools e2fsprogs btrfs-progs xfsprogs gdisk efibootmgr \
  squashfs-tools rsync   # unpackfs (Recommends di calamares, non installati con --no-install-recommends)

# Configurazione e branding
rm -rf "$CHROOT/etc/calamares"
mkdir -p "$CHROOT/etc/calamares/modules" "$CHROOT/etc/calamares/branding/horizon"
install -m644 "$I/calamares/settings.conf" "$CHROOT/etc/calamares/settings.conf"
install -m644 "$I"/calamares/modules/*.conf "$CHROOT/etc/calamares/modules/"
install -m644 "$I"/calamares/branding/horizon/* "$CHROOT/etc/calamares/branding/horizon/"
BR=$CHROOT/etc/calamares/branding/horizon
sed -i "s/@VERSION@/$HORIZON_VERSION/g; s/@SHORT@/${HORIZON_VERSION%.*}/g" "$BR/branding.desc"
LOGO_SVG=$(ls "$SRC/branding/assets/logo.svg" 2>/dev/null || echo "$SRC/branding/assets/PLACEHOLDER-logo.svg")
rsvg-convert -w 256 -h 256 -o "$BR/logo.png" "$LOGO_SVG"
# Logo blu per Horizon Workstation (stessa conversione di colore della variante, build/variant.py)
python3 -c "import sys; sys.path.insert(0, sys.argv[1]); from variant import Shift; Shift('#68b2f7').image(sys.argv[2], sys.argv[3])" \
  "$SRC/build" "$BR/logo.png" "$BR/logo-workstation.png"
[[ -f $BR/logo-workstation.png ]] || cp "$BR/logo.png" "$BR/logo-workstation.png"
install -m644 "$CHROOT/usr/share/wallpapers/Horizon/contents/images/wallpaper.jpg" "$BR/wallpaper.jpg"

# Script dell'installer, profili, software di terze parti
H=$CHROOT/usr/lib/horizon
mkdir -p "$H/installer/profiles"
install -m755 "$I"/bin/* "$H/installer/"
chmod 644 "$H/installer/common.sh"
install -m644 "$I"/profiles/* "$H/installer/profiles/"
install -m755 "$I/session/horizon-installer-session" "$H/installer/"
install -m644 "$SRC/config/third-party.conf" "$H/third-party.conf"

# Sessione Wayland dell'installer + hook casper che la seleziona per l'autologin live
mkdir -p "$CHROOT/usr/share/wayland-sessions"
install -m644 "$I/session/horizon-installer.desktop" "$CHROOT/usr/share/wayland-sessions/"
install -m755 "$I/session/16horizon_installer" "$CHROOT/usr/share/initramfs-tools/scripts/casper-bottom/"

# Servizio del primo avvio (Flatpak): presente nel sistema, abilitato solo dall'installer se serve
in_chroot systemctl disable horizon-firstboot.service 2>/dev/null || true

log "installer installato ($(in_chroot dpkg-query -W -f='${Version}' calamares))"
