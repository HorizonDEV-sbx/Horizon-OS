#!/usr/bin/env python3
"""Passi di prova: ogni riga di /out/steps (o predefiniti) è  shot NOME | run COMANDO | wait S | key | click X Y [destro]"""
import os, struct, subprocess, sys, time
import dbus
from PIL import Image
bus = dbus.SessionBus()
def shot(name):
    r, w = os.pipe()
    o = dbus.Interface(bus.get_object("org.kde.KWin.ScreenShot2", "/org/kde/KWin/ScreenShot2"), "org.kde.KWin.ScreenShot2")
    import threading
    buf = []
    def rd():
        while (c := os.read(r, 1 << 20)): buf.append(c)
    t = threading.Thread(target=rd); t.start()
    m = o.CaptureActiveScreen({"include-cursor": True, "native-resolution": True}, fd := dbus.types.UnixFd(w))
    os.close(w); os.close(fd.take()); t.join(10)
    Image.frombuffer("RGBA", (int(m["width"]), int(m["height"])), b"".join(buf), "raw", "BGRA", int(m["stride"]), 1).convert("RGB").save(f"/out/{name}.png")
    print("foto", name)
for line in open(sys.argv[1]) if len(sys.argv) > 1 else ["shot base"]:
    c, _, a = line.strip().partition(" ")
    if c == "shot": shot(a)
    elif c == "run": subprocess.Popen(a, shell=True, stdout=open("/out/run.log", "a"), stderr=subprocess.STDOUT)
    elif c == "do": print(subprocess.run(a, shell=True, capture_output=True, text=True).stdout.strip()[:1500])
    elif c == "wait": time.sleep(float(a))
