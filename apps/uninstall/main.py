#!/usr/bin/env python3
"""Disinstalla Horizon OS — interfaccia grafica. Avvio: horizon-uninstall-gui"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

import engine  # noqa: E402
from horizon_common import human_bytes, setup_qml_engine  # noqa: E402

ENGINE = os.path.join(HERE, "engine.py")


class Backend(QObject):
    changed = Signal()
    progress = Signal(int, str)
    finished = Signal(bool, str)
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._busy, self._file, self._last, self._proc = False, "", "", None
        self._info = engine.check()

    @Property(str, notify=changed)
    def info(self):
        return json.dumps(self._info)

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(bool, notify=changed)
    def armed(self):
        return bool(self._info.get("armed"))

    @Property(str, notify=changed)
    def file(self):
        return self._file

    @Property(str, notify=changed)
    def fileText(self):
        return f"{os.path.basename(self._file)} ({human_bytes(os.path.getsize(self._file))})" if self._file else ""

    @Slot(str)
    def chooseFile(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if not engine.is_recovery_iso(path):
            self.message.emit("Questo file non è Horizon Recovery (horizon-recovery-…-amd64.iso)")
            return
        self._file = path
        self.changed.emit()

    @Slot(str)
    def prepare(self, source):
        self._run(["prepare", "--recovery", self._file if source == "file" else source])

    @Slot()
    def cancel(self):
        self._run(["cancel"])

    def _run(self, args):
        if self._busy:
            return
        self._busy, self._last = True, ""
        self.changed.emit()
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._output)
        self._proc.finished.connect(self._finished)
        self._proc.start("pkexec", [ENGINE] + args)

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
        self._busy = False
        self._info = engine.check()
        self.changed.emit()
        self.finished.emit(ok, msg)

    @Slot()
    def reboot(self):
        QProcess.startDetached("systemctl", ["reboot"])


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Disinstalla Horizon OS")
    app.setDesktopFileName("org.horizon.uninstall")
    app.setWindowIcon(QIcon.fromTheme("horizon-uninstall"))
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
