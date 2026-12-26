#!/usr/bin/env python3
"""Horizon Recovery — interfaccia a schermo intero (gira come utente "recovery", il motore come root con sudo)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PySide6.QtCore import Property, QObject, QProcess, QTimer, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

try:
    from PySide6.QtWebEngineQuick import QtWebEngineQuick
except ImportError:                       # senza browser restano i file ISO di Windows da chiavetta
    QtWebEngineQuick = None

ENGINE = os.path.join(HERE, "engine.py")
SUDO = [] if os.geteuid() == 0 or os.environ.get("HZREC_NOSUDO") else ["sudo", "-n"]


class Backend(QObject):
    changed = Signal()
    reply = Signal(str, str, str)          # comando, risposta JSON, errore
    progress = Signal(int, str)
    finished = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self._status, self._busy, self._procs, self._last = "{}", False, {}, ""

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(bool, constant=True)
    def web(self):
        return QtWebEngineQuick is not None

    def _start(self, args, inp, done, line=None):
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.MergedChannels)
        buf = []

        def read():
            for x in bytes(p.readAllStandardOutput()).decode("utf-8", "replace").splitlines():
                if line and line(x):
                    continue
                buf.append(x)

        def end(code, _s):
            read()
            self._procs.pop(id(p), None)
            done(code, buf)
        p.readyReadStandardOutput.connect(read)
        p.finished.connect(end)
        self._procs[id(p)] = p
        cmd = SUDO + [ENGINE] + args
        p.start(cmd[0], cmd[1:])
        if inp is not None:
            p.write(inp.encode())
        p.closeWriteChannel()

    @Slot(str, str, str)
    def call(self, cmd, arg="", inp=""):
        """Comandi brevi del motore: la risposta arriva con il segnale reply."""
        def done(_code, buf):
            err = next((x[6:] for x in buf if x.startswith("ERROR ")), "")
            data = next((x for x in reversed(buf) if x[:1] in "[{"), "")
            if cmd == "status" and data:
                self._status = data
                self.changed.emit()
            self.reply.emit(cmd, data, err or ("" if data else "nessuna risposta"))
        self._start([cmd] + ([arg] if arg else []), inp or None, done)

    @Slot(str)
    def prepare(self, req):
        if self._busy:
            return
        self._busy, self._last = True, ""
        self.changed.emit()

        def line(x):
            if x.startswith("PROGRESS "):
                _, pct, *msg = x.split(" ", 2)
                self.progress.emit(int(pct), msg[0] if msg else "")
                return True
            if x.startswith(("ERROR ", "DONE")):
                self._last = x
            return False

        def done(code, _buf):
            ok = code == 0 and self._last == "DONE"
            self._busy = False
            self.changed.emit()
            self.finished.emit(ok, "" if ok else self._last.removeprefix("ERROR ") or f"errore {code}")
        self._start(["prepare"], json.dumps(json.loads(req)), done, line)

    @Slot(str)
    def power(self, what):
        if what in ("reboot", "poweroff"):
            cmd = SUDO + ["systemctl", what]
            QProcess.startDetached(cmd[0], cmd[1:])


def main():
    if QtWebEngineQuick:
        QtWebEngineQuick.initialize()
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon Recovery")
    qml = QQmlApplicationEngine()
    for d in (os.path.join(HERE, "common"), os.path.join(HERE, "..", "..", "apps", "common", "qml")):
        if os.path.isdir(d):
            qml.addImportPath(d)
    backend = Backend()
    qml.rootContext().setContextProperty("backend", backend)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        sys.exit(1)
    QTimer.singleShot(0, lambda: backend.call("status", "", ""))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
