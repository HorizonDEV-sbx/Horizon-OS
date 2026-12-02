#!/usr/bin/env python3
"""Horizon VR Station — la VR di Horizon OS con un Meta Quest.

Configurazione guidata (scheda video, Steam, SteamVR, componenti, app sul Quest), poi "Avvia VR":
SteamVR con il driver ALVR manda le immagini al visore (Wi-Fi o cavo) e nel visore si apre la
Home VR di Horizon (Godot, OpenXR): giochi VR del PC, app di Horizon e il desktop del PC (WayVR).
La logica sta in vr.py; qui ci sono solo l'interfaccia e i processi.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from horizon_common import setup_qml_engine  # noqa: E402
import vr  # noqa: E402

CONFIG = os.path.join(vr.DATA, "settings.json")
HOME_COPY = os.path.join(vr.DATA, "home")   # copia scrivibile del progetto Godot (serve la cartella .godot)


def load_settings():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(s):
    os.makedirs(vr.DATA, exist_ok=True)
    with open(CONFIG, "w") as f:
        json.dump(s, f)


def prepare_home():
    """Copia la Home in ~/.local/share/horizon-vr/home e la importa una volta per versione."""
    src_stamp = str(max(os.path.getmtime(os.path.join(r, f))
                        for r, _, fs in os.walk(vr.HOME_PROJECT) for f in fs))
    stamp = os.path.join(HOME_COPY, ".horizon-stamp")
    try:
        with open(stamp) as f:
            if f.read() == src_stamp:
                return
    except OSError:
        pass
    shutil.rmtree(HOME_COPY, ignore_errors=True)
    shutil.copytree(vr.HOME_PROJECT, HOME_COPY)
    subprocess.run([vr.godot_bin(), "--headless", "--path", HOME_COPY, "--import"],
                   capture_output=True, timeout=180)
    # senza la cache delle classi (HomeUI, Panel3D) gli script della Home non partono
    if not os.path.isfile(os.path.join(HOME_COPY, ".godot", "global_script_class_cache.cfg")):
        raise RuntimeError("preparazione della Home VR non riuscita (import di Godot)")
    with open(stamp, "w") as f:
        f.write(src_stamp)


class Backend(QObject):
    changed = Signal()
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._settings = load_settings()
        self._status = {}
        self._busy, self._progress = "", -1.0
        self._vr = "off"                       # off | starting | on
        self._clients = []
        self._home = None
        self._lock = threading.Lock()
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._tick)
        self._poll.start(3000)
        self.refresh()

    # --- proprietà ---
    @Property(str, constant=True)
    def icon(self):
        for p in ("/usr/share/icons/hicolor/scalable/apps/horizon-vr-station.svg",
                  os.path.join(HERE, "..", "icons", "horizon-vr-station.svg")):
            if os.path.isfile(p):
                return "file://" + os.path.abspath(p)
        return ""

    @Property(str, notify=changed)
    def status(self):
        return json.dumps(self._status)

    @Property(str, notify=changed)
    def busy(self):
        return self._busy

    @Property(float, notify=changed)
    def progress(self):
        return self._progress

    @Property(str, notify=changed)
    def vrState(self):
        return self._vr

    @Property(str, notify=changed)
    def clients(self):
        return json.dumps(self._clients)

    @Property(str, notify=changed)
    def mode(self):
        return self._settings.get("mode", "wifi")

    @mode.setter
    def mode(self, m):
        self._settings["mode"] = "usb" if m == "usb" else "wifi"
        save_settings(self._settings)
        self.changed.emit()

    # --- utilità ---
    def _run(self, label, fn):
        """Esegue fn in un thread, con l'app in stato "occupato"."""
        with self._lock:
            if self._busy:
                return
            self._busy, self._progress = label, -1.0
        self.changed.emit()

        def work():
            try:
                fn()
            except Exception as e:  # noqa: BLE001 — il messaggio va all'utente
                self.message.emit(f"{label}: {e}")
            finally:
                self._busy, self._progress = "", -1.0
                self._refresh_now()
        threading.Thread(target=work, daemon=True).start()

    def _refresh_now(self):
        try:
            self._status = vr.status()
        except Exception as e:  # noqa: BLE001
            self._status = {"error": str(e)}
        self.changed.emit()

    def _tick(self):
        if self._vr == "on":
            self._clients = vr.alvr_clients()
            if self._home is not None and self._home.poll() is not None and not vr.steamvr_running():
                self._vr, self._home = "off", None
            self.changed.emit()
        elif not self._busy:
            threading.Thread(target=self._refresh_now, daemon=True).start()

    # --- azioni ---
    @Slot()
    def refresh(self):
        threading.Thread(target=self._refresh_now, daemon=True).start()

    @Slot()
    def download(self):
        def fn():
            todo = vr.missing_components()
            for i, n in enumerate(todo):
                name = vr.components()[n]["name"]

                def prog(_n, done, total, i=i, name=name):
                    self._busy = f"Scarico {name} ({i + 1} di {len(todo)})"
                    self._progress = done / total if total else -1.0
                    self.changed.emit()
                vr.download(n, prog)
            self.message.emit("Componenti VR pronti")
        self._run("Download dei componenti", fn)

    @Slot()
    def installSteamVR(self):
        subprocess.Popen(["steam", "steam://install/" + vr.STEAMVR_APPID], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.message.emit("Steam chiede di installare SteamVR: conferma lì")

    @Slot()
    def openAppStore(self):
        subprocess.Popen(["horizon-appstore"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @Slot()
    def prepareQuest(self):
        def fn():
            q = vr.quest()
            if q["state"] != "ready":
                raise RuntimeError("collega il Quest con il cavo e consenti il debug USB nel visore")
            self._busy = "Installo l'app ALVR sul " + (q.get("model") or "Quest")
            self.changed.emit()
            vr.install_client(q["serial"])
            self.message.emit("App ALVR installata. Nel visore: Libreria → Origini sconosciute → ALVR")
        self._run("Preparazione del Quest", fn)

    @Slot()
    def start(self):
        if self._vr != "off":
            return

        def fn():
            self._vr = "starting"
            self.changed.emit()
            try:
                self._start()
            except Exception:
                self._vr = "off"
                raise
        self._run("Avvio della VR", fn)

    def _start(self):
        self._busy = "Preparo la Home VR"
        self.changed.emit()
        vr.write_library()
        prepare_home()
        if not vr.register_alvr_driver():
            raise RuntimeError("non riesco a registrare il driver ALVR in SteamVR")
        if not vr.steamvr_running():
            self._busy = "Avvio SteamVR"
            self.changed.emit()
            subprocess.Popen(["steam", "steam://rungameid/" + vr.STEAMVR_APPID], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._busy = "Aspetto ALVR (apri ALVR nel visore)"
        self.changed.emit()
        deadline = time.monotonic() + 120
        while not vr.alvr_ready():
            if time.monotonic() > deadline:
                raise RuntimeError("SteamVR non è partito con ALVR entro 2 minuti")
            time.sleep(2)
        # cavo: ALVR usa adb da solo e apre l'app sul visore; l'APK installato da qui è la versione "Github"
        vr.alvr_set("session_settings.connection.wired_client_type.variant", "Github")
        vr.alvr_set("session_settings.connection.wired_client_autolaunch", self.mode == "usb")
        self._busy = "Apro la Home VR"
        self.changed.emit()
        env = dict(os.environ)
        rt = vr.openxr_runtime_json()
        if rt:
            env["XR_RUNTIME_JSON"] = rt
        self._home = subprocess.Popen([vr.godot_bin(), "--path", HOME_COPY], env=env, start_new_session=True,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._vr = "on"
        self._clients = vr.alvr_clients()
        self.message.emit("VR avviata. Se il visore non si collega, accettalo qui sotto")

    @Slot(str)
    def trust(self, hostname):
        try:
            vr.alvr_trust(hostname)
            self.message.emit("Visore accettato: tra poco vedi la Home")
        except OSError as e:
            self.message.emit(f"ALVR non risponde: {e}")
        self._clients = vr.alvr_clients()
        self.changed.emit()

    @Slot()
    def stop(self):
        def fn():
            self._busy = "Spengo la VR"
            self.changed.emit()
            self._kill_home()
            subprocess.run(["pkill", "-f", "horizon-vr/components/wayvr"], capture_output=True)
            try:
                vr.alvr_request("ShutdownSteamvr")
            except OSError:
                pass
            for _ in range(15):
                if not vr.steamvr_running():
                    break
                time.sleep(1)
            self._vr, self._clients = "off", []
            self.message.emit("VR spenta")
        self._run("Spegnimento della VR", fn)

    def _kill_home(self):
        if self._home is not None and self._home.poll() is None:
            try:
                os.killpg(self._home.pid, signal.SIGTERM)
                self._home.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self._home.kill()
        self._home = None

    @Slot()
    def preview(self):
        """La Home VR in una finestra, senza visore (mouse: tasto destro per guardarsi intorno)."""
        def fn():
            vr.write_library()
            prepare_home()
            subprocess.Popen([vr.godot_bin(), "--path", HOME_COPY, "--", "--flat"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._run("Anteprima della Home", fn)

    def shutdown(self):
        self._kill_home()


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon VR Station")
    app.setDesktopFileName("org.horizon.vrstation")
    app.setWindowIcon(QIcon.fromTheme("horizon-vr-station"))
    qml = QQmlApplicationEngine()
    setup_qml_engine(qml)
    backend = Backend()
    app.aboutToQuit.connect(backend.shutdown)
    qml.rootContext().setContextProperty("backend", backend)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
