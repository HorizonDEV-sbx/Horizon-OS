#!/usr/bin/env python3
"""Genera una variante di colore di Horizon OS (es. Horizon Workstation, blu #68b2f7).

  variant.py CHROOT NAME ACCENT WALLPAPER LISTFILE [LISTFILE...]

Legge i file di Horizon (stesse liste di horizon-os-core) e porta tutte le tinte azzurre di Sunrise sulla
tinta del nuovo colore principale, mantenendo luminosità e saturazione (sfondi scuri, testi
tenui, bordi). Il colore principale #1593bf diventa esattamente ACCENT. Gestisce colori
#rrggbb, Qt.rgba(r, g, b, a), terne "r,g,b" dei file colore KDE, i colori di Plymouth e le
immagini PNG (icone, splash, GRUB). Gli sfondi .jpg vengono sostituiti da WALLPAPER.

Il risultato va in CHROOT/usr/share/horizon/variants/NAME/root/ (solo i file che cambiano);
/usr/lib/horizon/variant lo copia sul sistema.
"""
import colorsys
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkcore import expand  # noqa: E402

BASE_ACCENT = "#1593bf"
BASE_HUES = (184 / 360, 208 / 360)    # tinte considerate "azzurro Sunrise" (il giallo del logo non cambia)
NEUTRAL_HUE = {"workstation": 216 / 360, "viola": 282 / 360}   # tinta dei toni scuri/tenui della variante
TEXT_EXT = {".svg", ".qml", ".colors", ".txt", ".conf", ".script", ".plymouth", ".json", ".py",
            ".qss", ".css", ".desktop", ".user", ".js", ""}


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb2hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


class Shift:
    def __init__(self, accent, neutral=NEUTRAL_HUE["workstation"]):
        self.neutral = neutral
        bh, bl, bs = colorsys.rgb_to_hls(*hex2rgb(BASE_ACCENT))
        th, tl, ts = colorsys.rgb_to_hls(*hex2rgb(accent))
        self.dh, self.th = th - bh, th
        self.base, self.accent = hex2rgb(BASE_ACCENT), hex2rgb(accent)
        self.dl = tl - bl            # il nuovo accento è più chiaro: schiarisce un po' i toni vivaci
        self.ds = ts - bs

    def rgb(self, rgb):
        if max(abs(a - b) for a, b in zip(rgb, self.base)) < 2 / 255:
            return self.accent
        h, l, s = colorsys.rgb_to_hls(*rgb)
        if s < 0.10 or not (BASE_HUES[0] <= h <= BASE_HUES[1]):
            return rgb
        vivid = s > 0.5 and 0.35 < l < 0.9          # accenti e loro varianti (hover, badge)
        if vivid:
            h = (h + self.dh) % 1
            l, s = min(0.92, l + self.dl), min(1, s + self.ds)
        else:                                  # sfondi, bordi e testi tenui: blu notte, come lo sfondo
            h = self.neutral
        return colorsys.hls_to_rgb(h, l, s)

    def text(self, t):
        t = re.sub(r"#([0-9a-fA-F]{6})\b", lambda m: self._hex(m.group(0)), t)
        t = re.sub(r"Qt\.rgba\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,",
                   lambda m: "Qt.rgba(%s, %s, %s," % tuple(f"{c:.3f}" for c in self.rgb(tuple(float(x) for x in m.groups()))), t)
        # terne decimali dei file colore KDE: chiave=r,g,b
        t = re.sub(r"(?m)^([A-Za-z][\w\[\]]*=)(\d{1,3}),(\d{1,3}),(\d{1,3})\s*$",
                   lambda m: m.group(1) + ",".join(str(round(c * 255)) for c in
                                                   self.rgb(tuple(int(x) / 255 for x in m.groups()[1:]))), t)
        # Plymouth: SetBackgroundTopColor(r, g, b)
        t = re.sub(r"(Color\()\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)",
                   lambda m: m.group(1) + ", ".join(f"{c:.3f}" for c in self.rgb(tuple(float(x) for x in m.groups()[1:]))) + ")", t)
        return t

    def _hex(self, h):
        out = rgb2hex(self.rgb(hex2rgb(h)))
        return out if h.lower() != out else h

    def image(self, src, dst):
        from PIL import Image
        im = Image.open(src)
        if im.width * im.height > 1_200_000:
            return False
        mode = im.mode
        im = im.convert("RGBA")
        px = im.load()
        cache, changed = {}, False
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                key = (r, g, b)
                if key not in cache:
                    cache[key] = tuple(round(c * 255) for c in self.rgb((r / 255, g / 255, b / 255)))
                nr = cache[key]
                if nr != key:
                    px[x, y] = nr + (a,)
                    changed = True
        if changed:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            (im if mode == "RGBA" else im.convert(mode if mode in ("RGB", "L", "P") else "RGBA")).save(dst)
        return changed


def main():
    chroot, name, accent, wallpaper, *lists = sys.argv[1:]
    patterns = []
    for lf in lists:
        for line in open(lf, encoding="utf-8"):
            line = line.split("#", 1)[0].strip() if not line.lstrip().startswith("#") else ""
            if line:
                patterns.append(line)
    patterns.append("!usr/share/horizon/variants*")
    out = os.path.join(chroot, "usr/share/horizon/variants", name)
    shutil.rmtree(out, ignore_errors=True)
    root = os.path.join(out, "root")
    sh = Shift(accent, NEUTRAL_HUE.get(name, NEUTRAL_HUE["workstation"]))
    n_text = n_img = n_wall = 0
    for rel in expand(chroot, patterns):
        src = os.path.join(chroot, rel)
        if os.path.islink(src):
            continue
        if "logo" in os.path.basename(rel) or "viola" in rel.lower():   # il logo è uno solo; il tema viola resta viola
            continue
        # Il desktop 2.0 ha già la sua tinta grafite (la sceglie da solo sulla Workstation)
        if rel.startswith(("usr/share/horizon/shell/", "usr/share/horizon/browser/", "usr/share/plasma/shells/")) or "horizon-tile-" in rel:
            continue
        dst = os.path.join(root, rel)
        ext = os.path.splitext(rel)[1].lower()
        if ext in (".jpg", ".jpeg") and ("wallpapers/Horizon/" in rel or "grub/themes/horizon" in rel):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.basename(rel).startswith("screenshot"):   # anteprima del selettore: piccola
                from PIL import Image
                im = Image.open(wallpaper).convert("RGB")
                im.thumbnail((640, 640))
                im.save(dst, quality=88)
            else:
                shutil.copy(wallpaper, dst)
            n_wall += 1
        elif ext == ".png":
            try:
                n_img += sh.image(src, dst)
            except Exception as e:            # immagine non leggibile: la lasciamo com'è
                print(f"  (salto {rel}: {e})")
        elif ext in TEXT_EXT and os.path.getsize(src) < 2_000_000:
            try:
                t = open(src, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            nt = sh.text(t)
            if nt != t:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, "w", encoding="utf-8").write(nt)
                shutil.copymode(src, dst)
                n_text += 1
    with open(os.path.join(out, "variant.conf"), "w") as f:
        f.write(f"NAME={name}\nACCENT={accent}\n")
    print(f"variante {name} ({accent}): {n_text} file di testo, {n_img} immagini, {n_wall} sfondi")


if __name__ == "__main__":
    main()
