"""Horizon Kinect, modalità "Guarda un PC": trova gli altri PC Horizon con Kinect acceso e ne mostra lo schermo.

- Finder: chiede "HZK?" in broadcast sulla porta UDP 47800 (la stessa del tablet); i PC con Kinect acceso
  rispondono con nome, porta e risoluzione. Con Horizon Account (0.3.2) chiede anche, direttamente, ai PC
  dell'account che hanno Kinect acceso (utile quando il broadcast non passa, es. reti diverse o Wi-Fi ospiti).
- RfbView: elemento QML che disegna lo schermo remoto (rfb.py) e manda mouse e tastiera all'altro PC.
"""
import json
import os
import socket
import sys
import threading
import time

from PySide6.QtCore import Property, QObject, QPointF, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQuick import QQuickPaintedItem

import rfb

sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common", "python"))
import hzaccount as hza  # noqa: E402

DISCOVERY_PORT = 47800
ACCOUNT_EVERY = 10          # secondi tra una domanda e l'altra al server dell'account


# ---------------------------------------------------------------- ricerca dei PC
class Finder(QObject):
    changed = Signal()

    def __init__(self, own_names=()):
        super().__init__()
        self._pcs = {}            # host -> info
        self._own = set(own_names)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._sock = None
        self._running = False
        self._acct_hosts = set()  # indirizzi dei PC dell'account con Kinect acceso

    @Property(str, notify=changed)
    def pcs(self):
        with self._lock:
            now = time.monotonic()
            items = [dict(v, host=k) for k, v in self._pcs.items() if now - v["seen"] < 8]
        items.sort(key=lambda p: p["name"].lower())
        for p in items:
            p.pop("seen", None)
        return json.dumps(items)

    @Slot()
    def start(self):
        if self._running:
            return
        self._running = True
        self._stop.clear()
        threading.Thread(target=self._run, daemon=True).start()

    @Slot()
    def stop(self):
        self._stop.set()
        self._running = False

    @Slot(str)
    def ask(self, host):
        """Domanda diretta a un indirizzo scritto a mano (quando il broadcast non passa)."""
        if self._sock is not None and host.strip():
            try:
                self._sock.sendto(b"HZK?", (host.strip(), DISCOVERY_PORT))
            except OSError:
                pass

    def _run(self):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind(("", 0))
            sock.settimeout(0.5)
        except OSError:
            self._running = False
            return
        self._sock = sock
        last = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if now - last >= 2:
                try:
                    sock.sendto(b"HZK?", ("255.255.255.255", DISCOVERY_PORT))
                except OSError:
                    pass
                last = now
                self.changed.emit()       # toglie i PC che non rispondono più
            if now - getattr(self, "_acct_last", 0) >= ACCOUNT_EVERY and hza.logged_in():
                self._acct_last = now
                threading.Thread(target=self._ask_account, args=(sock,), daemon=True).start()
            try:
                data, addr = sock.recvfrom(1024)
                info = json.loads(data.decode("utf-8", "replace"))
            except (socket.timeout, OSError, ValueError):
                continue
            if not isinstance(info, dict) or info.get("app") != "horizon-kinect":
                continue
            if info.get("name") in self._own:
                continue                   # questo PC
            with self._lock:
                isnew = addr[0] not in self._pcs
                self._pcs[addr[0]] = {"name": str(info.get("name") or addr[0]), "port": int(info.get("port") or 5900),
                                      "w": int(info.get("w") or 0), "h": int(info.get("h") or 0),
                                      "account": addr[0] in self._acct_hosts, "seen": time.monotonic()}
            if isnew:
                self.changed.emit()
        self._sock = None
        sock.close()

    def _ask_account(self, sock):
        """PC dell'account con Kinect acceso (da horizon-account-agent): domanda diretta ai loro indirizzi."""
        try:
            devices = hza.presence()
        except hza.AccountError:
            return
        hosts = set()
        for d in devices:
            k = (d.get("services") or {}).get("kinect")
            if d.get("this") or not d.get("online") or not isinstance(k, dict):
                continue
            for a in k.get("addresses") or []:
                hosts.add(str(a))
        self._acct_hosts = hosts
        for h in hosts:
            try:
                sock.sendto(b"HZK?", (h, DISCOVERY_PORT))
            except OSError:
                pass


