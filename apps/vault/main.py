#!/usr/bin/env python3
"""Cassaforte — cartella cifrata e protetta da password (gocryptfs). La logica sta in vault.py."""
import json
import os
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from horizon_common import setup_qml_engine  # noqa: E402
import vault  # noqa: E402

SETTINGS = os.path.join(vault.DATA, "impostazioni.json")


def load_settings():
    try:
        with open(SETTINGS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


class Backend(QObject):
    changed = Signal()
    message = Signal(str)
    done = Signal(str)          # azione riuscita (il QML svuota i campi password)
    codeSent = Signal()         # codice di recupero mandato via email

    def __init__(self):
        super().__init__()
        self._st = vault.status()
        self._busy = ""
        self._settings = load_settings()
        t = QTimer(self)
        t.timeout.connect(self.refresh)
        t.start(3000)           # si accorge della chiusura automatica per inattività

    @Property(str, constant=True)
    def icon(self):
        for p in ("/usr/share/icons/hicolor/scalable/apps/horizon-vault.svg",
                  os.path.join(HERE, "..", "icons", "horizon-vault.svg")):
            if os.path.isfile(p):
                return "file://" + os.path.abspath(p)
        return ""

    @Property(bool, notify=changed)
    def tools(self):
        return self._st["tools"]

    @Property(bool, notify=changed)
    def exists(self):
        return self._st["exists"]

    @Property(bool, notify=changed)
    def isOpen(self):
        return self._st["open"]

    @Property(str, constant=True)
    def mount(self):
        return vault.MOUNT

    @Property(str, notify=changed)
    def busy(self):
        return self._busy

    @Property(int, notify=changed)
    def idle(self):
        return int(self._settings.get("idle", 15))

    @idle.setter
    def idle(self, m):
        self._settings["idle"] = int(m)
        os.makedirs(vault.DATA, mode=0o700, exist_ok=True)
        with open(SETTINGS, "w") as f:
            json.dump(self._settings, f)
        self.changed.emit()

    @Property(bool, notify=changed)
    def recovery(self):
        return self._st.get("recovery", False)

    @Property(str, notify=changed)
    def recoveryEmail(self):
        return self._st.get("recovery_email", "")

    @Property(str, notify=changed)
    def account(self):
        """Email di Horizon Account con cui è fatto l'accesso su questo PC ("" se nessuno)."""
        return self._st.get("account", "")

    @Property(int, constant=True)
    def minLength(self):
        return vault.MIN_LEN

    @Slot()
    def refresh(self):
        st = vault.status()
        if st != self._st:
            self._st = st
            self.changed.emit()

    def _do(self, label, fn, ok_msg, then_open=False):
        if self._busy:
            return
        self._busy = label
        self.changed.emit()

        def work():
            try:
                fn()
                self.done.emit(ok_msg)
                if ok_msg:
                    self.message.emit(ok_msg)
                if then_open:
                    self.openFolder()
            except (vault.VaultError, OSError, subprocess.SubprocessError) as e:
                self.message.emit(str(e)[:1].upper() + str(e)[1:])
            finally:
                self._busy = ""
                self._st = vault.status()
                self.changed.emit()
        threading.Thread(target=work, daemon=True).start()

    @Slot(str, str, bool)
    def create(self, pw, again, recovery):
        if pw != again:
            self.message.emit("Le due password non sono uguali")
            return

        def fn():
            try:
                vault.create(pw, recovery=recovery)
            finally:
                if vault.exists():
                    vault.open_(pw, self.idle)
        self._do("Creo la Cassaforte", fn, "Cassaforte pronta: metti qui i tuoi file riservati", then_open=True)

    @Slot(str)
    def unlock(self, pw):
        self._do("Apro la Cassaforte", lambda: vault.open_(pw, self.idle), "", then_open=True)

    @Slot()
    def lock(self):
        self._do("Chiudo la Cassaforte", vault.close, "Cassaforte chiusa")

    @Slot(str, str, str)
    def changePassword(self, old, new, again):
        if new != again:
            self.message.emit("Le due nuove password non sono uguali")
            return
        self._do("Cambio la password", lambda: vault.passwd(old, new), "Password cambiata")

    # ---------- recupero con Horizon Account ----------

    @Slot(str)
    def enableRecovery(self, pw):
        self._do("Attivo il recupero", lambda: vault.recovery_on(pw),
                 "Recupero attivo: se dimentichi la password ti arriva un codice via email")

    @Slot()
    def disableRecovery(self):
        self._do("Spengo il recupero", vault.recovery_off, "Recupero spento")

    @Slot()
    def sendRecovery(self):
        def fn():
            self.message.emit("Codice mandato a " + vault.recovery_send() + ": controlla la posta")
            self.codeSent.emit()
        self._do("Mando il codice", fn, "")


    @Slot(str, str, str)
    def finishRecovery(self, code, new, again):
        if new != again:
            self.message.emit("Le due nuove password non sono uguali")
            return
        self._do("Imposto la nuova password", lambda: vault.recovery_finish(code, new),
                 "Nuova password impostata: ora puoi aprire la Cassaforte")

    @Slot()
    def openAccount(self):
        subprocess.Popen(["horizon-account"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot()
    def openFolder(self):
        if vault.is_open():
            subprocess.Popen(["xdg-open", vault.MOUNT], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot()
    def installTools(self):
        subprocess.Popen(["horizon-appstore"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Cassaforte")
    app.setDesktopFileName("org.horizon.vault")
    app.setWindowIcon(QIcon.fromTheme("horizon-vault"))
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
