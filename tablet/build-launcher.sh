#!/bin/bash
# Compila Horizon Launcher (APK) senza Gradle: aapt + javac + dx + apksigner (strumenti di Ubuntu).
# Gira nel container horizon-tablet-tools con la repo montata in /src:
#   docker run --rm --platform linux/amd64 -v "$PWD":/src horizon-tablet-tools bash /src/tablet/build-launcher.sh
set -euo pipefail
SRC=/src
L=$SRC/tablet/launcher
OUT=$SRC/tablet/work/launcher
JAR=/usr/lib/android-sdk/platforms/android-23/android.jar
KEYS=$SRC/keys
rm -rf "$OUT"; mkdir -p "$OUT"/{res/drawable,assets,classes,gen}

# Icona (logo Horizon su fondo scuro arrotondato) e sfondo predefinito
cat > "$OUT/icon.svg" <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="0 0 192 192">
  <rect width="192" height="192" rx="44" fill="#1a0f22"/>
  <g transform="translate(32 32) scale(0.5)" fill="#cc4df0">
    <rect x="52" y="36" width="44" height="184" rx="6"/><rect x="160" y="36" width="44" height="184" rx="6"/>
    <rect x="90" y="108" width="76" height="40"/>
  </g>
</svg>
SVG
rsvg-convert -w 192 -h 192 "$OUT/icon.svg" -o "$OUT/res/drawable/ic_launcher.png"
python3 - "$SRC/branding/assets/wallpaper.jpg" "$OUT/assets/wallpaper.jpg" <<'PY'
import sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB")
im.thumbnail((2560, 2560))
im.save(sys.argv[2], "JPEG", quality=86, optimize=True)
PY

# Risorse + manifest -> R.java e APK senza codice
aapt package -f -m -J "$OUT/gen" -M "$L/AndroidManifest.xml" -S "$OUT/res" -A "$OUT/assets" \
  -I "$JAR" --min-sdk-version 29 --target-sdk-version 34 -F "$OUT/unsigned.apk"

# Java -> bytecode Java 8 -> DEX
javac -nowarn -source 8 -target 8 -bootclasspath "$JAR" -d "$OUT/classes" \
  $(find "$L/src" "$OUT/gen" -name '*.java') 2>&1 | grep -v -E 'warning: \[options\]|^[0-9]+ warnings?$' || true
[[ -f $OUT/classes/org/horizon/launcher/HomeActivity.class ]] || { echo "compilazione fallita"; exit 1; }
dalvik-exchange --dex --min-sdk-version=26 --output="$OUT/classes.dex" "$OUT/classes"
(cd "$OUT" && zip -q -j unsigned.apk classes.dex)

# Firma (chiave locale in keys/, esclusa da git)
mkdir -p "$KEYS"
if [[ ! -f $KEYS/horizon-tablet.jks ]]; then
  head -c 24 /dev/urandom | base64 | tr -d '/+=' > "$KEYS/horizon-tablet.pass"
  keytool -genkeypair -keystore "$KEYS/horizon-tablet.jks" -alias horizon -keyalg RSA -keysize 3072 \
    -validity 10000 -storepass "$(cat "$KEYS/horizon-tablet.pass")" -dname "CN=Horizon OS Tablet" >/dev/null 2>&1
  echo "creata la chiave $KEYS/horizon-tablet.jks (fanne una copia: serve per aggiornare il launcher)"
fi
zipalign -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
apksigner sign --ks "$KEYS/horizon-tablet.jks" --ks-key-alias horizon \
  --ks-pass "file:$KEYS/horizon-tablet.pass" --out "$OUT/HorizonLauncher.apk" "$OUT/aligned.apk"
apksigner verify "$OUT/HorizonLauncher.apk"
ls -l "$OUT/HorizonLauncher.apk"