# ---------------------------------------------------------------- tastiera: Qt → keysym X11
_KEYS = {
    Qt.Key_Backspace: 0xff08, Qt.Key_Tab: 0xff09, Qt.Key_Backtab: 0xff09, Qt.Key_Return: 0xff0d,
    Qt.Key_Enter: 0xff8d, Qt.Key_Escape: 0xff1b, Qt.Key_Insert: 0xff63, Qt.Key_Delete: 0xffff,
    Qt.Key_Pause: 0xff13, Qt.Key_Print: 0xff61, Qt.Key_Home: 0xff50, Qt.Key_End: 0xff57,
    Qt.Key_Left: 0xff51, Qt.Key_Up: 0xff52, Qt.Key_Right: 0xff53, Qt.Key_Down: 0xff54,
    Qt.Key_PageUp: 0xff55, Qt.Key_PageDown: 0xff56, Qt.Key_Shift: 0xffe1, Qt.Key_Control: 0xffe3,
    Qt.Key_Meta: 0xffeb, Qt.Key_Alt: 0xffe9, Qt.Key_AltGr: 0xfe03, Qt.Key_CapsLock: 0xffe5,
    Qt.Key_NumLock: 0xff7f, Qt.Key_ScrollLock: 0xff14, Qt.Key_Menu: 0xff67, Qt.Key_Super_L: 0xffeb,
    Qt.Key_Super_R: 0xffec, Qt.Key_Space: 0x20,
}
for _i in range(1, 25):
    _KEYS[getattr(Qt, f"Key_F{_i}")] = 0xffbe + _i - 1


def keysym(event):
    k = event.key()
    if k in _KEYS:
        return _KEYS[k]
    text = event.text()
    if len(text) == 1 and ord(text) >= 0x20 and ord(text) != 0x7f:
        c = ord(text)
        return c if c < 0x100 else 0x01000000 + c
    # con Ctrl il testo è un carattere di controllo: si usa il tasto (lettera minuscola)
    if 0x20 <= k <= 0x7e:
        return ord(chr(k).lower())
    return 0


# ---------------------------------------------------------------- vista dello schermo remoto
def decode_jpeg(data):
    img = QImage.fromData(data, "JPG")
    if img.isNull():
        raise ConnectionError("immagine JPEG non valida")
    if img.format() != QImage.Format_RGB32:
        img = img.convertToFormat(QImage.Format_RGB32)
    return bytes(img.constBits()), img.bytesPerLine(), img.width(), img.height()   # copia: img muore qui


