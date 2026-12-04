#!/usr/bin/env python3
"""App Store di Horizon OS — catalogo curato + ricerca su Flathub, APT e nei gestori aggiuntivi
(pacman di Arch Linux e dnf di Fedora, con Distrobox). Apre anche i file .deb.

Avvio: horizon-appstore [FILE.deb]"""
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
CONTAINERS = os.path.join(HERE, "containers.py")
PY = sys.executable or "/usr/bin/python3"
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


def deb_info(path):
    """Dati di un file .deb per la pagina di installazione (ok=False se non è valido)."""
    info = {"path": path, "ok": False}
    if os.path.isfile(path) and path.endswith(".deb"):
        fields = ["Package", "Version", "Architecture", "Maintainer", "Installed-Size", "Description",
                  "Homepage", "Depends"]
        out = run(["dpkg-deb", "-f", path] + fields, timeout=30)
        cur = {}
        key = None
        for line in out.splitlines():
            k, sep, v = line.partition(": ")
            if sep and not line.startswith(" "):
                key = k; cur[k] = v
            elif key:
                cur[key] += "\n" + line.strip(" .")
        if cur.get("Package"):
            desc = cur.get("Description", "")
            summary, _, long = desc.partition("\n")
            st, _, ver = run(["dpkg-query", "-W", "-f=${db:Status-Status} ${Version}", cur["Package"]]).partition(" ")
            installed = ver.strip() if st == "installed" else ""
            arch = cur.get("Architecture", "")
            info.update(ok=True, pkg=cur["Package"], name=cur["Package"], version=cur.get("Version", ""),
                        arch=arch, archOk=arch in ("amd64", "all", "i386"),
                        maintainer=cur.get("Maintainer", ""), summary=summary,
                        description=long.strip() or summary, homepage=cur.get("Homepage", ""),
                        size=int(cur.get("Installed-Size", "0") or 0) * 1024,
                        file=os.path.basename(path), fileSize=os.path.getsize(path),
                        installed=installed)
    return info


def bg(fn):
    threading.Thread(target=fn, daemon=True).start()


class Store(QObject):
    catalogChanged = Signal()
    statusChanged = Signal()
    searchResults = Signal(str)
    updatesChanged = Signal()
    progress = Signal(str, int, str)
    finished = Signal(str, bool, str)
    managersChanged = Signal()
    debLoaded = Signal(str)

    def __init__(self, deb=""):
        super().__init__()
        self._deb = os.path.abspath(deb) if deb else ""
        self._managers = {"tools": False, "managers": []}
        self.refreshManagers()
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

    @Property(str, constant=True)
    def startDeb(self):
        return self._deb

    @Property(str, notify=managersChanged)
    def managers(self):
        return json.dumps(self._managers, ensure_ascii=False)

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
            for m in self._managers.get("managers", []):
                if not m["active"]:
                    continue
                try:
                    found = json.loads(run([PY, CONTAINERS, "search", m["id"], q], timeout=320) or "[]")
                except ValueError:
                    found = []
                for f in found[:12]:
                    ident = f"{m['id']}:{f['pkg']}"
                    self._installed[ident] = f["installed"]
                    res.append({"id": ident, "source": m["id"], "pkg": f["pkg"], "icon": f["pkg"], "name": f["pkg"],
                                "category": "", "summary": f["summary"], "version": f.get("version", ""),
                                "description": f["summary"], "color": m["color"],
                                "origin": f"{m['name']} ({m['pm']})"})
            for r in res:
                if r["id"] not in self._installed and r["source"] == "apt":
                    st = run(["dpkg-query", "-W", "-f=${db:Status-Status}", r["pkg"]])
                    self._installed[r["id"]] = st == "installed"
            self.statusChanged.emit()
            self.searchResults.emit(json.dumps(res, ensure_ascii=False))
        bg(work)

    # ---- installazione / rimozione ----
    def _helper(self, key, args, then=None):
        self._job(key, "pkexec", [HELPER] + args, then)

    def _job(self, key, program, args, then=None):
        """Processo con righe PROGRESS/DONE/ERROR. Alla fine chiama then(ok, msg): se restituisce True
        è partito un passo successivo con la stessa chiave e il risultato arriverà da quello."""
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
            if then is not None and then(ok, msg):
                return                      # è partito il passo successivo
            self.finished.emit(key, ok, msg)
            self.refreshStatus()
            self.refreshUpdates()
            self.statusChanged.emit()

        p.readyReadStandardOutput.connect(on_output)
        p.finished.connect(on_done)
        self._jobs[key] = p
        self.statusChanged.emit()
        p.start(program, args)

    @Slot(str, str, str)
    def install(self, ident, source, pkg):
        if source in ("apt", "flatpak"):
            self._helper(ident, ["install", source, pkg if source == "apt" else ident])
        else:
            self._job(ident, PY, [CONTAINERS, "install", source, pkg])

    @Slot(str, str, str)
    def remove(self, ident, source, pkg):
        if source in ("apt", "flatpak"):
            self._helper(ident, ["remove", source, pkg if source == "apt" else ident])
        else:
            self._job(ident, PY, [CONTAINERS, "uninstall", source, pkg])

    # ---- file .deb ----
    @Slot(str)
    def loadDeb(self, path):
        path = path.removeprefix("file://")

        def work():
            info = deb_info(path)
            self.debLoaded.emit(json.dumps(info, ensure_ascii=False))
        bg(work)

    @Slot(str)
    def installDeb(self, path):
        self._helper("__deb__", ["install-deb", path.removeprefix("file://")])

    # ---- gestori di pacchetti aggiuntivi ----
    @Slot()
    def refreshManagers(self):
        def work():
            try:
                self._managers = json.loads(run([PY, CONTAINERS, "list"], timeout=60) or "{}")
            except ValueError:
                pass
            self._managers.setdefault("managers", [])
            self.managersChanged.emit()
        bg(work)

    @Slot(str)
    def addManager(self, ident):
        key = "__mgr__" + ident

        def create(ok=True, msg=""):
            if not ok:
                return False
            self._jobs.pop(key, None)
            self._job(key, PY, [CONTAINERS, "add", ident], lambda ok2, m2: self.refreshManagers())
            return True

        if self._managers.get("tools"):
            create()
        else:   # prima volta: Distrobox e Podman (serve la password)
            self._helper(key, ["containers"], create)

    @Slot(str)
    def removeManager(self, ident):
        self._job("__mgr__" + ident, PY, [CONTAINERS, "remove", ident], lambda ok, m: self.refreshManagers())

    @Slot()
    def updateAll(self):
        self._helper("__update__", ["update"])

    @Slot(str, str, str)
    def launch(self, ident, source, pkg):
        if source not in ("apt", "flatpak"):
            def work():
                try:
                    cmd = json.loads(run([PY, CONTAINERS, "launch-cmd", source, pkg], timeout=60) or "[]")
                except ValueError:
                    cmd = []
                if cmd:
                    subprocess.Popen(cmd, start_new_session=True)
                else:
                    self.finished.emit(ident, False, "Questo pacchetto non ha un'app da aprire")
            bg(work)
            return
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
    deb = next((a for a in sys.argv[1:] if a.endswith(".deb")), "")
    store = Store(deb.removeprefix("file://"))
    engine.rootContext().setContextProperty("store", store)
    engine.load(os.path.join(HERE, "qml", "Main.qml"))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
