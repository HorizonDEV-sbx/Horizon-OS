#!/usr/bin/env python3
"""Horizon Account — l'account di Horizon OS (Impostazioni → Sistema → Horizon Account).

Accesso, nuovo account, password dimenticata (codice via email), profilo (nome e foto), dispositivi
dell'account, impostazioni sincronizzate e uscita. La sessione è condivisa con le altre app tramite
hzaccount (~/.config/horizon-account/session.json).

  horizon-account              # apre l'app
  horizon-account --welcome    # benvenuto al primo accesso (con "Più tardi"); esce subito se non serve
"""
import argparse
import os
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

import hzaccount as hza  # noqa: E402

PHOTO_SIDE = 256


def wait_for_desktop_welcome():
    """Al primo avvio il desktop chiede quanto animarsi: il benvenuto dell'account viene dopo, non sopra."""
    import configparser
    path = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "horizonshellrc")
    if not os.path.exists("/usr/bin/horizon-shell"):
        return
    for _ in range(3600):
        c = configparser.ConfigParser(strict=False)
        try:
            c.read(path)
            if c.get("General", "Benvenuto", fallback="").lower() == "true":
                return
        except configparser.Error:
            pass
        time.sleep(1)


def welcome_needed():
    return not hza.logged_in() and not hza.settings().get("welcomed")


