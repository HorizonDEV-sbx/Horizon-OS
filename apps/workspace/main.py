#!/usr/bin/env python3
"""Horizon Workspace — comanda il PC da iPhone e Apple Watch.

Questa è l'app del PC: abbina i dispositivi, sceglie quali azioni, app e giochi pubblicare, modifica i
profili widget e collega Horizon Account. Il lavoro vero lo fa l'agente (agent.py, servizio utente
horizon-workspace-agent), con cui l'app parla su 127.0.0.1 con il gettone di ~/.config/horizon-workspace.
"""
import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from horizon_common import setup_qml_engine  # noqa: E402
import agent as agentmod  # noqa: E402

PORT = int(os.environ.get("HORIZON_WORKSPACE_PORT", agentmod.HTTP_PORT))
SERVICE = "horizon-workspace-agent.service"


class Backend(QObject):
    changed = Signal()
    availableChanged = Signal()
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._state = {}
        self._available = {"builtin": [], "apps": [], "games": []}
        self._online = False
        self._busy = False
        t = QTimer(self)
        t.timeout.connect(self.refresh)
        t.start(1500)       # codice che scade, richieste di abbinamento, stato dell'account
        self.refresh()
        self.loadAvailable()

    # ---------- chiamate all'agente ----------

    def _call(self, method, path, body=None):
        try:
            with open(agentmod.ADMIN_TOKEN) as f:
                token = f.read().strip()
        except OSError:
            raise ConnectionError("servizio non avviato")
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header("X-HW-Admin", token)
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("message", "")
            except ValueError:
                msg = ""
            raise RuntimeError(msg or f"errore {e.code}")
        except (urllib.error.URLError, OSError):
            raise ConnectionError("servizio non avviato")

    def _async(self, method, path, body=None, ok=None, then=None):
        def work():
            try:
                r = self._call(method, path, body)
                if then:
                    then(r)
                if ok:
                    self.message.emit(ok)
            except (RuntimeError, ConnectionError) as e:
                s = str(e)
                self.message.emit(s[:1].upper() + s[1:])
            self.refresh()
        threading.Thread(target=work, daemon=True).start()

    @Slot()
    def refresh(self):
        def work():
            try:
                st, online = self._call("GET", "/local/state"), True
            except (RuntimeError, ConnectionError):
                st, online = {}, False
            if st != self._state or online != self._online:
                self._state, self._online = st, online
                self.changed.emit()
        if not self._busy:
            self._busy = True
            threading.Thread(target=lambda: (work(), setattr(self, "_busy", False)), daemon=True).start()

    @Slot()
    def loadAvailable(self):
        def work():
            try:
                self._available = self._call("GET", "/local/available")
                self.availableChanged.emit()
            except (RuntimeError, ConnectionError):
                pass
        threading.Thread(target=work, daemon=True).start()

    # ---------- proprietà per il QML ----------

    @Property(bool, notify=changed)
    def online(self):
        return self._online

    @Property("QVariant", notify=changed)
    def state(self):
        return self._state

    @Property("QVariant", notify=availableChanged)
    def available(self):
        return self._available

    @Property(str, constant=True)
    def icon(self):
        for p in ("/usr/share/icons/hicolor/scalable/apps/horizon-workspace.svg",
                  os.path.join(HERE, "..", "icons", "horizon-workspace.svg")):
            if os.path.isfile(p):
                return "file://" + os.path.abspath(p)
        return ""

    # ---------- azioni dell'interfaccia ----------

    @Slot()
    def startService(self):
        def work():
            subprocess.run(["systemctl", "--user", "enable", "--now", SERVICE], capture_output=True, timeout=20)
            self.refresh()
            self.loadAvailable()
        threading.Thread(target=work, daemon=True).start()

    @Slot()
    def startPairing(self):
        self._async("POST", "/local/pairing/start", {})

    @Slot()
    def cancelPairing(self):
        self._async("POST", "/local/pairing/cancel", {})

    @Slot(str, bool)
    def decidePairing(self, rid, allow):
        self._async("POST", "/local/pairing/decide", {"id": rid, "allow": allow},
                    ok="Dispositivo abbinato" if allow else "Abbinamento rifiutato")

    @Slot(str)
    def revoke(self, did):
        self._async("POST", "/local/devices/revoke", {"id": did}, ok="Dispositivo rimosso")

    @Slot(str, bool)
    def setPublished(self, aid, on):
        ids = list(self._state.get("published", []))
        if on and aid not in ids:
            ids.append(aid)
        elif not on and aid in ids:
            ids.remove(aid)
        self._state["published"] = ids       # risposta immediata nell'interfaccia
        self.changed.emit()
        self._async("PUT", "/local/config", {"published": ids})

    @Slot(str)
    def rename(self, name):
        self._async("PUT", "/local/config", {"name": name}, ok="Nome cambiato")

    @Slot(str)
    def setActive(self, pid):
        self._async("PUT", "/local/config", {"active_profile": pid})

    @Slot("QVariant")
    def saveProfiles(self, profiles):
        # dal QML arrivano QJSValue/QVariantList: li normalizziamo in JSON puro
        clean = json.loads(json.dumps(profiles if isinstance(profiles, list) else profiles.toVariant()))
        self._async("PUT", "/local/config", {"profiles": clean}, ok="Profili salvati")

    @Slot(str, str, str, bool)
    def login(self, server, email, password, register):
        self._async("POST", "/local/account/login", {"server": server, "email": email, "password": password,
                                                    "register": register}, ok="Collegato a Horizon Account")

    @Slot()
    def logout(self):
        self._async("POST", "/local/account/logout", {}, ok="Uscito da Horizon Account")

    @Slot()
    def openAccount(self):
        """Horizon Account di sistema (Impostazioni → Horizon Account)."""
        subprocess.Popen(["horizon-account"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot(str, bool)
    def decideAccount(self, did, allow):
        self._async("POST", "/local/account/decide", {"id": did, "allow": allow},
                    ok="Dispositivo consentito" if allow else "Dispositivo rifiutato")


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon Workspace")
    app.setDesktopFileName("org.horizon.workspace")
    app.setWindowIcon(QIcon.fromTheme("horizon-workspace"))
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
