#!/usr/bin/env python3
"""App Store di Horizon OS — catalogo curato + ricerca su Flathub e APT. Avvio: horizon-appstore"""
import json
import os
import re
import shlex
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, QSize, Qt, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickImageProvider  # noqa: E402

from horizon_common import run, setup_qml_engine  # noqa: E402

HELPER = os.path.join(HERE, "helper.py")
FLATPAK_ICON_DIRS = [
    "/var/lib/flatpak/exports/share/icons/hicolor/128x128/apps",
    "/var/lib/flatpak/appstream/flathub/x86_64/active/icons/128x128",
    "/var/lib/flatpak/appstream/flathub/x86_64/active/icons/64x64",
]


class IconProvider(QQuickImageProvider):
    """image://appicon/<source>/<nome>: icona del tema (APT) o icona Flathub (Flatpak)."""
    def __init__(self):
        super().__init__(QQuickImageProvider.Pixmap)

    def requestPixmap(self, ident, size, requested):
        source, _, name = ident.partition("/")
        side = requested.width() if requested.width() > 0 else 128
        if source == "flatpak":
            for d in FLATPAK_ICON_DIRS:
                for ext in ("png", "svg"):
                    p = os.path.join(d, f"{name}.{ext}")
                    if os.path.exists(p):
                        pm = QPixmap(p)
                        if not pm.isNull():
                            return pm.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            icon = QIcon.fromTheme(name)
        else:
            icon = QIcon.fromTheme(name)
        if icon.isNull():
            return QPixmap(1, 1)  # il QML mostra l'iniziale colorata
        return icon.pixmap(QSize(side, side))


def bg(fn):
    threading.Thread(target=fn, daemon=True).start()


