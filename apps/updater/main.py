#!/usr/bin/env python3
"""Aggiornamenti di Horizon OS — interfaccia grafica. Avvio: horizon-update-gui [FILE.iso]"""
import json
import os
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

import engine  # noqa: E402
from horizon_common import human_bytes, setup_qml_engine  # noqa: E402

ENGINE = os.path.join(HERE, "engine.py")
MIGRATE = "/usr/lib/horizon/user-migrate"


class Backend(QObject):
    changed = Signal()
    busyChanged = Signal()
    progress = Signal(int, str)
    finished = Signal(bool, str)
    message = Signal(str)
    onlineChanged = Signal()
    autoChanged = Signal()

    def __init__(self, extra=None):
        super().__init__()
        self._updates, self._history, self._busy, self._done = "[]", "[]", False, False
        self._extra = [os.path.abspath(p) for p in (extra or [])]
        self._proc, self._last = None, ""
        self._net, self._netLast, self._netPct = None, "", -1
        home, _user = engine.user_home()
        self._folder = os.path.join(home, "Aggiornamenti")
        os.makedirs(self._folder, exist_ok=True)
        self._auto = engine.auto_status()
        self._autoBusy = False
        self.rescan()

    # --- proprietà ---
    @Property(str, constant=True)
    def version(self):
        return engine.current_version()

    @Property(str, constant=True)
    def folder(self):
        return self._folder

    @Property(str, notify=changed)
    def updates(self):
        return self._updates

    @Property(str, notify=changed)
    def history(self):
        return self._history

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=busyChanged)
    def rebootNeeded(self):
        return self._done or os.path.exists("/run/reboot-required")

    @Property(bool, notify=onlineChanged)
    def checkingOnline(self):
        return self._net is not None

    @Property(int, notify=onlineChanged)
    def onlinePct(self):
        return self._netPct

    # --- aggiornamenti automatici ---
    @Property(bool, notify=autoChanged)
    def autoEnabled(self):
        return self._auto["config"]["enabled"]

    @Property(bool, notify=autoChanged)
    def autoApps(self):
        return self._auto["config"]["apps"]

    @Property(bool, notify=autoChanged)
    def autoBusy(self):
        return self._autoBusy

    @Property(str, notify=autoChanged)
    def autoLast(self):
        """Ultimo aggiornamento automatico, in parole."""
        last = self._auto.get("last") or {}
        if not last.get("date"):
            return "Non è ancora partito: controlla una volta al giorno, solo con il PC collegato alla corrente."
        d = last["date"].replace("T", " alle ")[:-3]
        if not last.get("ok"):
            return f"Ultimo controllo il {d}: non riuscito ({last.get('error', 'errore')})."
        parts = []
        if last.get("installed"):
            parts.append(f"installato Horizon OS {last['installed']}")
        if last.get("apps"):
            parts.append(f"{last['apps']} app aggiornate")
        return f"Ultimo controllo il {d}: " + (", ".join(parts) if parts else "era già tutto aggiornato") + "."

    @Slot(bool, bool)
    def setAuto(self, enabled, apps):
        if self._autoBusy:
            return
        self._autoBusy = True
        self.autoChanged.emit()
        p = QProcess(self)

        def done(code, _status):
            self._autoBusy = False
            self._auto = engine.auto_status()
            self.autoChanged.emit()
            if code != 0:
                self.message.emit("Impostazione non cambiata" + (": autorizzazione annullata" if code in (126, 127) else ""))
        p.finished.connect(done)
        p.start("pkexec", [ENGINE, "auto-config", f"enabled={'true' if enabled else 'false'}",
                           f"apps={'true' if apps else 'false'}"])

    # --- aggiornamenti via Internet (release GitHub) ---
    @Slot(bool)
    def fetchOnline(self, quiet=False):
        if self._net is not None:
            return
        self._netLast, self._netPct, self._netQuiet = "", -1, quiet
        self._net = QProcess(self)
        self._net.setProcessChannelMode(QProcess.MergedChannels)
        self._net.readyReadStandardOutput.connect(self._netOutput)
        self._net.finished.connect(self._netFinished)
        self._net.start(sys.executable, [ENGINE, "fetch"])
        self.onlineChanged.emit()

    def _netOutput(self):
        for line in bytes(self._net.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
            if line.startswith("PROGRESS "):
                self._netPct = int(line.split()[1])
                self.onlineChanged.emit()
            elif line.startswith(("ERROR ", "DONE")):
                self._netLast = line

    def _netFinished(self, code, _status):
        last, quiet = self._netLast, self._netQuiet
        self._net = None
        self.onlineChanged.emit()
        if last.startswith("DONE "):
            self.message.emit("Scaricato " + os.path.basename(last[5:]))
            self.rescan()
        elif last == "DONE":
            if not quiet:
                self.message.emit("Nessuna versione più nuova online")
        elif not quiet:
            self.message.emit(last.removeprefix("ERROR ") or f"Ricerca online non riuscita (errore {code})")

    # --- ricerca ---
    @Slot()
    def rescan(self):
        def work():
            found = engine.scan()
            seen = {i["path"] for i in found}
            for p in self._extra:
                if p not in seen:
                    i = engine.describe(p)
                    if i:
                        found.append(i)
            for i in found:
                i["sizeText"] = human_bytes(i["size"])
                i["where"] = self._where(i["dir"])
            found.sort(key=lambda i: engine.vtuple(i["version"]), reverse=True)
            self._updates = json.dumps(found, ensure_ascii=False)
            self._history = json.dumps(engine.history()[:30], ensure_ascii=False)
            self.changed.emit()
        threading.Thread(target=work, daemon=True).start()

    def _where(self, d):
        home, _ = engine.user_home()
        if d == self._folder:
            return "Cartella Aggiornamenti"
        if d.startswith(("/media/", "/run/media/")):
            return "Chiavetta USB · " + os.path.basename(d.rstrip("/"))
        if d.startswith(home):
            return "~" + d[len(home):]
        return d

    @Slot(str)
    def addFile(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if not engine.describe(path, deep=False):
            why = engine.not_update_reason(path)
            self.message.emit(why[0].upper() + why[1:] + ".")
            return
        if path not in self._extra:
            self._extra.append(path)
        self.rescan()

    @Slot()
    def openFolder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._folder))

    # --- installazione ---
    @Slot(str)
    def install(self, path):
        if self._busy:
            return
        self._busy, self._last = True, ""
        self.busyChanged.emit()
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._output)
        self._proc.finished.connect(self._finished)
        self._proc.start("pkexec", [ENGINE, "apply", path])

    def _output(self):
        for line in bytes(self._proc.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
            if line.startswith("PROGRESS "):
                _, pct, *msg = line.split(" ", 2)
                self.progress.emit(int(pct), msg[0] if msg else "")
            elif line.startswith(("ERROR ", "DONE")):
                self._last = line

    def _finished(self, code, _status):
        ok = code == 0 and self._last == "DONE"
        msg = "" if ok else ("Autorizzazione annullata" if code in (126, 127)
                             else self._last.removeprefix("ERROR ") or f"errore {code}")
        self._busy, self._done = False, self._done or ok
        if ok and os.path.exists(MIGRATE):
            # novità per l'utente (barra, tema...) subito, senza aspettare il prossimo accesso
            QProcess.startDetached(MIGRATE, [])
        self.busyChanged.emit()
        self.finished.emit(ok, msg)
        self.rescan()

    @Slot()
    def reboot(self):
        QProcess.startDetached("systemctl", ["reboot"])

    @Slot()
    def openLog(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(engine.LOG))


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Aggiornamenti")
    app.setDesktopFileName("org.horizon.update")
    app.setWindowIcon(QIcon.fromTheme("horizon-update"))
    qml = QQmlApplicationEngine()
    setup_qml_engine(qml)
    backend = Backend([a for a in sys.argv[1:] if a.lower().endswith(".iso")])
    qml.rootContext().setContextProperty("backend", backend)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
