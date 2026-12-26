# Stage 40: branding Horizon OS (logo, Plymouth, GRUB, Plasma, SDDM, GTK)
# Asset sorgente: branding/assets (vedi README → "Sostituire gli asset")
chroot_mount

B=$SRC/branding
A=$B/assets
pick() { for f in "$@"; do [[ -f $f ]] && { echo "$f"; return 0; }; done; return 1; }
LOGO_SVG=$(pick "$A/logo.svg" "$A/logo-pieno.svg")                   || die "manca il logo"
START_SVG=$(pick "$A/start-icon.svg")      || die "manca l'icona Start"
WALLPAPER=$(pick "$A/wallpaper.jpg" "$A/wallpaper.png" "$A/PLACEHOLDER-wallpaper.jpg") || die "manca lo sfondo"
log "logo: $(basename "$LOGO_SVG"), sfondo: $(basename "$WALLPAPER")"

svg2png() { rsvg-convert -w "$2" -h "$2" -o "$3" "$1"; }   # svg size out
solid()   { printf '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16" rx="%s" fill="%s" fill-opacity="%s"/></svg>' "$3" "$1" "$2"; }

# --- Pacchetti per lo splash ---
apt_install plymouth plymouth-label

# --- Icone: logo distribuzione (os-release LOGO=horizon-logo) e pulsante Start ---
ICONS=$CHROOT/usr/share/icons/hicolor
mkdir -p "$ICONS/scalable/apps"
install -m644 "$LOGO_SVG"  "$ICONS/scalable/apps/horizon-logo.svg"
install -m644 "$START_SVG" "$ICONS/scalable/apps/horizon-start.svg"
for s in 16 22 32 48 64 128 256; do
  mkdir -p "$ICONS/${s}x${s}/apps"
  svg2png "$LOGO_SVG"  $s "$ICONS/${s}x${s}/apps/horizon-logo.png"
  svg2png "$START_SVG" $s "$ICONS/${s}x${s}/apps/horizon-start.png"
done
mkdir -p "$CHROOT/usr/share/pixmaps"
ln -sf ../icons/hicolor/256x256/apps/horizon-logo.png "$CHROOT/usr/share/pixmaps/horizon-logo.png"
in_chroot gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true