class Store(QObject):
    catalogChanged = Signal()
    statusChanged = Signal()
    searchResults = Signal(str)
    updatesChanged = Signal()
    progress = Signal(str, int, str)
    finished = Signal(str, bool, str)

    def __init__(self):
        super().__init__()
        with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as f:
            self._catalog = json.load(f)
        self._installed = {}
        self._updates = {"apt": 0, "flatpak": 0}
        self._jobs = {}
        self.refreshStatus()
        # I metadati Flathub (descrizioni, icone) li aggiorna horizon-flatpak-appstream.timer come root:
        # farlo da qui chiederebbe la password a ogni apertura.
        self.refreshUpdates()

    # ---- dati per il QML ----
    @Property(str, notify=catalogChanged)
    def catalog(self):
        return json.dumps(self._catalog, ensure_ascii=False)

    @Property(str, notify=statusChanged)
    def installed(self):
        return json.dumps(self._installed)

    @Property(str, notify=updatesChanged)
    def updates(self):
        return json.dumps(self._updates)

    @Property(str, notify=statusChanged)
    def busyJobs(self):
        return json.dumps(sorted(self._jobs))

    # ---- stato installazione ----
    def _compute_status(self):
        apps = self._catalog["apps"]
        apt_pkgs = [a["pkg"] for a in apps if a["source"] == "apt"]
        out = run(["dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\\n"] + apt_pkgs)
        apt_ok = {l.split()[0] for l in out.splitlines() if l.endswith(" installed")}
        fp = set(run(["flatpak", "list", "--app", "--columns=application"]).split())
        st = {}
        for a in apps:
            st[a["id"]] = (a["pkg"] in apt_ok) if a["source"] == "apt" else (a["id"] in fp)
        for ident in fp:            # app installate fuori dal catalogo (ricerca)
            st.setdefault(ident, True)
        return st

    @Slot()
    def refreshStatus(self):
        def work():
            self._installed = self._compute_status()
            self.statusChanged.emit()
        bg(work)

    @Slot()
    def refreshUpdates(self):
        def work():
            apt_n = len([l for l in run(["apt", "list", "--upgradable"], timeout=60).splitlines() if "/" in l])
            fp_n = len(run(["flatpak", "remote-ls", "--updates", "--system", "--columns=application"], timeout=120).split())
            self._updates = {"apt": apt_n, "flatpak": fp_n}
            self.updatesChanged.emit()
        bg(work)

    # ---- ricerca (catalogo + Flathub + APT) ----
    @Slot(str)
    def search(self, query):
        q = query.strip()
        if len(q) < 2:
            self.searchResults.emit("[]")
            return

        def work():
            ql = q.lower()
            res, seen = [], set()
            for a in self._catalog["apps"]:
                if ql in a["name"].lower() or ql in a["summary"].lower() or ql in a.get("pkg", "").lower():
                    res.append(a); seen.add(a["id"])
            for line in run(["flatpak", "search", "--columns=application,name,description", q], timeout=60).splitlines()[:25]:
                parts = line.split("\t")
                if len(parts) >= 2 and re.match(r"^[\w.\-]+$", parts[0]) and parts[0] not in seen:
                    seen.add(parts[0])
                    res.append({"id": parts[0], "source": "flatpak", "name": parts[1], "category": "",
                                "summary": parts[2] if len(parts) > 2 else "", "description": parts[2] if len(parts) > 2 else "",
                                "color": "#241a30"})
            for line in run(["apt-cache", "search", "--names-only", q], timeout=60).splitlines()[:15]:
                pkg, _, desc = line.partition(" - ")
                if pkg and pkg not in seen and not pkg.endswith(("-dev", "-dbg", "-doc", "-data")):
                    seen.add(pkg)
                    res.append({"id": pkg, "source": "apt", "pkg": pkg, "icon": pkg, "name": pkg, "category": "",
                                "summary": desc, "description": desc, "color": "#1f1a2a"})
            for r in res:
                if r["id"] not in self._installed and r["source"] == "apt":
                    st = run(["dpkg-query", "-W", "-f=${db:Status-Status}", r["pkg"]])
                    self._installed[r["id"]] = st == "installed"
            self.statusChanged.emit()
            self.searchResults.emit(json.dumps(res, ensure_ascii=False))
        bg(work)

    # ---- installazione / rimozione ----
    def _helper(self, key, args):
        if key in self._jobs:
            return
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        buf = {"last": ""}

        def on_output():
            for line in bytes(p.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
                if line.startswith("PROGRESS "):
                    _, pct, *msg = line.split(" ", 2)
                    self.progress.emit(key, int(pct), msg[0] if msg else "")
                elif line.startswith(("ERROR ", "DONE")):
                    buf["last"] = line

        def on_done(code, _status):
            self._jobs.pop(key, None)
            ok = code == 0 and buf["last"] == "DONE"
            msg = "" if ok else ("Autorizzazione annullata" if code in (126, 127)
                                 else buf["last"].removeprefix("ERROR ") or f"errore {code}")
            self.finished.emit(key, ok, msg)
            self.refreshStatus()
            self.refreshUpdates()
            self.statusChanged.emit()

        p.readyReadStandardOutput.connect(on_output)
        p.finished.connect(on_done)
        self._jobs[key] = p
        self.statusChanged.emit()
        p.start("pkexec", [HELPER] + args)

    @Slot(str, str, str)
    def install(self, ident, source, pkg):
        self._helper(ident, ["install", source, pkg if source == "apt" else ident])

    @Slot(str, str, str)
    def remove(self, ident, source, pkg):
        self._helper(ident, ["remove", source, pkg if source == "apt" else ident])

    @Slot()
    def updateAll(self):
        self._helper("__update__", ["update"])

    @Slot(str, str, str)
    def launch(self, ident, source, pkg):
        if source == "flatpak":
            subprocess.Popen(["flatpak", "run", ident], start_new_session=True)
            return
        desktops = [l for l in run(["dpkg", "-L", pkg]).splitlines()
                    if l.startswith("/usr/share/applications/") and l.endswith(".desktop")]
        for d in desktops:
            try:
                text = open(d, encoding="utf-8").read()
            except OSError:
                continue
            m = re.search(r"^Exec=(.+)$", text, re.M)
            if m and "NoDisplay=true" not in text:
                cmd = [a for a in shlex.split(m.group(1)) if not a.startswith("%")]
                subprocess.Popen(cmd, start_new_session=True)
                return
        self.finished.emit(ident, False, "Questo pacchetto non ha un'app da aprire")


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("App Store")
    app.setDesktopFileName("org.horizon.appstore")
    app.setWindowIcon(QIcon.fromTheme("horizon-appstore"))
    engine = QQmlApplicationEngine()
    setup_qml_engine(engine)
    engine.addImageProvider("appicon", IconProvider())
    store = Store()
    engine.rootContext().setContextProperty("store", store)
    engine.load(os.path.join(HERE, "qml", "Main.qml"))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
