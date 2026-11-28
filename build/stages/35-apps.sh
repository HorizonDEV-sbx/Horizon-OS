# Stage 35: software incluso "out of the box" (sezione 4.0b)
#   Impostazioni (systemsettings), File manager (dolphin), Console Attività (plasma-systemmonitor),
#   KDE Connect: dallo stage 30. Qui: LocalSend (deb ufficiale, sha256 verificato) e nomi Horizon nel menu.
chroot_mount
source "$SRC/config/third-party.conf"

# --- LocalSend ---
CACHE=$WORK/cache; mkdir -p "$CACHE"
DEB=$CACHE/$(basename "$LOCALSEND_URL")
if ! echo "$LOCALSEND_SHA256  $DEB" | sha256sum -c - >/dev/null 2>&1; then
  log "scarico LocalSend $LOCALSEND_VERSION"
  curl -fsSL --retry 3 -o "$DEB" "$LOCALSEND_URL"
  echo "$LOCALSEND_SHA256  $DEB" | sha256sum -c - || die "sha256 di LocalSend non valido"
fi
cp "$DEB" "$CHROOT/tmp/localsend.deb"
apt_install /tmp/localsend.deb
rm -f "$CHROOT/tmp/localsend.deb"

# --- Nomi Horizon nel menu (override in /usr/local/share: ha la precedenza e sopravvive agli aggiornamenti) ---
A=$CHROOT/usr/local/share/applications; mkdir -p "$A"
override() {  # file.desktop  "Nome"  "Commento"
  local src=$CHROOT/usr/share/applications/$1
  [[ -f $src ]] || die "manca $1"
  sed -E '/^(Name|GenericName|Comment)(\[[^]]*\])?=/d' "$src" \
    | sed -E "0,/^\[Desktop Entry\]/s//[Desktop Entry]\nName=$2\nName[it]=$2\nGenericName=$2\nComment=$3\nComment[it]=$3/" > "$A/$1"
}
override org.kde.plasma-systemmonitor.desktop "Console Attività" "Processi, prestazioni e risorse del sistema"
override org.kde.dolphin.desktop              "File"             "Gestione di file e cartelle"
override systemsettings.desktop               "Impostazioni"     "Impostazioni del sistema"
override org.kde.kdeconnect.app.desktop       "KDE Connect"      "Telefono e PC connessi"
in_chroot update-desktop-database -q /usr/local/share/applications 2>/dev/null || true

log "LocalSend $(in_chroot dpkg-query -W -f='${Version}' localsend 2>/dev/null || echo '?') e voci di menu installati"
