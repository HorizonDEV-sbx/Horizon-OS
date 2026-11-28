#!/usr/bin/env python3
"""Specsheet — elenca le specifiche del dispositivo. Avvio: horizon-specsheet  (--text per l'output testuale)"""
import json
import os
import sys

sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common", "python"))

import specs  # noqa: E402

if "--text" in sys.argv:
    print(specs.as_text(specs.collect()))
    sys.exit(0)

from PySide6.QtCore import Property, QObject, QThread, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from horizon_common import setup_qml_engine  # noqa: E402


class Collector(QThread):
    done = Signal(str)

    def run(self):
        self.done.emit(json.dumps(specs.collect(), ensure_ascii=False))


class Backend(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._json = ""
        self._data = None
        self.refresh()

    def _set(self, js):
        self._json = js
        self._data = json.loads(js)
        self.changed.emit()

    @Property(str, notify=changed)
    def data(self):
        return self._json

    @Slot()
    def refresh(self):
        self._worker = Collector()
        self._worker.done.connect(self._set)
        self._worker.start()

    @Slot(result=bool)
    def copy(self):
        if not self._data:
            return False
        QGuiApplication.clipboard().setText(specs.as_text(self._data))
        return True

    @Slot(result=str)
    def export(self):
        if not self._data:
            return ""
        docs = os.path.expanduser("~/Documenti")
        target = docs if os.path.isdir(docs) else os.path.expanduser("~")
        path = os.path.join(target, "Specsheet.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(specs.as_text(self._data))
        return path


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Specsheet")
    app.setDesktopFileName("org.horizon.specsheet")
    app.setWindowIcon(QIcon.fromTheme("horizon-specsheet"))
    engine = QQmlApplicationEngine()
    setup_qml_engine(engine)
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "Main.qml"))
    if not engine.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
