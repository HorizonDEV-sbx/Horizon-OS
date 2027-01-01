#!/usr/bin/env python3
"""Disegna le icone delle app del desktop 2.0 (horizon-tile-*.svg): python3 shell/icons/disegna.py

Oggetti veri su una tessera illuminata dall'alto: luce, spessore e ombra. Solo sfumature e forme semplici,
niente filtri né ritagli, perché il lettore SVG di Qt non li disegna tutti.
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))


class Icon:
    def __init__(self, top, bottom, glow="#ffffff"):
        self.defs, self.body, self.n = [], [], 0
        bg = self.lin(top, bottom)
        self.add(f'<rect x="4" y="4" width="120" height="120" rx="32" fill="{bg}"/>')
        g = self.rad(glow, .42, 0, cy=0, r=.85)
        self.add(f'<rect x="4" y="4" width="120" height="120" rx="32" fill="{g}"/>')
        self.edge = True

    def _id(self):
        self.n += 1
        return f"g{self.n}"

    def lin(self, a, b, x2=0, y2=1, oa=1, ob=1, mid=None):
        i = self._id()
        m = f'<stop offset="{mid[0]}" stop-color="{mid[1]}"/>' if mid else ""
        self.defs.append(f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{a}" stop-opacity="{oa}"/>'
                         f'{m}<stop offset="1" stop-color="{b}" stop-opacity="{ob}"/></linearGradient>')
        return f"url(#{i})"

    def rad(self, c, oa, ob, cx=.5, cy=.5, r=.5, c2=None):
        i = self._id()
        self.defs.append(f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="{r}"><stop offset="0" stop-color="{c}" stop-opacity="{oa}"/>'
                         f'<stop offset="1" stop-color="{c2 or c}" stop-opacity="{ob}"/></radialGradient>')
        return f"url(#{i})"

    def add(self, s):
        self.body.append(s)

    def shadow(self, cx, cy, rx, ry, o=.45):
        self.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{self.rad("#000", o, 0)}"/>')

    def rect(self, x, y, w, h, r, fill, extra=""):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {extra}/>')

    def path(self, d, fill="none", extra=""):
        self.add(f'<path d="{d}" fill="{fill}" {extra}/>')

    def circle(self, x, y, r, fill, extra=""):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" {extra}/>')

    def open(self, t):
        self.add(f'<g transform="{t}">')

    def close(self):
        self.add("</g>")

    def write(self, path):
        with open(path, "w") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128"><defs>'
                    + "".join(self.defs) + "</defs>" + "".join(self.body) + "</svg>\n")

    def save(self, name, app=None):
        rim = self.lin("#fff", "#fff", oa=.65, ob=.06)
        self.add(f'<rect x="5" y="5" width="118" height="118" rx="31" fill="none" stroke="{rim}" stroke-width="2"/>')
        self.write(os.path.join(HERE, f"horizon-tile-{name}.svg"))
        if app:   # la stessa icona nel resto del sistema (finestre, Impostazioni, menu)
            self.write(os.path.join(HERE, "..", "..", "apps", "icons", f"horizon-{app}.svg"))


def line(c, w, o=1):
    return f'stroke="{c}" stroke-width="{w}" stroke-opacity="{o}" stroke-linecap="round" stroke-linejoin="round"'


def gear(cx, cy, r1, r2, n):
    p, s = [], 2 * math.pi / n
    for k in range(n):
        for f, r in ((-.30, r1), (-.19, r2), (.19, r2), (.30, r1)):
            a = k * s + f * s
            p.append(f"{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}")
    return "M" + "L".join(p) + "Z"


def sunset(i, x, y, w, h, r=0):
    """Piccolo paesaggio di Horizon: cielo, sole, monti e mare."""
    i.rect(x, y, w, h, r, i.lin("#2b6ea8", "#ffb25e", mid=(.55, "#8fc4d8")))
    sx, sy = x + w * .56, y + h * .56
    i.circle(sx, sy, h * .36, i.rad("#ffe27a", .8, 0))
    i.circle(sx, sy, h * .17, i.lin("#fff2b0", "#ffc93c"))
    b = y + h * .74
    i.path(f"M{x} {y + h * .48}L{x + w * .2} {y + h * .3}L{x + w * .42} {b}H{x}Z", "#2a6b86")
    i.path(f"M{x + w * .55} {b}L{x + w * .82} {y + h * .42}L{x + w} {y + h * .6}V{b}Z", "#1b536d")
    i.path(f"M{x} {y + h * .66}L{x + w * .14} {y + h * .56}L{x + w * .36} {b}H{x}Z", "#16425a")
    i.path(f"M{x} {b}H{x + w}V{y + h - r}Q{x + w} {y + h} {x + w - r} {y + h}H{x + r}Q{x} {y + h} {x} {y + h - r}Z", i.lin("#2f8fb0", "#0e4a68"))
    for k, q in enumerate((.17, .11, .06)):
        yy = b + h * (.06 + k * .07)
        i.path(f"M{sx - w * q} {yy:.1f}H{sx + w * q}", extra=line("#ffe27a", h * .025, .9))


def file():
    i = Icon("#4fc0ee", "#0d5f8f")
    i.shadow(64, 106, 46, 9)
    i.path("M24 38a7 7 0 0 1 7-7h20a7 7 0 0 1 5 2l6 6h35a7 7 0 0 1 7 7v44H24z", i.lin("#f09a2c", "#b9600f"))
    i.open("rotate(-5 60 60)"); i.rect(33, 37, 56, 50, 4, i.lin("#ffffff", "#cfdde6")); i.close()
    i.open("rotate(3 66 60)"); i.rect(38, 41, 58, 50, 4, i.lin("#ffffff", "#dfeaf1"))
    for y, w in ((49, 32), (56, 42)):
        i.path(f"M45 {y}h{w}", extra=line("#8fb0c4", 2.6))
    i.close()
    i.path("M19 64a6 6 0 0 1 6-7h78a6 6 0 0 1 6 7l-5 34a8 8 0 0 1-8 7H32a8 8 0 0 1-8-7z", i.lin("#ffd571", "#f0932b"))
    i.path("M21 61a5 5 0 0 1 4-2.500h78a5 5 0 0 1 4 2.500", extra=line("#fff3cf", 2.4, .95))
    i.path("M51 86a13 13 0 0 1 26 0z", i.lin("#fff6d6", "#ffe08a"))
    i.path("M43 90h42M51 96h26", extra=line("#fff6d6", 3.2, .9))
    i.save("file")


def browser():
    i = Icon("#2d4a86", "#0c1a3c", "#7fb6ff")
    i.shadow(64, 108, 36, 8)
    i.path("M19 84C8 70 40 44 74 33s44-2 35 12", extra=line("#ffb648", 5, .55))
    i.circle(64, 64, 38, i.rad("#8fe3ff", 1, 1, .36, .28, .85, "#0b5fa8"))
    land = i.lin("#a6e887", "#2e9c62")
    i.path("M38 42c8-9 20-12 27-10 2 5-5 6-5 11s-9 4-10 10 6 7 3 13-8 8-9 14c-10-6-16-22-6-38z", land)
    i.path("M74 46c8-5 17-3 21 2 6 9 7 19 3 29-4 3-8-1-9-7s-9-3-12-9-8-11-3-15z", land)
    i.path("M62 84c6-4 14-2 16 3-3 7-10 11-16 12-4-4-4-11 0-15z", land)
    i.circle(64, 64, 38, i.rad("#001235", 0, .55, .36, .3, .8))
    i.path("M36 50a32 32 0 0 1 22-18", extra=line("#fff", 4, .6))
    i.path("M109 45c-9 16-38 35-62 43s-26 2-28-4", extra=line("#ffc861", 5))
    i.circle(109, 45, 6.5, i.lin("#fff3c4", "#ffb02e"))
    i.save("browser")


def note():
    i = Icon("#ffdf6b", "#e08a12")
    i.shadow(64, 110, 42, 8, .35)
    i.rect(30, 30, 70, 78, 7, "#c9780f", 'fill-opacity=".6"')
    i.rect(27, 26, 70, 78, 7, i.lin("#ffffff", "#f1ead8"))
    i.path("M27 44V33a7 7 0 0 1 7-7h56a7 7 0 0 1 7 7v11z", i.lin("#3aa9da", "#1578a6"))
    for x in (38, 50, 62, 74, 86):
        i.circle(x, 33, 3.2, "#0c4c6c")
        i.path(f"M{x} 33v-11", extra=line("#eef4f8", 3.6))
        i.path(f"M{x + 1} 31v-8", extra=line("#8fa4b2", 1.2))
    for y, w in ((56, 52), (67, 46), (78, 50), (89, 26)):
        i.path(f"M36 {y}h{w}", extra=line("#b9c6cf", 2.8))
    i.open("rotate(42 86 82)")
    i.rect(81, 47, 14, 48, 0, "#000", 'fill-opacity=".16"')
    i.rect(78, 42, 14, 8, 3, i.lin("#ff9d9d", "#e0506a"))
    i.rect(78, 48, 14, 6, 0, i.lin("#f4f7f9", "#8a9aa6", 1, 0))
    i.rect(78, 54, 5, 40, 0, "#5cc6f0"); i.rect(83, 54, 4.500, 40, 0, "#2b9fd2"); i.rect(87.5, 54, 4.5, 40, 0, "#1576a3")
    i.path("M78 94h14l-7 15z", i.lin("#ffe3bd", "#e8b47c")); i.path("M82.600 104h4.800l-2.400 5z", "#22333f")
    i.close()
    i.save("note")


def terminale():
    i = Icon("#6a6fa8", "#23264a", "#c6ccff")
    i.shadow(64, 106, 48, 9, .5)
    i.rect(18, 27, 92, 76, 10, i.lin("#1b2c3c", "#07121c"))
    i.path("M18 43v-6a10 10 0 0 1 10-10h72a10 10 0 0 1 10 10v6z", i.lin("#5b6c80", "#34445a"))
    for x, c in ((29, "#ff6a5f"), (39, "#ffc145"), (49, "#3fcf6a")):
        i.circle(x, 35, 3.5, c); i.circle(x - .8, 34, 1.2, "#fff", 'fill-opacity=".6"')
    i.rect(18, 43, 92, 60, 10, i.rad("#2fb4e4", .35, 0, .5, 1.05, .7))
    i.path("M30 56l12 10-12 10", extra=line("#5dffa8", 6.5))
    i.path("M50 78h18", extra=line("#ffffff", 6))
    i.path("M30 89h24M60 89h12", extra=line("#57d0ff", 3, .75)); i.path("M78 89h16", extra=line("#ffc861", 3, .8))
    i.rect(18.8, 27.8, 90.4, 74.4, 9.500, "none", line("#fff", 1.4, .22))
    i.save("terminale")


def appstore():
    i = Icon("#3fc1f2", "#0b5b96")
    i.shadow(64, 110, 42, 8)
    i.path("M46 47V39a18 18 0 0 1 36 0v8", extra=line("#0a3c5f", 6, .7))
    i.path("M28 42h72l6 58a8 8 0 0 1-8 9H30a8 8 0 0 1-8-9z", i.lin("#ffffff", "#c9dce8"))
    i.path("M28 42h72l1 10H27z", "#0a3c5f", 'fill-opacity=".10"')
    i.path("M46 54V38a18 18 0 0 1 36 0v16", extra=line("#ffffff", 5.5)); i.path("M47.500 52V38a16.500 16.500 0 0 1 6-12", extra=line("#9fc0d2", 1.6))
    for x, y, a, b in ((41, 60, "#ffcf5a", "#f08c1e"), (66, 60, "#5fd0f7", "#1579b4"), (41, 83, "#7fe09a", "#1f9d5c"), (66, 83, "#f58ad2", "#a63ad0")):
        i.rect(x, y + 1.500, 21, 20, 6, "#0a3c5f", 'fill-opacity=".25"')
        i.rect(x, y, 21, 20, 6, i.lin(a, b)); i.path(f"M{x + 5} {y + 2.200}h11", extra=line("#fff", 1.6, .7))
    i.save("appstore", "appstore")


def impostazioni():
    i = Icon("#8b97a6", "#333e4d")
    i.shadow(64, 112, 40, 8)
    i.path(gear(64, 67, 33, 43, 10), "#141c26", 'fill-opacity=".45"')
    i.path(gear(64, 64, 33, 43, 10), i.lin("#ffffff", "#93a2b2", .6, 1), line("#f5f9fc", 1.5, .8))
    i.circle(64, 64, 28, i.lin("#7c8b9b", "#dfe7ee")); i.circle(64, 64, 25, i.lin("#1e4f70", "#0a2233"))
    i.circle(64, 66, 18, i.rad("#ffd75e", .6, 0))
    i.path("M52 68a12 12 0 0 1 24 0z", i.lin("#fff0a8", "#ffbe32"))
    i.path("M43 71.500h42M50 77h28M56 82h16", extra=line("#57c6f0", 2.800))
    i.path("M42 51a25 25 0 0 1 16-11", extra=line("#fff", 2.400, .5))
    i.save("impostazioni")


def foto():
    i = Icon("#ff9fb4", "#8c3fb0")
    i.shadow(64, 108, 44, 8)
    i.open("rotate(10 70 66)"); i.rect(28, 31, 78, 66, 6, i.lin("#ffffff", "#d9d3e2")); i.rect(34, 37, 66, 54, 2, i.lin("#3b5ca8", "#122a55")); i.close()
    i.open("rotate(-6 62 66)")
    i.rect(21, 34, 84, 70, 6, "#3a1550", 'fill-opacity=".3"')
    i.rect(20, 31, 84, 70, 6, i.lin("#ffffff", "#ece8f0")); sunset(i, 26, 37, 72, 54, 2)
    i.path("M26 37h40L40 91H26z", "#fff", 'fill-opacity=".13"')
    i.close()
    i.save("foto")


def musica():
    i = Icon("#ff7a8a", "#a3195b")
    i.shadow(58, 108, 42, 8)
    i.circle(56, 66, 40, i.lin("#3a3f4a", "#07090d"))
    for r in (36, 32, 28, 24):
        i.circle(56, 66, r, "none", line("#fff", .9, .16))
    i.path("M56 66L28 38a40 40 0 0 1 20-11z", "#fff", 'fill-opacity=".16"'); i.path("M56 66l28 28a40 40 0 0 1-20 11z", "#fff", 'fill-opacity=".10"')
    i.circle(56, 66, 16, i.lin("#ffd86b", "#f08a24")); i.path("M45 69a11 11 0 0 1 22 0z", "#fff6d0", 'fill-opacity=".85"'); i.circle(56, 66, 3, "#1a0d14")
    note_ = "M78 88V36l30-8v50"
    i.path(note_, extra=line("#5a0c33", 8, .35) + ' transform="translate(1.5 3)"')
    i.path("M78 44l30-8V26l-30 8z", "#ffffff"); i.path(note_, extra=line("#ffffff", 6.5))
    for x, y in ((70, 89), (100, 79)):
        i.add(f'<ellipse cx="{x}" cy="{y}" rx="11.5" ry="8.5" transform="rotate(-18 {x} {y})" fill="{i.lin("#ffffff", "#f3c6d6")}"/>')
    i.save("musica")


def calendario():
    i = Icon("#7fd4f5", "#1a6d9e")
    i.shadow(64, 110, 42, 8)
    i.rect(24, 32, 80, 76, 10, "#0a3c5f", 'fill-opacity=".45"')
    i.rect(24, 29, 80, 76, 10, "#c5d3dc"); i.rect(24, 27, 80, 75, 10, i.lin("#ffffff", "#e9f0f5"))
    i.path("M24 50V37a10 10 0 0 1 10-10h60a10 10 0 0 1 10 10v13z", i.lin("#ff7a62", "#d5332f"))
    i.path("M34 28.500h60", extra=line("#fff", 1.800, .5))
    for x in (43, 85):
        i.circle(x, 36, 4.600, "#8e1c1c"); i.path(f"M{x} 36V20", extra=line("#5a6b78", 6.500)); i.path(f"M{x - .8} 35V20", extra=line("#eef4f8", 3.600))
    for r in range(4):
        for c in range(6):
            if (r == 0 and c < 2) or (r == 3 and c > 3):
                continue
            x, y = 34.5 + c * 11.800, 60 + r * 11.300
            if (r, c) == (2, 3):
                i.circle(x, y, 8, i.lin("#ffd95e", "#f59a1c")); i.circle(x, y, 2.800, "#fff")
            else:
                i.rect(x - 3.300, y - 3, 6.600, 6, 1.800, "#8aa4b5" if c < 5 else "#f08b80")
    i.save("calendario")


def calcolatrice():
    i = Icon("#a9e5d1", "#1d7f74")
    i.shadow(64, 112, 36, 7)
    i.rect(30, 20, 68, 92, 12, "#0b3a38", 'fill-opacity=".5"'); i.rect(30, 16, 68, 92, 12, i.lin("#4b5a68", "#1b2630"))
    i.path("M41 17.500h46", extra=line("#fff", 1.800, .5))
    i.rect(37, 24, 54, 22, 5, i.lin("#bfe8c8", "#8cc9a4")); i.path("M37 29a5 5 0 0 1 5-5h44a5 5 0 0 1 5 5v2H37z", "#0b3a38", 'fill-opacity=".18"')
    dark = line("#163c33", 3.200)
    i.path("M60 31v10M68 31h7v4.800h-7V41h7M82 31v10", extra=dark)
    for r in range(4):
        for c in range(4):
            x, y = 37 + c * 14.200, 52 + r * 13.200
            if r == 3 and c == 1:
                continue
            w = 25.600 if (r == 3 and c == 0) else 11.400
            a, b = ("#ffc65c", "#ee8217") if c == 3 else (("#c2ced8", "#8b9aa8") if r == 0 else ("#ffffff", "#cbd7e0"))
            i.rect(x, y + 1.600, w, 10.200, 3.400, "#000", 'fill-opacity=".35"'); i.rect(x, y, w, 10.200, 3.400, i.lin(a, b))
    i.save("calcolatrice")


def cassaforte():
    i = Icon("#5d86a6", "#14293c")
    i.shadow(64, 112, 46, 8, .55)
    for x in (32, 84):
        i.rect(x, 102, 12, 9, 2, "#1a2733")
    i.rect(20, 20, 88, 85, 12, i.lin("#dbe5ec", "#6d8293")); i.rect(27, 27, 74, 71, 8, i.lin("#465c6e", "#8fa4b4")); i.rect(29, 29, 70, 67, 7, i.lin("#b7c7d3", "#70879a"))
    for x, y in ((36, 36), (92, 36), (36, 89), (92, 89)):
        i.circle(x, y, 2.800, i.lin("#ffffff", "#4d6272"))
    for y in (42, 72):
        i.rect(17, y, 8, 14, 3, i.lin("#8296a6", "#33475a"))
    i.circle(64, 64, 26, "#0c1d2b", 'fill-opacity=".35"'); i.circle(64, 62, 25, i.lin("#ffe59a", "#c67c16")); i.circle(64, 62, 20, i.lin("#22394c", "#0c1a26"))
    for k in range(12):
        a = k * math.pi / 6
        i.path(f"M{64 + 16 * math.cos(a):.1f} {62 + 16 * math.sin(a):.1f}L{64 + 18 * math.cos(a):.1f} {62 + 18 * math.sin(a):.1f}", extra=line("#ffe59a", 1.500))
    for k in range(3):
        a = math.radians(-90 + k * 120)
        i.path(f"M64 62L{64 + 29 * math.cos(a):.1f} {62 + 29 * math.sin(a):.1f}", extra=line("#eef4f8", 5.500)); i.circle(round(64 + 29 * math.cos(a), 1), round(62 + 29 * math.sin(a), 1), 5, i.lin("#ffffff", "#8fa3b2"))
    i.circle(64, 62, 8.500, i.lin("#ffffff", "#8a9fae")); i.circle(64, 62, 3, "#31475a")
    i.save("cassaforte", "vault")


def phone(i, x, y, w, h):
    i.rect(x, y + 2.500, w, h, 7, "#000", 'fill-opacity=".3"'); i.rect(x, y, w, h, 7, i.lin("#f4f8fb", "#8194a3")); i.rect(x + 2, y + 2, w - 4, h - 4, 5.500, "#08121b")


def kinect():
    i = Icon("#8a7bf0", "#32207c")
    i.shadow(58, 106, 46, 8)
    i.path("M42 90h28l4 12H38z", i.lin("#9fb0bf", "#dfe8ee")); i.rect(32, 100, 48, 5, 2.500, i.lin("#f4f8fb", "#93a5b3"))
    i.rect(14, 29, 84, 62, 8, i.lin("#eef3f7", "#8a9cab")); i.rect(17, 32, 78, 54, 5, "#08121b"); sunset(i, 19, 34, 74, 50, 4)
    phone(i, 77, 47, 32, 58); sunset(i, 80.500, 51, 25, 49, 4)
    i.path("M62 44c7-8 19-8 26 0", extra=line("#fff", 4)); i.path("M68.500 50c3.500-3.500 9.500-3.500 13 0", extra=line("#fff", 3.600))
    i.save("kinect", "kinect")


def vrstation():
    i = Icon("#ff8fd0", "#4a1a8c")
    i.shadow(64, 104, 48, 9, .5)
    i.path("M24 58C24 24 104 24 104 58", extra=line("#20123c", 11)); i.path("M28 48C36 30 92 30 100 48", extra=line("#8d7ab8", 2.400, .8))
    i.path("M26 45h76a13 13 0 0 1 13 13v23a14 14 0 0 1-14 14H87c-6 0-9-3-12-8l-4-6a8.500 8.500 0 0 0-14 0l-4 6c-3 5-6 8-12 8H27a14 14 0 0 1-14-14V58a13 13 0 0 1 13-13z", i.lin("#ffffff", "#a9a3c4"))
    i.path("M29 52h70a9 9 0 0 1 9 9v17a9 9 0 0 1-9 9H88c-4 0-6-2-8-5l-4-7a14 14 0 0 0-24 0l-4 7c-2 3-4 5-8 5H29a9 9 0 0 1-9-9V61a9 9 0 0 1 9-9z", i.lin("#3a2a78", "#0b0720"))
    for x in (38, 90):
        i.circle(x, 69, 12, i.rad("#45e0ff", 1, 1, .4, .35, .7, "#4a1fc0")); i.circle(x - 3.500, 65, 3.200, "#fff", 'fill-opacity=".8"')
    i.path("M28 55.500h44", extra=line("#fff", 2, .35))
    i.save("vrstation", "vr-station")


def workspace():
    i = Icon("#5fc4f2", "#1c4f9c")
    i.shadow(64, 110, 46, 8)
    i.open("rotate(-9 50 64)"); i.rect(20, 28, 54, 70, 6, i.lin("#ffe0a0", "#f2a03a")); i.rect(27, 37, 40, 24, 3, "#fff", 'fill-opacity=".85"'); i.circle(40, 49, 8, "#f2813a"); i.path("M40 49v-8a8 8 0 0 1 8 8z", "#c2541a"); i.close()
    i.open("rotate(8 84 64)"); i.rect(56, 28, 54, 70, 6, i.lin("#b6efbf", "#33a866"))
    for r in range(5):
        for c in range(3):
            i.rect(77 + c * 10 - 5, 37 + r * 10, 8.500, 8, 1.500, "#fff", f'fill-opacity="{.9 if (r + c) % 3 else .5}"')
    i.close()
    i.rect(36, 27, 56, 78, 6, "#0a2c55", 'fill-opacity=".35"'); i.path("M36 30a6 6 0 0 1 6-6h34l16 16v56a6 6 0 0 1-6 6H42a6 6 0 0 1-6-6z", i.lin("#ffffff", "#dbe7f0"))
    i.path("M76 24l16 16H80a4 4 0 0 1-4-4z", i.lin("#9dbdd2", "#d8e6ef"))
    i.path("M45 40h22", extra=line("#1e78b4", 5)); i.path("M45 51h38M45 58h34", extra=line("#a5bccb", 2.800))
    for x, h, a in ((46, 12, "#57c6f0"), (57, 20, "#2b9fd2"), (68, 15, "#ffc24a"), (79, 27, "#f0862a")):
        i.rect(x, 95 - h, 7.500, h, 2, a)
    i.save("workspace", "workspace")


def account():
    i = Icon("#55cdf3", "#0d6290")
    i.shadow(64, 108, 40, 8)
    i.circle(64, 66, 41, "#0a3c5f", 'fill-opacity=".4"'); i.circle(64, 63, 41, i.lin("#ffffff", "#bcd3e0")); i.circle(64, 63, 36.500, i.lin("#1d6c97", "#0b3048"))
    i.path("M36 86c2-16 14-22 28-22s26 6 28 22a36.500 36.500 0 0 1-56 0z", i.lin("#ffd971", "#ee8f22")); i.circle(64, 51, 14.500, i.lin("#ffe9cf", "#eab784")); i.path("M49 50c-1-13 8-17 15-17s17 4 15 17c-4-6-8-8-15-8s-11 2-15 8z", "#4a2f22")
    i.circle(96, 93, 15, "#fff"); i.circle(96, 93, 12.500, i.lin("#7be09a", "#199455")); i.path("M90 93.500l4.500 4.500 8-9", extra=line("#fff", 3.800))
    i.save("account", "account")


def specsheet():
    i = Icon("#62d2c4", "#0c4f63")
    i.shadow(64, 108, 42, 8)
    for k in range(5):
        p = 42 + k * 11
        for a, b in (((p, 18), (p, 110)), ((18, p), (110, p))):
            i.path(f"M{a[0]} {a[1]}L{b[0]} {b[1]}", extra=line("#ffdc8a", 4.600))
    i.rect(26, 29, 76, 76, 10, "#04222c", 'fill-opacity=".5"'); i.rect(26, 26, 76, 76, 10, i.lin("#3d5563", "#0f1d27")); i.path("M36 27.500h56", extra=line("#fff", 1.800, .4))
    i.rect(38, 38, 52, 52, 7, i.lin("#e9f0f4", "#8ea2b0")); i.rect(41, 41, 46, 46, 5, i.lin("#c9d6de", "#f3f7f9"))
    i.path("M52 68a12 12 0 0 1 24 0z", i.lin("#ffc93c", "#f08a24")); i.path("M47 72h34M54 78h20", extra=line("#1593bf", 3.200)); i.circle(33, 33, 2.200, "#ffdc8a")
    i.save("specsheet", "specsheet")


def aggiornamenti():
    i = Icon("#8fe39b", "#0f7a58")
    i.shadow(64, 108, 40, 8)
    i.circle(64, 66, 40, "#04382a", 'fill-opacity=".4"'); i.circle(64, 63, 40, i.lin("#ffffff", "#bfdccc")); i.circle(64, 63, 35, i.lin("#1b8f68", "#07402f"))
    for rot in (0, 180):
        i.open(f"rotate({rot} 64 63)"); i.path("M43 60a21.500 21.500 0 0 1 37-12", extra=line("#ffffff", 6.500)); i.path("M85 37l2 18-18-3z", "#ffffff", line("#ffffff", 2)); i.close()
    i.path("M55.500 66a8.500 8.500 0 0 1 17 0z", i.lin("#fff0a8", "#ffbe32")); i.path("M53 70h22", extra=line("#ffd75e", 2.800))
    i.save("aggiornamenti", "update")


def diagnostica():
    i = Icon("#ff9a7a", "#a32a4a")
    i.shadow(64, 108, 46, 8)
    i.rect(18, 28, 92, 66, 10, "#3c0c1c", 'fill-opacity=".45"'); i.rect(18, 25, 92, 66, 10, i.lin("#f6f9fb", "#a3b3bf")); i.rect(23, 30, 82, 56, 6, i.lin("#10283a", "#051019"))
    for k in range(1, 5):
        i.path(f"M{23 + k * 16.400} 32v52", extra=line("#2f7ea3", 1, .4))
    for k in range(1, 4):
        i.path(f"M25 {30 + k * 14}h78", extra=line("#2f7ea3", 1, .4))
    beat = "M27 60h15l6-10 7 24 9-38 8 32 5-8h24"
    i.path(beat, extra=line("#39ff9f", 8, .22)); i.path(beat, extra=line("#6bffb8", 3.800))
    i.path("M54 91h20l3 12H51z", i.lin("#8a9ba8", "#d5e0e8")); i.rect(42, 101, 44, 5, 2.500, "#e8eff3")
    i.save("diagnostica", "neo-diagnostics")


def softlock():
    i = Icon("#6fb4e8", "#1b3f86")
    i.shadow(64, 110, 36, 7)
    i.path("M64 20c12 9 24 12 36 12v28c0 24-16 40-36 49-20-9-36-25-36-49V32c12 0 24-3 36-12z", i.lin("#ffffff", "#a9bfce"))
    i.path("M64 27c11 7 20 10 30 11v23c0 20-13 33-30 41-17-8-30-21-30-41V38c10-1 19-4 30-11z", i.lin("#2b86b8", "#0a2f52")); i.path("M64 27v75c-17-8-30-21-30-41V38c10-1 19-4 30-11z", "#fff", 'fill-opacity=".10"')
    i.path("M53 61V51a11 11 0 0 1 22 0v10", extra=line("#eef4f8", 6))
    i.rect(45, 59, 38, 29, 6, i.lin("#ffdc78", "#ee8f22")); i.circle(64, 71, 4.500, "#5a2f08"); i.path("M64 72v8", extra=line("#5a2f08", 4))
    i.save("softlock", "softlock")


def disinstalla():
    i = Icon("#ffb08a", "#b32d3a")
    i.shadow(64, 106, 46, 8)
    i.path("M30 34h68l12 44H18z", i.lin("#ffffff", "#b5c4cf")); i.rect(18, 74, 92, 28, 8, i.lin("#dfe8ee", "#7d909f")); i.rect(23, 79, 82, 18, 5, i.lin("#3c5060", "#16222c"))
    i.circle(34, 88, 3.200, "#6bffb8"); i.path("M70 84v8M77 84v8M84 84v8M91 84v8", extra=line("#8ba0af", 2.600))
    i.circle(64, 50, 25, "#5a0f18", 'fill-opacity=".3"'); i.circle(64, 47, 25, "#ffffff"); i.circle(64, 47, 21.500, i.lin("#ff7f6e", "#c9252f")); i.path("M54 47h20", extra=line("#ffffff", 7))
    i.save("disinstalla", "uninstall")


def tutte():
    """Pulsante "Tutte le app": due strati, in mezzo il sole che si muove (Dock.qml)."""
    i = Icon("#1f5f93", "#ffb45e")
    i.write(os.path.join(HERE, "horizon-tile-cielo.svg"))
    i = Icon("#000", "#000")
    i.body.clear(); i.defs.clear()
    i.path("M4 66L24 50 52 78H4z", "#2a6b86"); i.path("M74 78l28-26 22 18v8z", "#1b536d"); i.path("M4 74l16-10 24 14H4z", "#123a50")
    i.path("M4 77H124V92a32 32 0 0 1-32 32H36A32 32 0 0 1 4 92z", i.lin("#36a2c6", "#0a3b59"))
    i.path("M5 77.500H123", extra=line("#e9faff", 2, .7))
    for y, w in ((87, 34), (97, 23), (107, 12)):
        i.path(f"M{64 - w} {y}h{2 * w}", extra=line("#ffdf74", 4.200, .95))
    i.rect(5, 5, 118, 118, 31, "none", f'stroke="{i.lin("#fff", "#fff", oa=.65, ob=.06)}" stroke-width="2"')
    i.write(os.path.join(HERE, "horizon-tile-mare.svg"))


ALL = (file, browser, note, terminale, appstore, impostazioni, foto, musica, calendario, calcolatrice, cassaforte, kinect, vrstation, workspace,
       account, specsheet, aggiornamenti, diagnostica, softlock, disinstalla)
if __name__ == "__main__":
    for f in ALL + (tutte,):
        f()
    print(len(ALL), "icone")
