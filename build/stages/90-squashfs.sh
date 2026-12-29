# Stage 90: pulizia del chroot e creazione del filesystem live (squashfs)
chroot_mount
# Resta solo il kernel più recente: dopo un aggiornamento nel chroot APT tiene anche il precedente (~250 MB in più)
newest=$(ls "$CHROOT/boot" | sed -n 's/^vmlinuz-//p' | sort -V | tail -1)
old=$(in_chroot dpkg-query -W -f='${Package} ${db:Status-Status}\n' 'linux-*' | awk '$2=="installed"{print $1}' \
  | grep -E -- '-[0-9]+\.[0-9]+\.[0-9]+-[0-9]+(-generic)?$' | grep -vF -- "-${newest%-generic}" || true)
[[ -z $old ]] || { log "tolgo i kernel vecchi: $(echo $old)"; in_chroot apt-get -y purge $old; }
rm -f "$CHROOT"/boot/*.dpkg-bak "$CHROOT"/boot/*.new
# I pacchetti chiesti per nome restano "manuali": non se ne vanno con la pulizia di fine installazione
in_chroot apt-mark manual $(read_list "$SRC/config/packages/base.list" "$SRC/config/packages/desktop.list") >/dev/null
in_chroot apt-get -y autoremove --purge
# I .deb scaricati servono alla ISO di aggiornamento (stage 97): li conserviamo fuori dal chroot
mkdir -p "$WORK/debcache"
cp -n "$CHROOT"/var/cache/apt/archives/*.deb "$WORK/debcache/" 2>/dev/null || true
in_chroot apt-get clean

# Verifica che nessun pacchetto bloccato sia finito dentro
for bad in snapd ubuntu-report popularity-contest apport whoopsie kerneloops pollinate; do
  in_chroot dpkg -s "$bad" >/dev/null 2>&1 && die "pacchetto bloccato presente: $bad"
done

# Verifica che tutti i pacchetti richiesti siano installati (es. dopo rimozioni a cascata)
missing=""
for p in $(read_list "$SRC/config/packages/base.list" "$SRC/config/packages/desktop.list"); do
  in_chroot dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "install ok installed" || missing+="$p "
done
[[ -z $missing ]] || die "pacchetti richiesti mancanti: $missing"

# initramfs aggiornato con tema Plymouth e hook casper correnti
in_chroot update-initramfs -u -k all

in_chroot dpkg-query -W --showformat='${Package} ${Version}\n' > "$WORK/filesystem.manifest"
in_chroot apt-mark showmanual > "$WORK/manual.txt"
chroot_umount

rm -f "$CHROOT/usr/sbin/policy-rc.d"
rm -f "$CHROOT"/*.deb                      # scaricato da calamares durante la costruzione, non serve
rm -rf "$CHROOT"/tmp/* "$CHROOT"/var/tmp/* "$CHROOT"/var/lib/apt/lists/* \
       "$CHROOT"/var/cache/apt/*.bin "$CHROOT"/root/.bash_history
: > "$CHROOT/etc/machine-id"
rm -f "$CHROOT/var/lib/dbus/machine-id"

mkdir -p "$ISODIR/casper"
KVER=$(ls "$CHROOT/boot" | sed -n 's/^vmlinuz-//p' | sort -V | tail -1)
[[ -n $KVER ]] || die "nessun kernel trovato nel chroot"
log "kernel: $KVER"
cp "$CHROOT/boot/vmlinuz-$KVER"    "$ISODIR/casper/vmlinuz"
cp "$CHROOT/boot/initrd.img-$KVER" "$ISODIR/casper/initrd"

rm -f "$ISODIR/casper/filesystem.squashfs"
mksquashfs "$CHROOT" "$ISODIR/casper/filesystem.squashfs" \
  -noappend -comp zstd -Xcompression-level 19 -b 1M -quiet -progress
du -sx --block-size=1 "$CHROOT" | cut -f1 > "$ISODIR/casper/filesystem.size"
cp "$WORK/filesystem.manifest" "$ISODIR/casper/filesystem.manifest"
log "squashfs: $(du -h "$ISODIR/casper/filesystem.squashfs" | cut -f1)"
