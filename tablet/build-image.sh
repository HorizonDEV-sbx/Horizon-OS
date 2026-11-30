#!/bin/bash
# Horizon OS Tablet: parte dalla GSI LineageOS 21 (Android 14, arm64 bgN) e aggiunge Horizon:
# animazione di avvio, Horizon Launcher (barra a pillola, Start, sfondo), nome nel build.prop.
# Modifica l'ext4 con debugfs (niente mount): ogni file nuovo riceve modo, proprietario ed etichetta
# SELinux u:object_r:system_file:s0 come quelli originali.
#   docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-image.sh
set -euo pipefail
VERSION=0.1.0
SRC=/src
W=$SRC/tablet/work
BASE_GZ=$(ls "$W"/download/lineage-21.0-*-arm64_bgN-signed.img.gz | tail -1)
OUT=$W/out
IMG=$W/horizon.img
NAME=horizon-os-tablet-$VERSION-arm64_bgN
mkdir -p "$OUT"
log() { echo "[tablet] $*"; }

log "base: $(basename "$BASE_GZ")"
gunzip -c "$BASE_GZ" > "$W/base.img"
BASE_BYTES=$(stat -c %s "$W/base.img")
BASE_BLOCKS=$(( BASE_BYTES / 4096 ))

# L'ext4 della GSI ha shared_blocks (deduplicato, solo lettura): si allarga, si separano i blocchi
cp --sparse=always "$W/base.img" "$IMG"
truncate -s 4G "$IMG"
resize2fs -f "$IMG" >/dev/null 2>&1
e2fsck -fy -E unshare_blocks "$IMG" >/dev/null 2>&1 || [[ $? -le 1 ]]

printf 'u:object_r:system_file:s0\0' > "$W/label"
dbg() { debugfs -w -R "$1" "$IMG" >/dev/null 2>&1; }
put() {  # file locale, percorso nell'immagine, modo
  local src=$1 dst=$2 mode=$3
  dbg "rm $dst" || true
  dbg "write $src $dst"
  dbg "sif $dst mode 0100$mode"
  dbg "sif $dst uid 0"
  dbg "sif $dst gid 0"
  dbg "ea_set -f $W/label $dst security.selinux"
  debugfs -R "stat $dst" "$IMG" 2>/dev/null | grep -q "Size: $(stat -c %s "$src")" || { echo "scrittura fallita: $dst"; exit 1; }
}
mkd() {
  dbg "mkdir $1" || true
  dbg "sif $1 mode 040755"
  dbg "sif $1 uid 0"
  dbg "sif $1 gid 0"
  dbg "ea_set -f $W/label $1 security.selinux"
}

# --- animazione di avvio (bootanimation-dark.zip è un collegamento a questa) ---
python3 "$SRC/tablet/build-bootanim.py" "$W/bootanimation.zip"
put "$W/bootanimation.zip" /system/product/media/bootanimation.zip 644
log "animazione di avvio Horizon"

# --- Horizon Launcher ---
[[ -f $W/launcher/HorizonLauncher.apk ]] || bash "$SRC/tablet/build-launcher.sh"
mkd /system/product/app/HorizonLauncher
put "$W/launcher/HorizonLauncher.apk" /system/product/app/HorizonLauncher/HorizonLauncher.apk 644
log "Horizon Launcher"

# --- nome e versione ---
debugfs -R "dump /system/build.prop $W/build.prop" "$IMG" >/dev/null 2>&1
base_id=$(sed -n 's/^ro.build.display.id=//p' "$W/build.prop")
sed -i "s|^ro.build.display.id=.*|ro.build.display.id=Horizon OS Tablet $VERSION (LineageOS 21 GSI)|" "$W/build.prop"
grep -q '^ro.horizon.version=' "$W/build.prop" || cat >> "$W/build.prop" <<EOF

# Horizon OS Tablet
ro.horizon.version=$VERSION
ro.horizon.base=$base_id
EOF
put "$W/build.prop" /system/build.prop 600
log "build.prop: Horizon OS Tablet $VERSION"

# --- controllo e dimensione finale: mai più grande della GSI originale (che entra nella partizione) ---
e2fsck -fn "$IMG" >/dev/null 2>&1 || { e2fsck -fn "$IMG" | tail -5; echo "filesystem con errori"; exit 1; }
resize2fs -M "$IMG" >/dev/null 2>&1
MIN=$(dumpe2fs -h "$IMG" 2>/dev/null | awk -F: '/^Block count/{gsub(/ /,"",$2); print $2}')
(( MIN <= BASE_BLOCKS )) || { echo "immagine troppo grande: $MIN blocchi > $BASE_BLOCKS della GSI originale"; exit 1; }
resize2fs "$IMG" "$BASE_BLOCKS" >/dev/null 2>&1
truncate -s "$BASE_BYTES" "$IMG"
e2fsck -fn "$IMG" >/dev/null 2>&1 || { echo "filesystem con errori dopo il ridimensionamento"; exit 1; }
FREE=$(dumpe2fs -h "$IMG" 2>/dev/null | awk -F: '/^Free blocks/{gsub(/ /,"",$2); print $2}')
log "dimensione: $BASE_BYTES byte come la GSI originale ($(( FREE * 4 / 1024 )) MB liberi)"

mv "$IMG" "$OUT/$NAME.img"
rm -f "$W/base.img"

# --- vbmeta vuoto con la verifica disattivata (flag 2), come "avbtool make_vbmeta_image --flags 2" ---
python3 - "$OUT/vbmeta-disabled.img" <<'PY'
import struct, sys
h = bytearray(256)
h[0:4] = b"AVB0"
struct.pack_into(">II", h, 4, 1, 0)          # libavb richiesta 1.0
struct.pack_into(">I", h, 120, 2)            # flags: AVB_VBMETA_IMAGE_FLAGS_VERIFICATION_DISABLED
h[128:128 + 13] = b"avbtool 1.2.0"
open(sys.argv[1], "wb").write(bytes(h) + b"\0" * (4096 - 256))
PY

# compressa per la pubblicazione (GitHub: massimo 2 GB per file)
gzip -6 -kf "$OUT/$NAME.img"
(cd "$OUT" && sha256sum "$NAME.img" "$NAME.img.gz" vbmeta-disabled.img > "$NAME.sha256")
log "pronto: $OUT/$NAME.img"
ls -l "$OUT"