def shrink_photo(path):
    """Foto del profilo: quadrata 256×256, JPEG (sta nei 192 KB del server)."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage
    img = QImage(path)
    if img.isNull():
        raise hza.AccountError("bad_photo", "immagine non leggibile")
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    img = img.scaled(PHOTO_SIDE, PHOTO_SIDE, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    for q in (88, 75, 60):
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.convertToFormat(QImage.Format_RGB888).save(buf, "JPEG", q)
        if ba.size() < 180 * 1024:
            return bytes(ba.data())
    raise hza.AccountError("photo_too_large", "foto troppo grande")


def round_photo(b64):
    """Data URL di un PNG rotondo dalla foto del profilo (JPEG/PNG in base64)."""
    import base64
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter, QPainterPath
    src = QImage.fromData(base64.b64decode(b64))
    if src.isNull():
        return ""
    side = min(src.width(), src.height())
    src = src.copy((src.width() - side) // 2, (src.height() - side) // 2, side, side)
    out = QImage(side, side, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addEllipse(0, 0, side, side)
    p.setClipPath(path)
    p.drawImage(0, 0, src)
    p.end()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    out.save(buf, "PNG")
    return "data:image/png;base64," + bytes(ba.toBase64().data()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--welcome", action="store_true")
    args, _ = ap.parse_known_args()
    if args.welcome and not welcome_needed():
        return 0
    if args.welcome:
        wait_for_desktop_welcome()

    from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from horizon_common import setup_qml_engine

    class Backend(QObject):
        changed = Signal()
        message = Signal(str)
        done = Signal(str)          # azione riuscita: il QML svuota i campi e cambia pagina
        codeSent = Signal()

        def __init__(self, welcome):
            super().__init__()
            self._welcome = welcome
            self._busy = ""
            self._stamp = hza.session_stamp()
            self._account, self._profile, self._error = {}, {}, ""
            self._mail = False
            self._round = ("", "")
            t = QTimer(self)
            t.timeout.connect(self._watch)
            t.start(2000)
            self.reload()

        # ---------- stato ----------

        def _watch(self):
            if hza.session_stamp() != self._stamp:
                self._stamp = hza.session_stamp()
                self.reload()

        @Slot()
        def reload(self):
            def work():
                if hza.logged_in():
                    try:
                        self._account = hza.account()
                        self._profile = hza.profile()
                        self._error = ""
                    except hza.AccountError as e:
                        self._error = e.message
                else:
                    self._account, self._profile, self._error = {}, {}, ""
                self.changed.emit()
            threading.Thread(target=work, daemon=True).start()

        @Property(bool, notify=changed)
        def logged(self):
            return hza.logged_in()

        @Property(bool, constant=True)
        def welcome(self):
            return self._welcome

        @Property(str, notify=changed)
        def email(self):
            return hza.session().get("email", "")

        @Property(str, notify=changed)
        def server(self):
            return hza.session().get("server", "")

        @Property(str, constant=True)
        def defaultServer(self):
            return hza.default_server()

        @Property(str, notify=changed)
        def name(self):
            return self._profile.get("name", "")

        @Property(str, notify=changed)
        def photo(self):
            """Foto già ritagliata a cerchio (PNG trasparente), pronta per il QML."""
            p = self._profile.get("photo", "")
            if not p:
                return ""
            if self._round[0] != p:
                self._round = (p, round_photo(p))
            return self._round[1]

        @Property("QVariant", notify=changed)
        def devices(self):
            return self._account.get("devices", [])

        @Property(bool, notify=changed)
        def mail(self):
            """Il server può mandare email (recupero della password e della Cassaforte)."""
            return bool(self._account.get("mail", self._mail))

        @Property(str, notify=changed)
        def error(self):
            return self._error

        @Property(bool, notify=changed)
        def sync(self):
            return bool(hza.settings().get("sync", True))

        @sync.setter
        def sync(self, on):
            hza.save_settings(sync=bool(on))
            self.changed.emit()

        @Property(str, notify=changed)
        def busy(self):
            return self._busy

        @Property(str, constant=True)
        def hostname(self):
            return hza.device_name()

        @Property(str, constant=True)
        def icon(self):
            for p in ("/usr/share/icons/hicolor/scalable/apps/horizon-account.svg",
                      os.path.join(HERE, "..", "icons", "horizon-account.svg")):
                if os.path.isfile(p):
                    return "file://" + os.path.abspath(p)
            return ""

        # ---------- azioni ----------

        def _do(self, label, fn, ok=""):
            if self._busy:
                return
            self._busy = label
            self.changed.emit()

            def work():
                try:
                    fn()
                    self.done.emit(ok)
                    if ok:
                        self.message.emit(ok)
                except hza.AccountError as e:
                    m = e.message
                    self.message.emit(m[:1].upper() + m[1:])
                finally:
                    self._busy = ""
                    self._stamp = hza.session_stamp()
                    self.reload()
            threading.Thread(target=work, daemon=True).start()

        @Slot(str, str, str, bool)
        def login(self, server, email, pw, register):
            def fn():
                if register:
                    hza.register(server, email, pw)
                hza.login(server, email, pw)
                hza.save_settings(welcomed=True, profile_dirty=True)
                self._wake_agent()
            self._do("Creo l'account" if register else "Accedo", fn,
                     "Account creato: benvenuto!" if register else "Accesso fatto")

        @Slot(str)
        def checkServer(self, server):
            def fn():
                h = hza.health(server)
                if h.get("app") != "horizon-account":
                    raise hza.AccountError("bad_server", "a questo indirizzo non c'è un server di Horizon Account")
                self._mail = bool(h.get("mail"))
            self._do("Controllo il server", fn, "")

        @Slot(str, str)
        def resetRequest(self, server, email):
            def fn():
                hza.reset_request(server, email)
                self.codeSent.emit()
            self._do("Mando il codice", fn, "Se l'account esiste, il codice è in arrivo: controlla la posta")

        @Slot(str, str, str, str, bool)
        def resetConfirm(self, server, email, code, pw, logout_all):
            self._do("Imposto la nuova password", lambda: hza.reset_confirm(server, email, code, pw, logout_all),
                     "Nuova password impostata: ora puoi accedere")

        @Slot()
        def logout(self):
            self._do("Esco", hza.logout, "Sei uscito da Horizon Account su questo PC")

        @Slot(str)
        def setName(self, name):
            def fn():
                self._profile = hza.set_profile(name=name)
                hza.save_settings(profile_dirty=True)
                self._wake_agent()
            self._do("Salvo il nome", fn, "Nome salvato")

        @Slot(str)
        def setPhoto(self, url):
            path = QUrl(url).toLocalFile() if url.startswith("file:") else url

            def fn():
                self._profile = hza.set_profile(photo=shrink_photo(path) if path else b"")
                hza.save_settings(profile_dirty=True)
                self._wake_agent()
            self._do("Salvo la foto", fn, "Foto salvata" if path else "Foto tolta")

        @Slot(str)
        def removeDevice(self, did):
            self._do("Tolgo il dispositivo", lambda: hza.remove_device(did), "Dispositivo tolto dall'account")

        @Slot(str, str)
        def changePassword(self, old, new):
            self._do("Cambio la password", lambda: hza.change_password(old, new), "Password cambiata")

        @Slot(str)
        def deleteAccount(self, pw):
            self._do("Elimino l'account", lambda: hza.delete_account(pw), "Account eliminato")

        @Slot()
        def later(self):
            hza.save_settings(welcomed=True)
            QGuiApplication.quit()

        @Slot(str)
        def launch(self, cmd):
            if shutil.which(cmd):
                subprocess.Popen([cmd], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def _wake_agent(self):
            hza.announce("_", None)    # tocca il file "wake": l'agente applica subito profilo e impostazioni

    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon Account")
    app.setDesktopFileName("org.horizon.account")
    app.setWindowIcon(QIcon.fromTheme("horizon-account"))
    qml = QQmlApplicationEngine()
    setup_qml_engine(qml)
    backend = Backend(args.welcome)
    qml.rootContext().setContextProperty("backend", backend)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
