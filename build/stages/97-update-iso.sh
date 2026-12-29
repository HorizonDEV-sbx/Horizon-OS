# Stage 97: ISO di aggiornamento (UPDATE_BASE -> HORIZON_VERSION), firmata con Ed25519
#
# Contiene solo ciò che è cambiato rispetto a releases/$UPDATE_BASE.manifest: i pacchetti Ubuntu
# con versione diversa, quelli nuovi e horizon-os-core. Formato: apps/updater/engine.py.
BASE_MANIFEST=$SRC/releases/$UPDATE_BASE.manifest
KEYFILE=${UPDATE_KEY:-$SRC/keys/horizon-update.key}

# Il manifesto di questa versione diventa la base dei prossimi aggiornamenti (da salvare in git)
mkdir -p "$SRC/releases"
[[ -n ${VERSION_OVERRIDE:-} ]] || cp "$WORK/filesystem.manifest" "$SRC/releases/$HORIZON_VERSION.manifest"

if [[ -z ${UPDATE_BASE:-} || ! -f $BASE_MANIFEST ]]; then
  log "nessun manifesto di base ($BASE_MANIFEST): salto la ISO di aggiornamento"
  return 0
fi
[[ -f $KEYFILE ]] || die "manca la chiave di firma $KEYFILE (make update-key)"
openssl pkey -in "$KEYFILE" -pubout | cmp -s - "$SRC/config/keys/horizon-update.pub" \
  || die "la chiave $KEYFILE non corrisponde a config/keys/horizon-update.pub"

U=$WORK/update
rm -rf "$U"; mkdir -p "$U"/{repo,scripts,tools}

# --- pacchetti cambiati o nuovi (esclusi quelli del solo sistema live) ---
LIVE_ONLY="calamares calamares-data casper horizon-os-core"
python3 - "$BASE_MANIFEST" "$WORK/filesystem.manifest" "$LIVE_ONLY" > "$WORK/update-pkgs.txt" <<'PY'
import sys
def load(p):
    d = {}
    for line in open(p):
        f = line.split()
        if len(f) >= 2:
            d[f[0]] = f[1]
    return d
base, new, live = load(sys.argv[1]), load(sys.argv[2]), set(sys.argv[3].split())
for p, v in sorted(new.items()):
    if p not in live and base.get(p) != v:
        print(p, v, "new" if p not in base else "changed")
PY
# Pacchetti da installare se mancano: il .deb serve sempre, anche quando la versione non è cambiata
FORCE=$(read_list "$SRC/config/packages/update-install.list" | tr '\n' ' ')
for p in $FORCE; do
  grep -q "^$p " "$WORK/update-pkgs.txt" && continue
  v=$(awk -v p="$p" '$1==p{print $2}' "$WORK/filesystem.manifest")
  [[ -n $v ]] || die "update-install.list: $p non è nel sistema"
  echo "$p $v changed" >> "$WORK/update-pkgs.txt"
done
log "pacchetti da includere: $(wc -l < "$WORK/update-pkgs.txt") ($(grep -c ' new$' "$WORK/update-pkgs.txt" || true) nuovi)"

chroot_mount
in_chroot apt-get -q update >/dev/null
mkdir -p "$CHROOT/tmp/upd"
missing=""
while read -r p v _kind; do
  fname="${p}_${v/:/%3a}_"
  hit=$(ls "$WORK/debcache/${fname}"*.deb "$WORK/cache/${fname}"*.deb 2>/dev/null | head -1 || true)
  if [[ -n $hit ]]; then cp "$hit" "$U/repo/"; continue; fi
  (cd "$CHROOT/tmp/upd" && chroot "$CHROOT" sh -c "cd /tmp/upd && apt-get -q download '$p=$v'" >/dev/null 2>&1) \
    || missing+="$p=$v "
