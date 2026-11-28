#!/usr/bin/env python3
"""Neo Diagnostics — interfaccia grafica. Avvio: horizon-neo-diagnostics-gui"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from horizon_common import neo_profile, setup_qml_engine  # noqa: E402

ENGINE = os.path.join(HERE, "engine.py")
LOG_JSON = "/var/log/horizon/neo-diagnostics.jsonl"
LOG_TXT = "/var/log/horizon/neo-diagnostics.log"


class Backend(QObject):
    changed = Signal()
    busyChanged = Signal()
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._report, self._history, self._busy = "", "[]", False
        self._proc = None
        self.load_history()
        hist = json.loads(self._history)
        if hist:
            self._report = json.dumps(hist[0], ensure_ascii=False)

    # --- proprietà per il QML ---
    @Property(str, notify=changed)
    def report(self):
        return self._report

    @Property(str, notify=changed)
    def history(self):
        return self._history

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, constant=True)
    def neoLabel(self):
        p = neo_profile()
        return p.get("label", "") if p else ""

    # --- azioni ---
    def load_history(self):
        runs = []
        try:
            with open(LOG_JSON, encoding="utf-8") as f:
                for line in f:
                    try:
                        runs.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass
        self._history = json.dumps(list(reversed(runs))[:50], ensure_ascii=False)

    def _start(self, program, args):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        self._proc = QProcess(self)
        self._proc.finished.connect(self._done)
        self._proc.start(program, args)

    @Slot()
    def scan(self):
        self._start(sys.executable, [ENGINE, "--json"])

    @Slot()
    def repair(self):
        self._start("pkexec", [ENGINE, "--fix", "--json"])

    def _done(self, code, _status):
        out = bytes(self._proc.readAllStandardOutput()).decode("utf-8", "replace").strip()
        err = bytes(self._proc.readAllStandardError()).decode("utf-8", "replace").strip()
        self._busy = False
        self.busyChanged.emit()
        line = out.splitlines()[-1] if out else ""
        try:
            json.loads(line)
            self._report = line
            self.load_history()
            self.changed.emit()
        except ValueError:
            if code in (126, 127):
                self.message.emit("Autorizzazione annullata")
            else:
                self.message.emit("Analisi non riuscita: " + (err.splitlines()[-1] if err else f"codice {code}"))

    @Slot()
    def openLog(self):
        QProcess.startDetached("xdg-open", [LOG_TXT])


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Neo Diagnostics")
    app.setDesktopFileName("org.horizon.neo-diagnostics")
    app.setWindowIcon(QIcon.fromTheme("horizon-neo-diagnostics"))
    engine = QQmlApplicationEngine()
    setup_qml_engine(engine)
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(os.path.join(HERE, "qml", "Main.qml"))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