class RfbView(QQuickPaintedItem):
    linkChanged = Signal()
    failed = Signal(str)
    _sigUpdate = Signal()
    _sigState = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rfb = None
        self._state, self._title = "off", ""      # off | connecting | on
        self._dirty = False
        self._buttons = 0
        self._pressed = {}
        self.setAcceptedMouseButtons(Qt.AllButtons)
        self.setAcceptHoverEvents(True)
        self.setFlag(QQuickPaintedItem.ItemAcceptsInputMethod, False)
        self.setFlag(QQuickPaintedItem.ItemIsFocusScope, True)
        self.setActiveFocusOnTab(True)
        self.setFillColor(QColor("#000000"))
        self.setOpaquePainting(True)
        self._sigUpdate.connect(self._mark, Qt.QueuedConnection)
        self._sigState.connect(self._setState, Qt.QueuedConnection)
        self._timer = QTimer(self)               # al massimo ~60 disegni al secondo
        self._timer.timeout.connect(self._flush)
        self._timer.start(16)

    # --- proprietà per il QML ---
    @Property(str, notify=linkChanged)
    def link(self):
        return self._state

    @Property(str, notify=linkChanged)
    def title(self):
        return self._title

    @Property(int, notify=linkChanged)
    def remoteWidth(self):
        return self._rfb.width if self._rfb else 0

    @Property(int, notify=linkChanged)
    def remoteHeight(self):
        return self._rfb.height if self._rfb else 0

    # --- collegamento ---
    @Slot(str, int, str)
    def connectTo(self, host, port, code):
        self.disconnect()
        self._setState("connecting", host)
        r = rfb.Rfb(decode_jpeg)
        self._rfb = r

        def work():
            try:
                r.connect(host, port, code.replace(" ", ""))
                if r.closed:
                    return
                self._sigState.emit("on", r.name or host)
                r.loop(lambda *_: self._sigUpdate.emit(), lambda *_: self._sigState.emit("on", r.name or host))
            except rfb.AuthError:
                if not r.closed:
                    self._sigState.emit("error", "Codice errato: controlla le 8 cifre sull'altro PC")
            except (OSError, ConnectionError, ValueError) as e:
                if not r.closed:
                    msg = "L'altro PC non risponde" if isinstance(e, (socket.timeout, ConnectionRefusedError)) else str(e)
                    self._sigState.emit("error", msg)
        threading.Thread(target=work, daemon=True).start()

    @Slot()
    def disconnect(self):
        if self._rfb is not None:
            self._rfb.close()
            self._rfb = None
        if self._state != "off":
            self._setState("off", "")

    def _setState(self, state, text):
        if state == "error":
            if self._rfb is not None:
                self._rfb.close()
                self._rfb = None
            self._state, self._title = "off", ""
            self.linkChanged.emit()
            self.failed.emit(text)
            self.update()
            return
        self._state, self._title = state, text
        self.linkChanged.emit()
        self.update()

    def _mark(self):
        self._dirty = True

    def _flush(self):
        if self._dirty:
            self._dirty = False
            self.update()
        if self._rfb is not None:
            try:
                self._rfb.tick()
            except OSError:
                pass                         # collegamento chiuso: se ne accorge il thread di rete

    # --- disegno ---
    def _area(self):
        r = self._rfb
        if not r or not r.width or not r.height:
            return None
        s = min(self.width() / r.width, self.height() / r.height)
        w, h = r.width * s, r.height * s
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), s

    def paint(self, painter: QPainter):
        a = self._area()
        if a is None or self._state != "on":
            return
        rect, _ = a
        r = self._rfb
        with r.lock:
            data = bytes(r.fb)       # QImage non copia i byte: data deve restare viva finché si disegna
            w, h = r.width, r.height
        img = QImage(data, w, h, w * 4, QImage.Format_RGB32)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, rect.width() < w)
        painter.drawImage(rect, img)

    # --- input ---
    def _pos(self, p: QPointF):
        a = self._area()
        if a is None:
            return None
        rect, s = a
        return (p.x() - rect.x()) / s, (p.y() - rect.y()) / s

    def _send_pointer(self, p, buttons):
        if self._state != "on" or self._rfb is None:
            return
        pos = self._pos(p)
        if pos is None:
            return
        try:
            self._rfb.pointer(buttons, *pos)
        except OSError:
            pass

    @staticmethod
    def _mask(buttons):
        m = 0
        if buttons & Qt.LeftButton:
            m |= 1
        if buttons & Qt.MiddleButton:
            m |= 2
        if buttons & Qt.RightButton:
            m |= 4
        return m

    def mousePressEvent(self, e):
        self.forceActiveFocus()
        self._buttons = self._mask(e.buttons())
        self._send_pointer(e.position(), self._buttons)
        e.accept()

    def mouseReleaseEvent(self, e):
        self._buttons = self._mask(e.buttons())
        self._send_pointer(e.position(), self._buttons)
        e.accept()

    def mouseMoveEvent(self, e):
        self._send_pointer(e.position(), self._mask(e.buttons()))

    def hoverMoveEvent(self, e):
        self._send_pointer(e.position(), self._buttons)

    def wheelEvent(self, e):
        d = e.angleDelta()
        steps = []
        if d.y():
            steps += [8 if d.y() > 0 else 16] * max(1, abs(d.y()) // 120)
        if d.x():
            steps += [32 if d.x() > 0 else 64] * max(1, abs(d.x()) // 120)
        for b in steps:
            self._send_pointer(e.position(), self._buttons | b)
            self._send_pointer(e.position(), self._buttons)
        e.accept()

    def keyPressEvent(self, e):
        if self._state != "on" or self._rfb is None:
            return
        ks = self._pressed.get(e.key()) if e.isAutoRepeat() else keysym(e)
        if ks:
            self._pressed[e.key()] = ks
            try:
                self._rfb.key(ks, True)
            except OSError:
                pass
        e.accept()

    def keyReleaseEvent(self, e):
        if e.isAutoRepeat() or self._rfb is None:
            e.accept()
            return
        ks = self._pressed.pop(e.key(), 0) or keysym(e)
        if ks:
            try:
                self._rfb.key(ks, False)
            except OSError:
                pass
        e.accept()

    def focusOutEvent(self, e):
        # rilascia i tasti ancora premuti (es. Alt+Tab verso un'altra finestra)
        if self._rfb is not None:
            for ks in self._pressed.values():
                try:
                    self._rfb.key(ks, False)
                except OSError:
                    pass
        self._pressed.clear()
        super().focusOutEvent(e)
