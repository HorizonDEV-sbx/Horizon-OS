#!/usr/bin/env python3
"""Sviluppo rapido: impacchetta le app Horizon (stessa disposizione dello stage 60) in out/devpush/horizon-apps.tar.gz.
Nella VM (rete QEMU user, l'host è 10.0.2.2):
  curl -s http://10.0.2.2:18765/install.sh | sudo bash
"""
import io
import os
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out", "devpush")
A = os.path.join(ROOT, "apps")

WRAP = """#!/bin/sh
export QT_QUICK_CONTROLS_STYLE=${QT_QUICK_CONTROLS_STYLE:-org.kde.desktop}
ls /dev/dri/renderD* >/dev/null 2>&1 || export QT_QUICK_BACKEND=software
exec /usr/bin/python3 %s "$@"
"""


def add_tree(tar, src, dst, exclude=("system", "__pycache__")):
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in exclude]
        for f in files:
            p = os.path.join(base, f)
            rel = os.path.relpath(p, src)
            ti = tar.gettarinfo(p, os.path.join(dst, rel))
            ti.mode = 0o755 if f.endswith(".py") or "neo-profile" in f else 0o644
            ti.uid = ti.gid = 0
            with open(p, "rb") as fh:
                tar.addfile(ti, fh)


def add_text(tar, path, text, mode=0o644):
    data = text.encode()
    ti = tarfile.TarInfo(path)
    ti.size, ti.mode = len(data), mode
    tar.addfile(ti, io.BytesIO(data))


def main():
    os.makedirs(OUT, exist_ok=True)
    with tarfile.open(os.path.join(OUT, "horizon-apps.tar.gz"), "w:gz") as t:
        for app in ("specsheet", "neo-diagnostics", "appstore"):
            add_tree(t, os.path.join(A, app), f"usr/lib/horizon/apps/{app}")
        add_tree(t, os.path.join(A, "common", "qml"), "usr/lib/horizon/qml")
        add_tree(t, os.path.join(A, "common", "python"), "usr/lib/horizon/python")
        for name, script in (("horizon-specsheet", "specsheet/main.py"),
                             ("horizon-neo-diagnostics-gui", "neo-diagnostics/main.py"),
                             ("horizon-appstore", "appstore/main.py")):
            add_text(t, f"usr/bin/{name}", WRAP % f"/usr/lib/horizon/apps/{script}", 0o755)
        for d in os.listdir(os.path.join(A, "desktop")):
            t.add(os.path.join(A, "desktop", d), f"usr/share/applications/{d}")
        for i in os.listdir(os.path.join(A, "icons")):
            t.add(os.path.join(A, "icons", i), f"usr/share/icons/hicolor/scalable/apps/{i}")
        for app in ("neo-diagnostics", "appstore"):
            sysd = os.path.join(A, app, "system")
            for f in os.listdir(sysd):
                dst = "usr/share/polkit-1/actions" if f.endswith(".policy") else "etc/systemd/system"
                t.add(os.path.join(sysd, f), f"{dst}/{f}")
        N = os.path.join(ROOT, "neo")
        t.add(os.path.join(N, "neo-profile"), "usr/lib/horizon/neo-profile")
        add_tree(t, os.path.join(N, "profiles"), "usr/lib/horizon/neo")
        t.add(os.path.join(N, "horizon-neo-profile.service"), "etc/systemd/system/horizon-neo-profile.service")
        t.add(os.path.join(N, "60-horizon-iosched.rules"), "etc/udev/rules.d/60-horizon-iosched.rules")
    with open(os.path.join(OUT, "install.sh"), "w") as f:
        f.write("""set -e
apt-get install -y -q --no-install-recommends python3-gi python3-pyside6.qtcore python3-pyside6.qtgui \\
  python3-pyside6.qtqml python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 qml6-module-qtquick-controls \\
  qml6-module-qtquick-layouts qml6-module-qtquick-templates qml6-module-qtqml-workerscript pkexec vulkan-tools >/dev/null
curl -s http://10.0.2.2:18765/horizon-apps.tar.gz | tar -xz -C / --no-same-owner
ln -sf /usr/lib/horizon/apps/neo-diagnostics/engine.py /usr/bin/horizon-neo-diagnostics
systemctl daemon-reload; systemctl enable --now horizon-neo-profile.service horizon-neo-diagnostics.timer >/dev/null 2>&1 || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
echo DEVPUSH_OK
""")
    print(os.path.join(OUT, "horizon-apps.tar.gz"))


if __name__ == "__main__":
    main()
