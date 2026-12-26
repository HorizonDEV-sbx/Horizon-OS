# Stage 95: ISO ibrida UEFI (Secure Boot con shim/GRUB firmati Ubuntu) + BIOS legacy
#
# Catena Secure Boot (identica alla ISO Ubuntu, nessun binario ri-firmato):
#   firmware -> EFI/boot/bootx64.efi (shim firmato Microsoft)
#            -> EFI/boot/grubx64.efi (gcdx64 firmato Canonical, config embedded:
#               cerca /.disk/info e carica /boot/grub/grub.cfg)
#            -> casper/vmlinuz (kernel firmato Canonical)

SHIM=/usr/lib/shim/shimx64.efi.signed
GRUB_EFI=/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed
MOKMGR=/usr/lib/shim/mmx64.efi
for f in $SHIM $GRUB_EFI $MOKMGR; do [[ -f $f ]] || die "manca $f"; done
log "shim: $(readlink -f $SHIM)"

mkdir -p "$ISODIR"/{.disk,EFI/boot,boot/grub/i386-pc}
echo "$HORIZON_NAME $HORIZON_VERSION \"$UBUNTU_CODENAME\" - $ARCH ($(date -u +%Y%m%d))" > "$ISODIR/.disk/info"
cp "$SHIM"     "$ISODIR/EFI/boot/bootx64.efi"
cp "$GRUB_EFI" "$ISODIR/EFI/boot/grubx64.efi"
cp "$MOKMGR"   "$ISODIR/EFI/boot/mmx64.efi"

# Configurazione GRUB del supporto live
cp "$SRC/build/iso/grub.cfg" "$ISODIR/boot/grub/grub.cfg"
sed -i "s/@NAME@/$HORIZON_NAME $HORIZON_RELEASE $HORIZON_CODENAME/g" "$ISODIR/boot/grub/grub.cfg"
# Tema GRUB generato dallo stage 40 (stesso tema del sistema installato)
if [[ -d "$CHROOT/usr/share/grub/themes/horizon" ]]; then
  mkdir -p "$ISODIR/boot/grub/themes"
  rsync -a --delete "$CHROOT/usr/share/grub/themes/horizon/" "$ISODIR/boot/grub/themes/horizon/"
fi

# BIOS legacy: immagine El Torito GRUB i386-pc
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$ISODIR/boot/grub/i386-pc/eltorito.img" \
  biosdisk iso9660 part_msdos part_gpt fat ext2 normal search search_fs_file search_label \
  configfile linux echo test ls cat gzio all_video gfxterm gfxterm_background gfxmenu font png jpeg serial terminal
cp /usr/lib/grub/i386-pc/*.mod /usr/lib/grub/i386-pc/*.lst "$ISODIR/boot/grub/i386-pc/" 2>/dev/null || true

# Partizione EFI (FAT) per l'avvio UEFI da USB/CD
EFIIMG=$WORK/efi.img
rm -f "$EFIIMG"
mkfs.msdos -C -n HORIZONEFI "$EFIIMG" 10240 >/dev/null
mmd -i "$EFIIMG" ::/EFI ::/EFI/boot
mcopy -i "$EFIIMG" "$ISODIR/EFI/boot/bootx64.efi" "$ISODIR/EFI/boot/grubx64.efi" \
                   "$ISODIR/EFI/boot/mmx64.efi" ::/EFI/boot/

# md5sum per la verifica integrità di casper
( cd "$ISODIR" && find . -type f ! -name md5sum.txt ! -path './boot/grub/i386-pc/*' -print0 \
    | xargs -0 md5sum > md5sum.txt )

rm -f "$OUT/$ISO_NAME"
xorriso -as mkisofs -r -V "$ISO_LABEL" -o "$OUT/$ISO_NAME" \
  -J -joliet-long -l -iso-level 3 \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img \
  -partition_offset 16 --mbr-force-bootable \
  -append_partition 2 28732ac11ff8d211ba4b00a0c93ec93b "$EFIIMG" -appended_part_as_gpt \
  -iso_mbr_part_type a2a0d0ebe5b9334487c068b6b72699c7 \
  -c /boot.catalog \
  -b /boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e '--interval:appended_partition_2:all::' -no-emul-boot \
  "$ISODIR"

( cd "$OUT" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256" )
# Firma della ISO: Horizon Recovery la controlla prima di reinstallare Horizon OS
if [[ -f $SRC/keys/horizon-update.key ]]; then
  openssl pkeyutl -sign -inkey "$SRC/keys/horizon-update.key" -rawin -in "$OUT/$ISO_NAME.sha256" -out "$OUT/$ISO_NAME.sha256.sig"
else
  log "ATTENZIONE: manca keys/horizon-update.key, la ISO non è firmata"
fi
log "ISO: $OUT/$ISO_NAME ($(du -h "$OUT/$ISO_NAME" | cut -f1))"