done < "$WORK/update-pkgs.txt"
mv "$CHROOT"/tmp/upd/*.deb "$U/repo/" 2>/dev/null || true

# Librerie a 32 bit (i386): Steam le installa sui PC (libc6:i386, libsmartcols1:i386, mesa…). Un pacchetto
# "Multi-Arch: same" deve avere la stessa versione per amd64 e i386: senza la versione i386 nella ISO, APT
# tiene ferma la libreria e rimuove altro (0.2.8 -> 0.3.0: "rimuoverebbe util-linux-extra").
# Per ogni libreria cambiata mettiamo anche la versione i386, se esiste: chi non ha i386 non la usa.
I386=""
while read -r p v _kind; do
  deb=$(ls "$U/repo/${p}_${v/:/%3a}_"*.deb 2>/dev/null | head -1 || true)
  [[ -n $deb && $(dpkg-deb -f "$deb" Multi-Arch) == same && $(dpkg-deb -f "$deb" Architecture) == amd64 ]] && I386+="$p=$v "
done < "$WORK/update-pkgs.txt"
if [[ -n $I386 ]]; then
  ARCHS=(-o APT::Architectures::=amd64 -o APT::Architectures::=i386)
  in_chroot apt-get -q "${ARCHS[@]}" update >/dev/null
  mkdir -p "$CHROOT/tmp/upd386"
  miss386=""
  for pv in $I386; do
    chroot "$CHROOT" sh -c "cd /tmp/upd386 && apt-get -q ${ARCHS[*]} download '${pv%%=*}:i386=${pv#*=}'" >/dev/null 2>&1 \
      || miss386+="${pv%%=*} "
  done
  n386=$(ls "$CHROOT"/tmp/upd386/*.deb 2>/dev/null | wc -l)
  mv "$CHROOT"/tmp/upd386/*.deb "$U/repo/" 2>/dev/null || true
  rm -rf "$CHROOT/tmp/upd386"
  log "librerie i386: $n386 incluse${miss386:+, senza versione i386: $miss386}"
fi
rm -rf "$CHROOT/tmp/upd" "$CHROOT"/var/lib/apt/lists/*
chroot_umount
[[ -z $missing ]] || die "pacchetti non scaricabili: $missing"
dpkg-deb --fsys-tarfile "$WORK/core/horizon-os-core_${HORIZON_VERSION}_all.deb" | tar -t >/dev/null \
  || die "horizon-os-core rovinato: rifare lo stage 85 (su Mac prima: make emulation)"
cp "$WORK/core/horizon-os-core_${HORIZON_VERSION}_all.deb" "$U/repo/"

# Pacchetti nuovi installati esplicitamente (apt-mark manual): l'aggiornamento li installa
NEW_MANUAL=$(comm -12 <(awk '$3=="new"{print $1}' "$WORK/update-pkgs.txt" | sort) <(sort "$WORK/manual.txt") | tr '\n' ' ')$FORCE
REMOVE=$(read_list "$SRC/config/packages/update-remove.list" 2>/dev/null | tr '\n' ' ' || true)

(cd "$U/repo" && apt-ftparchive packages . > Packages && gzip -9k Packages \
   && apt-ftparchive -o APT::FTPArchive::Release::Origin="Horizon OS" release . > Release)

# --- manifesto, script, strumenti ---
KERNEL=false; grep -q '^linux-image-' "$WORK/update-pkgs.txt" && KERNEL=true
NOTES=$SRC/releases/$HORIZON_VERSION.md
python3 - "$U/horizon-update.json" "$HORIZON_VERSION" "$UPDATE_BASE" "$NOTES" "$NEW_MANUAL" "$REMOVE" \
         "$(ls "$U"/repo/*.deb | wc -l)" "$KERNEL" <<'PY'
import datetime, json, os, sys
out, ver, base, notes, inst, rem, n, kernel = sys.argv[1:]
lines = []
if os.path.exists(notes):
    lines = [l.strip()[2:].strip() for l in open(notes, encoding="utf-8") if l.strip().startswith(("- ", "* "))]
json.dump({"format": 1, "name": "Horizon OS", "version": ver, "min_version": base,
           "date": datetime.date.today().isoformat(), "title": f"Horizon OS {ver}",
           "notes": lines, "install": inst.split(), "remove": rem.split(),
           "core_package": "horizon-os-core", "packages": int(n), "kernel": kernel == "true"},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY
install -m755 "$SRC/build/update/post-update.sh" "$U/scripts/post-update"
install -m755 "$SRC/apps/updater/engine.py" "$U/tools/horizon-update"
install -m644 "$SRC/config/keys/horizon-update.pub" "$U/tools/horizon-update.pub"
cat > "$U/LEGGIMI.txt" <<EOF
$HORIZON_NAME $HORIZON_VERSION - ISO di aggiornamento (da $UPDATE_BASE o successive)

Non serve masterizzarla. Copiala sul PC con Horizon OS nella cartella "Aggiornamenti"
della tua home (oppure inviala con LocalSend, o lasciala su una chiavetta USB) e apri
l'app "Aggiornamenti": la trova da sola.

Da Horizon OS 0.1.0 (senza l'app): sudo mount -o loop,ro FILE.iso /mnt
  sudo /mnt/tools/horizon-update apply FILE.iso --trust-iso-key
EOF

# --- firma: SHA256SUMS di tutti i file + firma Ed25519 ---
(cd "$U" && find . -type f ! -name SHA256SUMS ! -name SHA256SUMS.sig -print0 | sort -z \
   | xargs -0 sha256sum | sed 's|  \./|  |' > SHA256SUMS)
openssl pkeyutl -sign -inkey "$KEYFILE" -rawin -in "$U/SHA256SUMS" -out "$U/SHA256SUMS.sig"
openssl pkeyutl -verify -pubin -inkey "$SRC/config/keys/horizon-update.pub" -rawin \
  -in "$U/SHA256SUMS" -sigfile "$U/SHA256SUMS.sig" >/dev/null || die "verifica della firma fallita"

UPD_DIR=updates; [[ -n ${VERSION_OVERRIDE:-} ]] && UPD_DIR=updates-test   # le ISO di prova a parte
mkdir -p "$OUT/$UPD_DIR"
rm -f "$OUT/$UPD_DIR/$UPDATE_ISO_NAME"
VOL="HZ_UPD_${HORIZON_VERSION//[^0-9A-Za-z]/_}"
xorriso -as mkisofs -r -J -joliet-long -iso-level 3 -V "${VOL:0:32}" \
  -A "HORIZON-OS-UPDATE $HORIZON_VERSION FROM $UPDATE_BASE" -publisher "$HORIZON_NAME" \
  -o "$OUT/$UPD_DIR/$UPDATE_ISO_NAME" "$U" 2>&1 | grep -v '^xorriso : UPDATE' | tail -2
(cd "$OUT/$UPD_DIR" && sha256sum "$UPDATE_ISO_NAME" > "$UPDATE_ISO_NAME.sha256")
log "ISO di aggiornamento: $OUT/$UPD_DIR/$UPDATE_ISO_NAME ($(du -h "$OUT/$UPD_DIR/$UPDATE_ISO_NAME" | cut -f1)," \
    "$(ls "$U"/repo/*.deb | wc -l) pacchetti)"
