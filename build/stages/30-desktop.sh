# Stage 30: KDE Plasma 6 ridotto + debloat + zram
chroot_mount

# 1. Esclusioni dpkg: documentazione e autostart inutili non vengono installati
#    (né ora né con gli aggiornamenti futuri).
mkdir -p "$CHROOT/etc/dpkg/dpkg.cfg.d"
cp "$SRC/config/dpkg/horizon-excludes" "$CHROOT/etc/dpkg/dpkg.cfg.d/horizon-excludes"

in_chroot apt-get update
mapfile -t PKGS < <(read_list "$SRC/config/packages/desktop.list")
apt_install "${PKGS[@]}"

# 2. Rimozione pacchetti superflui eventualmente arrivati come dipendenza
mapfile -t RM < <(read_list "$SRC/config/packages/remove.list")
mapfile -t KEEP < <(read_list "$SRC/config/packages/base.list" "$SRC/config/packages/desktop.list")
for p in "${RM[@]}"; do
  in_chroot dpkg -s "$p" >/dev/null 2>&1 || continue
  # Sicurezza: non rimuovere nulla che porti via pacchetti richiesti (es. baloo6 -> dolphin)
  gone=$(in_chroot apt-get -s purge "$p" | awk '/^Purg /{print $2}')
  hit=$(comm -12 <(echo "$gone" | sort -u) <(printf '%s\n' "${KEEP[@]}" | sort -u) | tr '\n' ' ')
  if [[ -n $hit ]]; then log "ATTENZIONE: non rimuovo $p (porterebbe via: $hit)"; continue; fi
  in_chroot apt-get -y purge "$p"
done
# applica le esclusioni anche ai file già estratti
rm -rf "$CHROOT"/usr/share/doc/*/[!c]* 2>/dev/null || true
while read -r f; do rm -f "$CHROOT$f"; done < <(sed -n 's/^path-exclude=//p' "$SRC/config/dpkg/horizon-excludes" | grep autostart)

# 3. Servizi disattivati
for s in $(read_list "$SRC/config/services-disabled.list"); do
  in_chroot systemctl disable "$s" 2>/dev/null || true
  in_chroot systemctl mask "$s" 2>/dev/null || true
done
for u in $(read_list "$SRC/config/user-units-masked.list"); do
  in_chroot systemctl --global mask "$u" 2>/dev/null || true
done
in_chroot systemctl enable sddm
in_chroot systemctl set-default graphical.target

# 4. Flathub di sistema
in_chroot flatpak remote-add --if-not-exists --system flathub https://dl.flathub.org/repo/flathub.flatpakrepo || true

# 5. Inventario per il report RAM (servizi abilitati, autostart rimasti)
in_chroot systemctl list-unit-files --state=enabled --no-legend > "$WORK/enabled-units.txt" || true
ls "$CHROOT/etc/xdg/autostart" > "$WORK/autostart.txt" 2>/dev/null || true
log "servizi abilitati: $(wc -l < "$WORK/enabled-units.txt"), autostart: $(wc -l < "$WORK/autostart.txt")"
cp "$WORK/enabled-units.txt" "$WORK/autostart.txt" "$OUT/" 2>/dev/null || true

# Overlay (configurazione di sistema: sddm, zram, sysctl, xdg)
rsync -a "$SRC/rootfs-overlay/" "$CHROOT/"
