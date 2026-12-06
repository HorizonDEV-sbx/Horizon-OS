#!/usr/bin/env python3
"""Horizon Kinect — il tablet come secondo schermo del PC.

Crea uno schermo virtuale in Plasma (krfb-virtualmonitor, KDE) e lo trasmette in rete locale con il
protocollo VNC, protetto da un codice di 6 cifre. L'app Horizon Kinect del tablet trova il PC da sola:
ogni 2 secondi il PC annuncia sulla porta UDP 47800 nome, porta e risoluzione, e risponde alle
richieste "HZK?" del tablet (utile quando il broadcast non passa, es. reti ospiti).

Con Horizon Account (0.3.2) gli altri PC dell'account trovano questo schermo anche quando il broadcast
non passa: l'app lo annuncia tramite horizon-account-agent (indirizzo e porta, mai il codice).

Dalla 0.3.0 anche tra PC: "Guarda un PC" trova gli altri PC Horizon con Kinect acceso e ne mostra lo
schermo in una finestra (viewer.py, rfb.py). Con "Duplica lo schermo" lo schermo virtuale ripete quello
principale (kscreen-doctor), così l'altro PC vede esattamente questo schermo.
"""
import json
import subprocess
import os
import secrets
import shutil
import socket
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))

from PySide6.QtCore import Property, QObject, QProcess, QProcessEnvironment, QTimer, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType  # noqa: E402

from horizon_common import setup_qml_engine  # noqa: E402
import hzaccount as hza  # noqa: E402
import viewer  # noqa: E402

DISCOVERY_PORT = 47800
VNC_PORT = 5900
IDLE_STOP = 600            # secondi senza dispositivi collegati prima di spegnere lo schermo virtuale
MONITOR = "krfb-virtualmonitor"
FAST = "/usr/lib/horizon/lib/kinect-fast.so"     # toglie le attese di krfb (apps/kinect/fast/kinect-fast.c)
RESOLUTIONS = [
    {"label": "Lenovo Tab M10 FHD Plus (1920 × 1200)", "w": 1920, "h": 1200},
    {"label": "Tablet HD (1280 × 800)", "w": 1280, "h": 800},
    {"label": "Tablet 2K (2560 × 1600)", "w": 2560, "h": 1600},
    {"label": "Full HD (1920 × 1080)", "w": 1920, "h": 1080},
    {"label": "Telefono (2400 × 1080)", "w": 2400, "h": 1080},
    {"label": "Telefono compatto (1600 × 720)", "w": 1600, "h": 720},
]


def local_addresses():
    """Indirizzi IPv4 del PC nella rete locale (senza loopback)."""
    out = []
    try:
        for line in os.popen("ip -4 -o addr show scope global 2>/dev/null"):
            parts = line.split()
            if "inet" in parts:
                out.append(parts[parts.index("inet") + 1].split("/")[0])
    except OSError:
        pass
    if not out:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))
            out.append(s.getsockname()[0])
            s.close()
        except OSError:
            pass
    return out


def screen_outputs():
    """Schermi di Plasma (kscreen-doctor -j): lista di dict con name, enabled, priority."""
    try:
        out = subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True, timeout=10).stdout
        return json.loads(out).get("outputs", [])
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


class Announcer(threading.Thread):
    """Annuncia il PC al tablet: broadcast periodico + risposta alle domande "HZK?"."""

    def __init__(self, info):
        super().__init__(daemon=True)
        self.info, self.stop = info, threading.Event()

    def run(self):
        msg = json.dumps(self.info).encode()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", DISCOVERY_PORT))
            sock.settimeout(2.0)
        except OSError:
            return
        last = 0.0
        while not self.stop.is_set():
            if time.monotonic() - last >= 2:
                try:
                    sock.sendto(msg, ("255.255.255.255", DISCOVERY_PORT))
                except OSError:
                    pass
                last = time.monotonic()
            try:
                data, addr = sock.recvfrom(512)
                if data.startswith(b"HZK?"):
                    sock.sendto(msg, addr)
            except (socket.timeout, OSError):
                pass
        sock.close()