# --- Plymouth ---
PT=$CHROOT/usr/share/plymouth/themes/horizon
mkdir -p "$PT"
cp "$B"/plymouth/horizon/* "$PT/"
svg2png "$LOGO_SVG" 512 "$PT/logo.png"
solid "#1593bf" 1 3   > "$WORK/bar.svg";   rsvg-convert -w 64 -h 6 -o "$PT/bar.png"   "$WORK/bar.svg"
solid "#ffffff" 0.18 3 > "$WORK/track.svg"; rsvg-convert -w 64 -h 6 -o "$PT/track.png" "$WORK/track.svg"
in_chroot update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth \
  /usr/share/plymouth/themes/horizon/horizon.plymouth 200
in_chroot update-alternatives --set default.plymouth /usr/share/plymouth/themes/horizon/horizon.plymouth
mkdir -p "$CHROOT/etc/plymouth"
printf '[Daemon]\nTheme=horizon\nShowDelay=0\n' > "$CHROOT/etc/plymouth/plymouthd.conf"

# --- GRUB (tema condiviso: ISO live e sistema installato) ---
GT=$CHROOT/usr/share/grub/themes/horizon
mkdir -p "$GT"
cp "$B/grub/theme.txt" "$GT/"
cp "$WALLPAPER" "$GT/background.jpg"
svg2png "$LOGO_SVG" 96 "$GT/logo.png"
solid "#1593bf" 0.92 0 > "$WORK/sel.svg";  rsvg-convert -w 16 -h 16 -o "$GT/select_c.png" "$WORK/sel.svg"
solid "#0a1c26" 0.72 0 > "$WORK/menu.svg"; rsvg-convert -w 16 -h 16 -o "$GT/menu_c.png"   "$WORK/menu.svg"
for spec in "Regular 16" "Regular 20" "Bold 20" "Bold 24"; do
  set -- $spec
  f=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
  [[ $1 == Bold ]] && f=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
  grub-mkfont -s "$2" -o "$GT/dejavu_${1,,}_$2.pf2" "$f"
done
mkdir -p "$CHROOT/etc/default/grub.d"
cat > "$CHROOT/etc/default/grub.d/50-horizon.cfg" <<'EOF'
# Horizon OS
GRUB_DISTRIBUTOR="Horizon OS"
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"
GRUB_GFXMODE=auto
GRUB_THEME=/usr/share/grub/themes/horizon/theme.txt
EOF

# --- Plasma: schema colori, aspetto, sfondo ---
mkdir -p "$CHROOT/usr/share/color-schemes" "$CHROOT/usr/share/plasma/look-and-feel" "$CHROOT/usr/share/wallpapers"
cp "$B/plasma/color-schemes/HorizonDark.colors" "$CHROOT/usr/share/color-schemes/"
rsync -a --delete "$B/plasma/look-and-feel/org.horizon.desktop/" "$CHROOT/usr/share/plasma/look-and-feel/org.horizon.desktop/"
# Tema Plasma "horizon": barra a pillola traslucida e app in cerchi (il resto ripiega su Breeze)
mkdir -p "$CHROOT/usr/share/plasma/desktoptheme" "$CHROOT/usr/share/horizon"
rsync -a --delete "$B/plasma/desktoptheme/horizon/" "$CHROOT/usr/share/plasma/desktoptheme/horizon/"
install -m644 "$B/assets/start-button.svg" "$CHROOT/usr/share/horizon/start-button.svg"
WP=$CHROOT/usr/share/wallpapers/Horizon
rm -rf "$WP"; mkdir -p "$WP/contents/images"
cp "$B/plasma/wallpaper/Horizon/metadata.json" "$WP/"
cp "$WALLPAPER" "$WP/contents/images/wallpaper.jpg"
# Plasma sceglie l'immagine in base al nome "LARGHEZZAxALTEZZA"
read -r WW WH < <(python3 -c 'import sys,struct
d=open(sys.argv[1],"rb").read()
if d[:8]==b"\x89PNG\r\n\x1a\n": print(*struct.unpack(">II",d[16:24])); sys.exit()
i=2
while i<len(d):
  m,l=d[i+1],struct.unpack(">H",d[i+2:i+4])[0]
  if m in (0xC0,0xC1,0xC2): h,w=struct.unpack(">HH",d[i+5:i+9]); print(w,h); break
  i+=2+l' "$WALLPAPER")
ext=${WALLPAPER##*.}
cp "$WALLPAPER" "$WP/contents/images/${WW}x${WH}.$ext"
# Anteprima per il selettore degli sfondi: piccola, si carica subito
python3 -c 'import sys; from PIL import Image; im=Image.open(sys.argv[1]).convert("RGB"); im.thumbnail((640,640)); im.save(sys.argv[2], quality=88)' \
  "$WALLPAPER" "$WP/contents/screenshot.jpg"
log "sfondo ${WW}x${WH}"

# --- Horizon Viola: il tema delle versioni 0.x, selezionabile in Impostazioni → Aspetto → Tema globale ---
VW=$CHROOT/usr/share/wallpapers/HorizonViola
rm -rf "$VW"; mkdir -p "$VW/contents/images"
cp "$A/wallpaper-viola.jpg" "$VW/contents/images/wallpaper.jpg"
cp "$A/wallpaper-viola.jpg" "$VW/contents/images/2000x1125.jpg"
python3 - "$SRC" "$CHROOT/usr/share" "$A/wallpaper-viola.jpg" <<'PY'
import os, shutil, sys
from PIL import Image
src, share, wall = sys.argv[1:]
sys.path.insert(0, src + "/build")
from variant import NEUTRAL_HUE, Shift
sh = Shift("#cc4df0", NEUTRAL_HUE["viola"])
B = src + "/branding/plasma/"
REN = [("org.horizon.desktop", "org.horizon.viola"), ("Horizon Sunrise", "Horizon Viola"), ("HorizonDark", "HorizonViola"),
       ("wallpapers/Horizon/", "wallpapers/HorizonViola/"), ("name=horizon\n", "name=horizon-viola\n"),
       ('"Id": "horizon"', '"Id": "horizon-viola"'), ('"Id": "Horizon"', '"Id": "HorizonViola"'),
       ("Image=Horizon\n", "Image=HorizonViola\n"), ("tema azzurro Sunrise", "tema viola delle prime versioni"),
       ("Aspetto predefinito", "Aspetto classico")]
def conv(a, b):
    t = sh.text(open(a, encoding="utf-8").read())
    for x, y in REN:
        t = t.replace(x, y)
    os.makedirs(os.path.dirname(b), exist_ok=True)
    open(b, "w", encoding="utf-8").write(t)
for tree, dst in (("look-and-feel/org.horizon.desktop", "plasma/look-and-feel/org.horizon.viola"),
                  ("desktoptheme/horizon", "plasma/desktoptheme/horizon-viola")):
    shutil.rmtree(f"{share}/{dst}", ignore_errors=True)
    for dp, _d, fs in os.walk(B + tree):
        for f in fs:
            p = os.path.join(dp, f)
            conv(p, f"{share}/{dst}/{os.path.relpath(p, B + tree)}")
conv(B + "color-schemes/HorizonDark.colors", f"{share}/color-schemes/HorizonViola.colors")
conv(B + "wallpaper/Horizon/metadata.json", f"{share}/wallpapers/HorizonViola/metadata.json")
# anteprime dei due temi nel selettore
for laf, w in (("org.horizon.desktop", f"{share}/wallpapers/Horizon/contents/images/wallpaper.jpg"), ("org.horizon.viola", wall)):
    d = f"{share}/plasma/look-and-feel/{laf}/contents/previews"
    os.makedirs(d, exist_ok=True)
    im = Image.open(w).convert("RGB"); im.thumbnail((600, 400)); im.save(d + "/preview.png")
im = Image.open(wall).convert("RGB"); im.thumbnail((640, 640)); im.save(f"{share}/wallpapers/HorizonViola/contents/screenshot.jpg", quality=88)
PY

# --- Decorazione delle finestre: pulsanti rosso/giallo/verde a sinistra (Aurorae) ---
apt_install kwin-style-aurorae
AU=$CHROOT/usr/share/aurorae/themes/Horizon
rm -rf "$AU"; mkdir -p "$AU"
install -m644 "$B"/aurorae/Horizon/* "$AU/"

# --- Default di sistema (KDE, GTK, SDDM) ---
mkdir -p "$CHROOT/etc/xdg" "$CHROOT/etc/gtk-3.0" "$CHROOT/etc/gtk-4.0"
cp "$B"/xdg/* "$CHROOT/etc/xdg/"
cp "$B/gtk/settings.ini" "$CHROOT/etc/gtk-3.0/settings.ini"
cp "$B/gtk/settings.ini" "$CHROOT/etc/gtk-4.0/settings.ini"
cp "$B/sddm-theme.conf.user" "$CHROOT/usr/share/sddm/themes/breeze/theme.conf.user"
# Il greeter SDDM usa i colori/icone dell'utente "sddm"
mkdir -p "$CHROOT/var/lib/sddm/.config"
cp "$B/xdg/kdeglobals" "$CHROOT/var/lib/sddm/.config/kdeglobals"
in_chroot chown -R sddm:sddm /var/lib/sddm/.config 2>/dev/null || true

# Permessi: gli asset sorgente possono arrivare con permessi restrittivi (es. 600)
chmod -R u=rwX,go=rX "$CHROOT/usr/share/wallpapers/Horizon" "$GT" "$PT" \
  "$CHROOT/usr/share/plasma/look-and-feel/org.horizon.desktop" "$CHROOT/usr/share/color-schemes/HorizonDark.colors" \
  "$CHROOT/usr/share/plasma/desktoptheme/horizon" "$CHROOT/usr/share/horizon/start-button.svg" \
  "$VW" "$CHROOT/usr/share/plasma/look-and-feel/org.horizon.viola" "$CHROOT/usr/share/color-schemes/HorizonViola.colors" \
  "$CHROOT/usr/share/plasma/desktoptheme/horizon-viola" \
  "$ICONS/scalable/apps/horizon-logo.svg" "$ICONS/scalable/apps/horizon-start.svg"
chmod 644 "$CHROOT"/etc/xdg/{kdeglobals,ksplashrc,kscreenlockerrc,kcm-about-distrorc,plasmarc,kded6rc,baloofilerc,kwinrc} \
  "$CHROOT/usr/share/sddm/themes/breeze/theme.conf.user" "$CHROOT"/etc/gtk-{3,4}.0/settings.ini

# --- Console: niente riferimenti Ubuntu nel messaggio di login ---
for f in 10-help-text 50-motd-news 88-esm-announce 91-contract-ua-esm-status 91-release-upgrade 95-hwe-eol; do
  rm -f "$CHROOT/etc/update-motd.d/$f"
done
printf '\n%s è sviluppato da Horizon. È basato su Ubuntu ed è composto da software libero; i termini di\ndistribuzione di ogni programma sono in /usr/share/doc/*/copyright.\n%s è fornito SENZA ALCUNA GARANZIA, nei limiti consentiti dalla legge.\n\n' \
  "$HORIZON_NAME" "$HORIZON_NAME" > "$CHROOT/etc/legal"

# Il default layout del look-and-feel viene applicato solo se Plasma non ha già una configurazione
log "branding installato"
