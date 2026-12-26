# Stage 96: Horizon Recovery — ISO avviabile da USB, e sorgente dei file che "Disinstalla Horizon OS" mette sul disco
# Ha un suo piccolo chroot (/work/recovery/chroot), indipendente da quello di Horizon OS.
RC=$WORK/recovery/chroot
RI=$WORK/recovery/iso
KEYFILE=$SRC/keys/horizon-update.key
[[ -f $KEYFILE ]] || die "manca keys/horizon-update.key (make update-key)"
[[ -f $WORK/recovery/.base && $WORK/recovery/.base -nt $SRC/recovery/packages.list ]] || bash "$SRC/recovery/bootstrap.sh"
KVER=$(ls "$RC/lib/modules" | sort -V | tail -1)

# --- app, servizi, avvio ---
rec_umount() { local CHROOT=$RC; chroot_umount; }
trap 'chroot_umount; rec_umount' EXIT
rec_mount() { local CHROOT=$RC; chroot_mount; }
rec_mount
A=$RC/usr/lib/horizon-recovery
rm -rf "$A"; mkdir -p "$A/common" "$RC/usr/share/horizon/keys"
install -m755 "$SRC/recovery/app/main.py" "$SRC/recovery/app/engine.py" "$SRC/recovery/system/setup" "$A/"
rsync -a "$SRC/recovery/app/qml" "$A/"
rsync -a "$SRC/apps/common/qml/" "$A/common/"
rsvg-convert -w 256 -h 256 "$SRC/branding/assets/logo.svg" -o "$A/logo.png"; rm -f "$A/logo.svg"   # niente SVG: nella Recovery manca il plugin di Qt
install -m644 "$SRC/config/keys/horizon-update.pub" "$RC/usr/share/horizon/keys/"
install -m644 "$SRC"/recovery/system/*.service "$RC/etc/systemd/system/"
install -Dm755 "$SRC/recovery/initramfs/hook" "$RC/etc/initramfs-tools/hooks/horizonrec"
install -Dm644 "$SRC/recovery/initramfs/horizonrec" "$RC/etc/initramfs-tools/scripts/horizonrec"
printf 'MODULES=most\nCOMPRESS=zstd\nRESUME=none\n' > "$RC/etc/initramfs-tools/conf.d/horizonrec.conf"
echo horizon-recovery > "$RC/etc/hostname"
printf '127.0.0.1 localhost horizon-recovery\n::1 localhost\n' > "$RC/etc/hosts"
: > "$RC/etc/fstab"; : > "$RC/etc/machine-id"
mkdir -p "$RC/etc/NetworkManager/conf.d"
printf '[keyfile]\nunmanaged-devices=none\n[device]\nwifi.scan-rand-mac-address=no\n' > "$RC/etc/NetworkManager/conf.d/10-horizon.conf"
printf 'kernel.apparmor_restrict_unprivileged_userns=0\nkernel.printk=1 4 1 7\n' > "$RC/etc/sysctl.d/60-horizon-recovery.conf"
printf 'recovery ALL=(root) NOPASSWD: /usr/lib/horizon-recovery/engine.py, /usr/bin/systemctl reboot, /usr/bin/systemctl poweroff\n' > "$RC/etc/sudoers.d/recovery"
chmod 440 "$RC/etc/sudoers.d/recovery"
cat > "$RC/usr/lib/os-release" <<EOF
PRETTY_NAME="Horizon Recovery $RECOVERY_VERSION"
NAME="Horizon Recovery"
VERSION_ID="$RECOVERY_VERSION"
ID=horizon-recovery
ID_LIKE="ubuntu debian"
VENDOR_NAME="$HORIZON_VENDOR"
HOME_URL="$HORIZON_URL"
EOF
rin() { chroot "$RC" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 "$@"; }
rin id recovery >/dev/null 2>&1 || rin useradd -m -s /bin/bash -G video,render,input recovery
rin passwd -l root >/dev/null
ln -sf ../run/systemd/resolve/stub-resolv.conf "$RC/etc/resolv.conf"
rin systemctl -q set-default multi-user.target
rin systemctl -q enable NetworkManager systemd-resolved systemd-timesyncd horizon-recovery-setup.service horizon-recovery-ui.service
rin systemctl -q mask getty@tty1.service apt-daily.timer apt-daily-upgrade.timer e2scrub_all.timer fstrim.timer \
  NetworkManager-wait-online.service systemd-networkd.service systemd-networkd-wait-online.service 2>/dev/null || true
rin update-initramfs -u -k "$KVER" 2>&1 | tail -2
rin lsinitramfs "/boot/initrd.img-$KVER" | grep -q 'scripts/horizonrec' || die "initramfs della Recovery senza horizonrec"
rec_umount
rm -f "$RC/usr/sbin/policy-rc.d"

# --- file del supporto ---
rm -rf "$RI"; mkdir -p "$RI"/{horizon-recovery,EFI/boot,boot/grub/i386-pc,.disk}
cp "$RC/boot/vmlinuz-$KVER" "$RI/horizon-recovery/vmlinuz"
cp "$RC/boot/initrd.img-$KVER" "$RI/horizon-recovery/initrd"
# Fuori: firmware di schede video, audio e telefoni (qui la grafica è quella base del PC), kernel già sulla ISO, cache
cat > "$WORK/recovery/exclude" <<'EOF'
boot/*
var/cache/apt/*
var/lib/apt/lists/*
var/log/*
var/lib/dpkg/info/*.md5sums
usr/share/doc/*
usr/share/man/*
usr/share/info/*
usr/lib/firmware/amdgpu
usr/lib/firmware/nvidia
usr/lib/firmware/radeon
usr/lib/firmware/i915
usr/lib/firmware/xe
usr/lib/firmware/amdtee
usr/lib/firmware/amdnpu
usr/lib/firmware/intel/avs
usr/lib/firmware/intel/sof*
usr/lib/firmware/intel/catpt
usr/lib/firmware/intel/ipu*
usr/lib/firmware/intel/vpu
usr/lib/firmware/intel/ice
usr/lib/firmware/qcom
usr/lib/firmware/mellanox
usr/lib/firmware/netronome
usr/lib/firmware/liquidio
usr/lib/firmware/dpaa2
usr/lib/firmware/qed
usr/lib/firmware/cirrus
usr/lib/firmware/ti
usr/lib/firmware/arm
usr/lib/firmware/rockchip
usr/lib/firmware/imx
usr/lib/firmware/mrvl/prestera
usr/lib/x86_64-linux-gnu/libclang*
usr/lib/x86_64-linux-gnu/libLLVM.so.21*
usr/lib/modules/*/kernel/sound
usr/lib/modules/*/kernel/drivers/gpu/drm/amd
usr/lib/modules/*/kernel/drivers/gpu/drm/nouveau
usr/lib/modules/*/kernel/drivers/gpu/drm/xe
usr/lib/modules/*/kernel/drivers/media
usr/lib/modules/*/kernel/drivers/infiniband
EOF
mksquashfs "$RC" "$RI/horizon-recovery/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 19 -b 1M -quiet -no-progress \
  -wildcards -ef "$WORK/recovery/exclude"
log "Recovery: squashfs $(du -h "$RI/horizon-recovery/filesystem.squashfs" | cut -f1), initrd $(du -h "$RI/horizon-recovery/initrd" | cut -f1)"

echo "Horizon Recovery $RECOVERY_VERSION - $ARCH ($(date -u +%Y%m%d))" > "$RI/.disk/info"
cp /usr/lib/shim/shimx64.efi.signed "$RI/EFI/boot/bootx64.efi"
cp /usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed "$RI/EFI/boot/grubx64.efi"
cp /usr/lib/shim/mmx64.efi "$RI/EFI/boot/mmx64.efi"
mkdir -p "$RI/boot/grub/themes"
rsync -a "$CHROOT/usr/share/grub/themes/horizon/" "$RI/boot/grub/themes/horizon/"
cp "$SRC/recovery/grub.cfg" "$RI/boot/grub/grub.cfg"
grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$RI/boot/grub/i386-pc/eltorito.img" \
  biosdisk iso9660 part_msdos part_gpt fat ext2 normal search search_fs_file search_label \
  configfile linux echo test ls cat gzio all_video gfxterm gfxterm_background gfxmenu font png jpeg serial terminal
cp /usr/lib/grub/i386-pc/*.mod /usr/lib/grub/i386-pc/*.lst "$RI/boot/grub/i386-pc/"
RE=$WORK/recovery/efi.img
rm -f "$RE"; mkfs.msdos -C -n HZRECEFI "$RE" 10240 >/dev/null
mmd -i "$RE" ::/EFI ::/EFI/boot
mcopy -i "$RE" "$RI"/EFI/boot/*.efi ::/EFI/boot/

# --- firma (stessa chiave degli aggiornamenti) ---
(cd "$RI" && find . -type f ! -name 'SHA256SUMS*' ! -path './boot/grub/i386-pc/*' -print0 | sort -z | xargs -0 sha256sum | sed 's|  \./|  |' > SHA256SUMS)
openssl pkeyutl -sign -inkey "$KEYFILE" -rawin -in "$RI/SHA256SUMS" -out "$RI/SHA256SUMS.sig"

mkdir -p "$OUT/recovery"
RO=$OUT/recovery/$RECOVERY_ISO_NAME
rm -f "$RO"
xorriso -as mkisofs -r -V HZ_RECOVERY -A "HORIZON-RECOVERY $RECOVERY_VERSION" -publisher "$HORIZON_VENDOR" -o "$RO" \
  -J -joliet-long -l -iso-level 3 \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img -partition_offset 16 --mbr-force-bootable \
  -append_partition 2 28732ac11ff8d211ba4b00a0c93ec93b "$RE" -appended_part_as_gpt \
  -iso_mbr_part_type a2a0d0ebe5b9334487c068b6b72699c7 -c /boot.catalog \
  -b /boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e '--interval:appended_partition_2:all::' -no-emul-boot "$RI" 2>&1 | tail -1
(cd "$OUT/recovery" && sha256sum "$RECOVERY_ISO_NAME" > "$RECOVERY_ISO_NAME.sha256")
trap chroot_umount EXIT
log "Horizon Recovery: $RO ($(du -h "$RO" | cut -f1))"
