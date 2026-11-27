# Stage 10: sistema base minimo con debootstrap (variant minbase)
if [[ -x "$CHROOT/usr/bin/apt-get" && -f "$WORK/.bootstrap-done" ]]; then
  log "chroot già presente, salto debootstrap (CLEAN=1 per rifarlo)"
else
  rm -rf "$CHROOT"; mkdir -p "$CHROOT"
  debootstrap --arch="$ARCH" --variant=minbase \
    --components="${COMPONENTS// /,}" \
    "$UBUNTU_CODENAME" "$CHROOT" "$MIRROR"
  touch "$WORK/.bootstrap-done"
fi
