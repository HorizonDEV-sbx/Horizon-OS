# Stage 85: pacchetto horizon-os-core (tutti i file di Horizon, gestiti da dpkg)
# Serve agli aggiornamenti: la ISO di aggiornamento contiene la nuova versione di questo pacchetto.
chroot_mount

H=$CHROOT/usr/share/horizon
mkdir -p "$H/keys"
# Identità del sistema (il postinst la copia in /usr/lib/os-release)
cp "$CHROOT/usr/lib/os-release" "$H/os-release"
sed -i -E "s/^(PRETTY_NAME=\"$HORIZON_NAME) [^\"]*\"/\1 $HORIZON_VERSION\"/; s/^VERSION_ID=.*/VERSION_ID=\"$HORIZON_VERSION\"/; s/^VERSION=\"[^ ]*/VERSION=\"$HORIZON_VERSION/" "$H/os-release"
cp "$CHROOT/etc/issue" "$H/issue"
install -m644 "$SRC/config/keys/horizon-update.pub" "$H/keys/horizon-update.pub"
grep -vE '^\s*(#|$)' "$SRC/config/core-units.list" | grep -v '^user ' > "$H/units-system" || true
grep -E '^user ' "$SRC/config/core-units.list" | cut -d' ' -f2 > "$H/units-user" || true

# Elenco dei file: lista fissa + overlay + default KDE del branding
GEN=$WORK/core-generated.list
{ (cd "$SRC/rootfs-overlay" && find . -type f | sed 's|^\./||')
  for f in "$SRC"/branding/xdg/*; do echo "etc/xdg/$(basename "$f")"; done; } > "$GEN"

# Varianti di colore (generate dai file appena raccolti, finiscono anch'esse nel pacchetto)
WS_WALL=$SRC/branding/assets/wallpaper-workstation.jpg
if [[ ! -f $WS_WALL ]]; then
  log "ATTENZIONE: manca branding/assets/wallpaper-workstation.jpg, uso uno sfondo blu provvisorio"
  printf '<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080"><defs><radialGradient id="g" cx="50%%" cy="55%%" r="70%%"><stop offset="0" stop-color="#1f63c9"/><stop offset="1" stop-color="#06142e"/></radialGradient></defs><rect width="1920" height="1080" fill="url(#g)"/></svg>' > "$WORK/ws.svg"
  rsvg-convert -f png -o "$WORK/ws.png" "$WORK/ws.svg"
  python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).convert("RGB").save(sys.argv[2], quality=92)' "$WORK/ws.png" "$WORK/ws.jpg"
  WS_WALL=$WORK/ws.jpg
fi
python3 "$SRC/build/variant.py" "$CHROOT" workstation "#68b2f7" "$WS_WALL" "$SRC/config/core-files.list" "$GEN"
WSD=$H/variants/workstation
sed -E "s/^PRETTY_NAME=.*/PRETTY_NAME=\"Horizon Workstation $HORIZON_VERSION\"/" "$H/os-release" > "$WSD/os-release"
printf 'VARIANT="Workstation"\nVARIANT_ID=workstation\n' >> "$WSD/os-release"

mkdir -p "$WORK/core"
rm -f "$WORK"/core/horizon-os-core_*.deb
python3 "$SRC/build/mkcore.py" "$CHROOT" "$HORIZON_VERSION" "$WORK/core" "$SRC/config/core-files.list" "$GEN"
cp "$WORK/core/horizon-os-core_${HORIZON_VERSION}_all.deb" "$CHROOT/tmp/core.deb"
in_chroot dpkg -i /tmp/core.deb
rm -f "$CHROOT/tmp/core.deb"
in_chroot apt-mark manual horizon-os-core >/dev/null
log "horizon-os-core $HORIZON_VERSION: $(in_chroot dpkg -L horizon-os-core | wc -l) percorsi"
