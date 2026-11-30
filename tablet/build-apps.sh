#!/bin/bash
# Compila le app Android di Horizon OS Tablet senza Gradle: aapt + javac + dx + apksigner (strumenti
# di Ubuntu). Horizon Launcher (Home con la barra a pillola) e Horizon Kinect (secondo schermo del PC).
# Gira nel container horizon-tablet-tools con la repo montata in /src:
#   docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-apps.sh
set -euo pipefail
SRC=/src
JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
KEYS=$SRC/keys
OUTDIR=$SRC/tablet/work

# Chiave di firma (locale in keys/, esclusa da git): la stessa per tutte le versioni, serve ad aggiornare
mkdir -p "$KEYS"
if [[ ! -f $KEYS/horizon-tablet.jks ]]; then
  head -c 24 /dev/urandom | base64 | tr -d '/+=' > "$KEYS/horizon-tablet.pass"
  keytool -genkeypair -keystore "$KEYS/horizon-tablet.jks" -alias horizon -keyalg RSA -keysize 3072 \
    -validity 10000 -storepass "$(cat "$KEYS/horizon-tablet.pass")" -dname "CN=Horizon OS Tablet" >/dev/null 2>&1
  echo "creata la chiave $KEYS/horizon-tablet.jks (fanne una copia: serve per aggiornare le app)"
fi

build() {  # cartella sorgente, nome dell'APK, icona SVG
  local L=$SRC/tablet/$1 NAME=$2 ICON=$3
  local OUT=$OUTDIR/$1
  rm -rf "$OUT"; mkdir -p "$OUT"/{res/drawable,assets,classes,gen}
  rsvg-convert -w 192 -h 192 "$ICON" -o "$OUT/res/drawable/ic_launcher.png"
  [[ -d $L/assets ]] && cp -r "$L/assets/." "$OUT/assets/"
  [[ $1 == launcher ]] && python3 - "$SRC/branding/assets/wallpaper.jpg" "$OUT/assets/wallpaper.jpg" <<'PY2'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
im.thumbnail((2560, 2560))
im.save(sys.argv[2], "JPEG", quality=86, optimize=True)
PY2
  local MIN
  MIN=$(sed -n 's/.*android:minSdkVersion="\([0-9]*\)".*/\1/p' "$L/AndroidManifest.xml" | head -1)
  aapt package -f -m -J "$OUT/gen" -M "$L/AndroidManifest.xml" -S "$OUT/res" -A "$OUT/assets" \
    -I "$JAR" --min-sdk-version "$MIN" --target-sdk-version 34 -F "$OUT/unsigned.apk"
  javac -nowarn -source 8 -target 8 -bootclasspath "$JAR" -d "$OUT/classes" \
    $(find "$L/src" "$OUT/gen" -name '*.java') 2>&1 | grep -v -E 'warning: \[options\]|^[0-9]+ warnings?$' || true
  [[ -n $(find "$OUT/classes" -name '*.class' | head -1) ]] || { echo "compilazione di $NAME fallita"; exit 1; }
  dalvik-exchange --dex --min-sdk-version="$MIN" --output="$OUT/classes.dex" "$OUT/classes"
  (cd "$OUT" && zip -q -j unsigned.apk classes.dex)
  zipalign -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
  apksigner sign --ks "$KEYS/horizon-tablet.jks" --ks-key-alias horizon \
    --ks-pass "file:$KEYS/horizon-tablet.pass" --out "$OUT/$NAME.apk" "$OUT/aligned.apk"
  apksigner verify "$OUT/$NAME.apk"
  # copia con la versione nel nome: è il file da trascinare nella release GitHub (aggiornamento via Internet)
  local ver
  ver=$(sed -n 's/.*android:versionName="\([^"]*\)".*/\1/p' "$L/AndroidManifest.xml" | head -1)
  mkdir -p "$OUTDIR/out/app"
  cp "$OUT/$NAME.apk" "$OUTDIR/out/app/$NAME-$ver.apk"
  ls -l "$OUT/$NAME.apk"
}

# Icona del launcher: logo Horizon su fondo scuro arrotondato
mkdir -p "$OUTDIR"
cat > "$OUTDIR/launcher-icon.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="0 0 192 192">
  <rect width="192" height="192" rx="44" fill="#1a0f22"/>
  <g transform="translate(32 32) scale(0.5)" fill="#cc4df0">
    <rect x="52" y="36" width="44" height="184" rx="6"/><rect x="160" y="36" width="44" height="184" rx="6"/>
    <rect x="90" y="108" width="76" height="40"/>
  </g>
</svg>
SVG
build launcher HorizonLauncher "$OUTDIR/launcher-icon.svg"
build kinect HorizonKinect "$SRC/apps/icons/horizon-kinect.svg"
build setup HorizonSetup "$OUTDIR/launcher-icon.svg"
