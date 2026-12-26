#!/usr/bin/env python3
"""Horizon SoftLock — interfaccia grafica. Avvio: horizon-softlock-gui"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

import engine  # noqa: E402
from horizon_common import setup_qml_engine  # noqa: E402


class Backend(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._busy, self._error = False, ""

    @Property(bool, notify=changed)
    def locked(self):
        return engine.enabled()

    @Property(bool, constant=True)
    def live(self):
        return engine.live()

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Slot(bool)
    def setLocked(self, on):
        if self._busy:
            return
        self._busy, self._error = True, ""
        self.changed.emit()
        p = QProcess(self)

        def done(code, _status):
            out = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            self._busy = False
            self._error = "" if code == 0 else "Autorizzazione annullata" if code in (126, 127) else out.removeprefix("ERROR ").strip() or f"errore {code}"
            self.changed.emit()
        p.finished.connect(done)
        p.start("pkexec", [os.path.join(HERE, "engine.py"), "on" if on else "off"])

    @Slot()
    def uninstall(self):
        QProcess.startDetached("horizon-uninstall-gui", [])


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon SoftLock")
    app.setDesktopFileName("org.horizon.softlock")
    app.setWindowIcon(QIcon.fromTheme("horizon-softlock"))
    qml = QQmlApplicationEngine()
    setup_qml_engine(qml)
    backend = Backend()
    qml.rootContext().setContextProperty("backend", backend)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
