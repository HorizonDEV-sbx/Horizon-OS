#!/usr/bin/env python3
"""Comandi alla VM di sviluppo in sequenza: shot FILE | move X Y | click X Y [right] | down | up | key meta_l-d | type testo | wait S
Più comandi separati da  +   Coordinate in pixel dello schermo (W×H dall'ambiente, 1440×900)."""
import json, os, socket, sys, time
W, H = int(os.environ.get("W", 1440)), int(os.environ.get("H", 900))
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
def q(c, **a):
    f.write(json.dumps({"execute": c, "arguments": a}) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r: return r["return"]
        if "error" in r: sys.exit(str(r["error"]))
f.readline(); q("qmp_capabilities")
ev = lambda *e: q("input-send-event", events=list(e))
def move(x, y): ev(*({"type": "abs", "data": {"axis": a, "value": int(v)}} for a, v in (("x", x * 32767 / W), ("y", y * 32767 / H))))
def btn(d, b="left"): ev({"type": "btn", "data": {"down": d, "button": b}})
def key(k): q("send-key", keys=[{"type": "qcode", "data": x} for x in k.split("-")])
pos = [W / 2, H / 2]
for c in " ".join(sys.argv[2:]).split(" + "):
    c, *a = c.split()
    if c == "shot": q("screendump", filename=os.path.abspath(a[0]), format="png")
    elif c == "move":
        t = [float(a[0]), float(a[1])]
        for i in range(1, 9): move(*(p + (e - p) * i / 8 for p, e in zip(pos, t))); time.sleep(.015)
        pos = t
    elif c == "click":
        pos = [float(a[0]), float(a[1])]; move(*pos); time.sleep(.08); b = a[2] if len(a) > 2 else "left"; btn(True, b); time.sleep(.05); btn(False, b)
    elif c in ("down", "up"): btn(c == "down")
    elif c == "key": key(a[0])
    elif c == "type":
        for ch in " ".join(a): key({" ": "spc", ".": "dot", "-": "minus", ":": "shift-dot", "/": "shift-7", ",": "comma"}.get(ch, "shift-" + ch.lower() if ch.isupper() else ch)); time.sleep(.04)
    elif c == "wait": time.sleep(float(a[0]))