class Backend(QObject):
    changed = Signal()
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._proc, self._ann = None, None
        self._code, self._state, self._log = "", "off", ""
        self._res = 0
        self._clients = 0
        self._mirror = False
        self._before = set()

    # --- proprietà ---
    @Property(bool, constant=True)
    def available(self):
        return shutil.which(MONITOR) is not None

    @Property(bool, constant=True)
    def wayland(self):
        return bool(os.environ.get("WAYLAND_DISPLAY"))

    @Property(str, constant=True)
    def resolutions(self):
        return json.dumps(RESOLUTIONS)

    @Property(int, notify=changed)
    def resolution(self):
        return self._res

    @resolution.setter
    def resolution(self, i):
        self._res = max(0, min(int(i), len(RESOLUTIONS) - 1))
        self.changed.emit()

    @Property(bool, notify=changed)
    def mirror(self):
        return self._mirror

    @mirror.setter
    def mirror(self, on):
        self._mirror = bool(on)
        self.changed.emit()
        if self._state == "on":
            self._applyMirror()

    @Property(str, notify=changed)
    def state(self):          # off | starting | on
        return self._state

    @Property(str, notify=changed)
    def code(self):
        return self._code

    @Property(str, notify=changed)
    def addresses(self):
        return json.dumps(local_addresses())

    @Property(str, constant=True)
    def hostname(self):
        return socket.gethostname()

    @Property(int, notify=changed)
    def clients(self):
        return self._clients

    # --- azioni ---
    @Slot()
    def start(self):
        if self._proc is not None:
            return
        r = RESOLUTIONS[self._res]
        # 8 cifre (il massimo della password VNC): 100 milioni di combinazioni, generate con secrets
        self._code = f"{secrets.randbelow(10 ** 8):08d}"
        self._idle = time.monotonic()
        self._state, self._clients = "starting", 0
        self.changed.emit()
        self._before = {o.get("name") for o in screen_outputs()}
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._output)
        self._proc.finished.connect(self._finished)
        if os.path.exists(FAST):
            env = QProcessEnvironment.systemEnvironment()
            env.insert("LD_PRELOAD", FAST)
            self._proc.setProcessEnvironment(env)
        self._proc.start(MONITOR, ["--name", "Horizon Kinect", "--resolution", f"{r['w']}x{r['h']}",
                                   "--password", self._code, "--port", str(VNC_PORT)])
        self._ann = Announcer({"app": "horizon-kinect", "v": 1, "name": socket.gethostname(),
                               "port": VNC_PORT, "w": r["w"], "h": r["h"]})
        self._ann.start()
        # Horizon Account: gli altri PC dell'account trovano questo schermo anche senza broadcast
        # (solo indirizzo e porta: il codice di 8 cifre resta da leggere su questo PC)
        hza.announce("kinect", {"name": socket.gethostname(), "port": VNC_PORT, "addresses": local_addresses(),
                                "w": r["w"], "h": r["h"]})
        QTimer.singleShot(1500, self._started)
        # Sicurezza: senza nessun dispositivo collegato lo schermo virtuale si spegne dopo 10 minuti
        self._watch = QTimer(self)
        self._watch.timeout.connect(self._idleCheck)
        self._watch.start(15000)

    def _idleCheck(self):
        if self._proc is None:
            self._watch.stop()
        elif self._clients > 0:
            self._idle = time.monotonic()
        elif time.monotonic() - self._idle > IDLE_STOP:
            self.message.emit("Nessun dispositivo collegato da 10 minuti: schermo virtuale spento")
            self.stop()

    def _started(self):
        if self._proc is not None and self._proc.state() == QProcess.Running:
            self._state = "on"
            self.changed.emit()
            if self._mirror:
                QTimer.singleShot(1000, self._applyMirror)

    def _applyMirror(self, tries=4):
        """Lo schermo virtuale ripete lo schermo principale (o torna a estenderlo)."""
        outs = screen_outputs()
        virt = [o for o in outs if o.get("name") not in self._before]
        if not virt:
            if tries > 0 and self._state == "on":
                QTimer.singleShot(1500, lambda: self._applyMirror(tries - 1))
            elif self._mirror:
                self.message.emit("Per duplicare: Impostazioni di sistema → Schermi → Horizon Kinect → Replica di")
            return
        main = [o for o in outs if o.get("enabled") and o not in virt]
        main.sort(key=lambda o: o.get("priority") or 99)
        target = main[0]["name"] if (self._mirror and main) else "none"
        p = subprocess.run(["kscreen-doctor", f"output.{virt[0]['name']}.mirror.{target}"],
                           capture_output=True, text=True, timeout=15)
        if p.returncode != 0 and self._mirror:
            self.message.emit("Per duplicare: Impostazioni di sistema → Schermi → Horizon Kinect → Replica di")

    @Slot()
    def stop(self):
        if self._proc is not None:
            self._proc.terminate()
            if not self._proc.waitForFinished(3000):
                self._proc.kill()

    def _output(self):
        text = bytes(self._proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._log = (self._log + text)[-4000:]
        low = text.lower()
        if "connect" in low and "disconnect" not in low:
            self._clients += 1
            self.changed.emit()
        elif "disconnect" in low and self._clients > 0:
            self._clients -= 1
            self.changed.emit()

    def _finished(self, code, _status):
        failed = self._state == "starting" or (code != 0 and self._state != "off")
        if self._ann:
            self._ann.stop.set()
        hza.announce("kinect", None)
        self._proc, self._ann = None, None
        self._state, self._code, self._clients = "off", "", 0
        self.changed.emit()
        if failed and code != 0:
            last = [ln for ln in self._log.strip().splitlines() if ln.strip()][-1:] or [f"codice {code}"]
            self.message.emit("Lo schermo virtuale non è partito: " + last[0])

    def shutdown(self):
        self.stop()


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Horizon Kinect")
    app.setDesktopFileName("org.horizon.kinect")
    app.setWindowIcon(QIcon.fromTheme("horizon-kinect"))
    qml = QQmlApplicationEngine()
    setup_qml_engine(qml)
    qmlRegisterType(viewer.RfbView, "org.horizon.kinect", 1, 0, "RfbView")
    backend = Backend()
    finder = viewer.Finder({socket.gethostname()})
    app.aboutToQuit.connect(backend.shutdown)
    app.aboutToQuit.connect(finder.stop)
    qml.rootContext().setContextProperty("backend", backend)
    qml.rootContext().setContextProperty("finder", finder)
    qml.load(os.path.join(HERE, "qml", "Main.qml"))
    if not qml.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
