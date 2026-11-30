#!/usr/bin/env python3
"""Animazione di avvio di Horizon OS Tablet (formato bootanimation.zip di Android).

part0: il logo H compare (una volta); part1: barra viola che scorre sotto il logo (ripetuta fino
alla fine dell'avvio). Quadrata e centrata: Android la adatta allo schermo in qualsiasi orientamento.
Uso: python3 build-bootanim.py OUT.zip
"""
import io
import math
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFilter

W = H = 800
FPS = 30
BG = (13, 6, 18)
ACCENT = (204, 77, 240)
LIGHT = (223, 134, 247)


def logo(alpha, scale=1.0):
    """Il logo H (come PLACEHOLDER-logo.svg) con un alone viola, su sfondo scuro."""
    im = Image.new("RGB", (W, H), BG)
    s = 1.25 * scale                       # logo 256 -> 320 px
    ox, oy = W / 2 - 128 * s, H / 2 - 150 * s
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W / 2 - 200, H / 2 - 230, W / 2 + 200, H / 2 + 130], fill=ACCENT + (int(70 * alpha),))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    im.paste(glow, (0, 0), glow)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    a = int(255 * alpha)
    for x, y, w, h in ((52, 36, 44, 184), (160, 36, 44, 184), (90, 108, 76, 40)):
        top, bot = LIGHT, ACCENT
        for i in range(int(h * s)):
            t = i / max(1, h * s - 1)
            col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3)) + (a,)
            d.line([(ox + x * s, oy + y * s + i), (ox + (x + w) * s, oy + y * s + i)], fill=col)
    im.paste(lay, (0, 0), lay)
    return im


def bar(im, phase):
    """Barra di avanzamento: un tratto viola che scorre in una guida scura arrotondata."""
    d = ImageDraw.Draw(im)
    x0, x1, y, h = W / 2 - 150, W / 2 + 150, H / 2 + 210, 8
    d.rounded_rectangle([x0, y, x1, y + h], radius=4, fill=(44, 26, 56))
    seg = 110
    pos = x0 - seg + (x1 - x0 + seg) * phase
    a, b = max(x0, pos), min(x1, pos + seg)
    if b > a:
        d.rounded_rectangle([a, y, b, y + h], radius=4, fill=ACCENT)
    return im


def png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def main(out):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:   # Android vuole lo zip non compresso
        z.writestr("desc.txt", f"{W} {H} {FPS}\nc 1 0 part0\np 0 0 part1\n")
        for i in range(24):                                     # comparsa del logo, 0,8 s
            t = (i + 1) / 24
            e = 1 - (1 - t) ** 3
            z.writestr(f"part0/{i:03d}.png", png(bar(logo(e, 0.92 + 0.08 * e), 0) if i == 23 else logo(e, 0.92 + 0.08 * e)))
        base = logo(1.0)
        for i in range(45):                                     # barra che scorre, 1,5 s in ciclo
            z.writestr(f"part1/{i:03d}.png", png(bar(base.copy(), i / 45)))


if __name__ == "__main__":
    main(sys.argv[1])
