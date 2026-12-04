"""Client RFB (VNC) minimo per guardare lo schermo di un altro PC Horizon (Horizon Kinect → "Guarda un PC").

Stesso protocollo delle app Horizon Kinect per Android, Mac e Windows (Rfb.java), ma con le codifiche
Zlib, CopyRect e Raw: in Python i pixel si copiano a righe intere, senza cicli pixel per pixel.
Formato dei pixel: 32 bit little endian BGRX, cioè QImage.Format_RGB32.
"""
import socket
import struct
import threading
import zlib

# ---------------------------------------------------------------- DES (solo per l'autenticazione VNC)
_IP = [58, 50, 42, 34, 26, 18, 10, 2, 60, 52, 44, 36, 28, 20, 12, 4, 62, 54, 46, 38, 30, 22, 14, 6,
       64, 56, 48, 40, 32, 24, 16, 8, 57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3,
       61, 53, 45, 37, 29, 21, 13, 5, 63, 55, 47, 39, 31, 23, 15, 7]
_FP = [40, 8, 48, 16, 56, 24, 64, 32, 39, 7, 47, 15, 55, 23, 63, 31, 38, 6, 46, 14, 54, 22, 62, 30,
       37, 5, 45, 13, 53, 21, 61, 29, 36, 4, 44, 12, 52, 20, 60, 28, 35, 3, 43, 11, 51, 19, 59, 27,
       34, 2, 42, 10, 50, 18, 58, 26, 33, 1, 41, 9, 49, 17, 57, 25]
_E = [32, 1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9, 8, 9, 10, 11, 12, 13, 12, 13, 14, 15, 16, 17,
      16, 17, 18, 19, 20, 21, 20, 21, 22, 23, 24, 25, 24, 25, 26, 27, 28, 29, 28, 29, 30, 31, 32, 1]
_P = [16, 7, 20, 21, 29, 12, 28, 17, 1, 15, 23, 26, 5, 18, 31, 10, 2, 8, 24, 14, 32, 27, 3, 9, 19, 13, 30, 6, 22, 11, 4, 25]
_PC1 = [57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2, 59, 51, 43, 35, 27, 19, 11, 3, 60, 52, 44, 36,
        63, 55, 47, 39, 31, 23, 15, 7, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37, 29, 21, 13, 5, 28, 20, 12, 4]
_PC2 = [14, 17, 11, 24, 1, 5, 3, 28, 15, 6, 21, 10, 23, 19, 12, 4, 26, 8, 16, 7, 27, 20, 13, 2,
        41, 52, 31, 37, 47, 55, 30, 40, 51, 45, 33, 48, 44, 49, 39, 56, 34, 53, 46, 42, 50, 36, 29, 32]
_SHIFTS = [1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1]
_S = [
    [14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7, 0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8, 4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0, 15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14, 10, 0, 6, 13],
    [15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10, 3, 13, 4, 7, 15, 2, 8, 14, 12, 0, 1, 10, 6, 9, 11, 5, 0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15, 13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0, 5, 14, 9],
    [10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8, 13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1, 13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7, 1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3, 11, 5, 2, 12],
    [7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15, 13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9, 10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4, 3, 15, 0, 6, 10, 1, 13, 8, 9, 4, 5, 11, 12, 7, 2, 14],
    [2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9, 14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6, 4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14, 11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4, 5, 3],
    [12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11, 10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8, 9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6, 4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0, 8, 13],
    [4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1, 13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6, 1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2, 6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14, 2, 3, 12],
    [13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7, 1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2, 7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8, 2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5, 6, 11]]


def _perm(v, table, bits):
    out = 0
    for t in table:
        out = (out << 1) | ((v >> (bits - t)) & 1)
    return out


def des_encrypt(key, block):
    k = _perm(int.from_bytes(key, "big"), _PC1, 64)
    c, d = (k >> 28) & 0xFFFFFFF, k & 0xFFFFFFF
    subs = []
    for sh in _SHIFTS:
        for _ in range(sh):
            c = ((c << 1) | (c >> 27)) & 0xFFFFFFF
            d = ((d << 1) | (d >> 27)) & 0xFFFFFFF
        subs.append(_perm((c << 28) | d, _PC2, 56))
    b = _perm(int.from_bytes(block, "big"), _IP, 64)
    left, right = b >> 32, b & 0xFFFFFFFF
    for sk in subs:
        x = _perm(right, _E, 32) ^ sk
        f = 0
        for s in range(8):
            six = (x >> (42 - 6 * s)) & 0x3F
            f = (f << 4) | _S[s][(((six & 0x20) >> 4) | (six & 1)) * 16 + ((six >> 1) & 0xF)]
        left, right = right, left ^ _perm(f, _P, 32)
    return _perm((right << 32) | left, _FP, 64).to_bytes(8, "big")


def vnc_response(password, challenge):
    """Chiave = password (8 byte) con i bit di ogni byte invertiti, come vuole VNC."""
    pw = password.encode("latin-1", "replace")[:8].ljust(8, b"\0")
    key = bytes(int(f"{b:08b}"[::-1], 2) for b in pw)
    return des_encrypt(key, challenge[:8]) + des_encrypt(key, challenge[8:16])


# ---------------------------------------------------------------- client
class AuthError(Exception):
    pass


class Rfb:
    """connect() poi loop(on_update) in un thread. fb è un bytearray BGRX di width*height*4 byte."""

    def __init__(self):
        self.sock = None
        self.width = self.height = 0
        self.name = ""
        self.fb = bytearray()
        self.lock = threading.Lock()       # fb e dimensioni (il disegno legge, il thread scrive)
        self._send = threading.Lock()
        self._z = zlib.decompressobj()
        self.closed = False

    # --- lettura ---
    def _read(self, n):
        buf = bytearray()
        while len(buf) < n:
            chunk = self.sock.recv(min(n - len(buf), 1 << 20))
            if not chunk:
                raise ConnectionError("connessione chiusa dall'altro PC")
            buf += chunk
        return bytes(buf)

    def _u8(self):
        return self._read(1)[0]

    def _u16(self):
        return struct.unpack(">H", self._read(2))[0]

    def _u32(self):
        return struct.unpack(">I", self._read(4))[0]

    def _reason(self):
        return self._read(self._u32()).decode("utf-8", "replace")

    def _write(self, data):
        with self._send:
            self.sock.sendall(data)

    def connect(self, host, port, password, timeout=6):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        ver = self._read(12)
        if not ver.startswith(b"RFB "):
            raise ConnectionError("non è un PC con Horizon Kinect")
        minor = int(ver[8:11])
        minor = 8 if minor >= 8 else 7 if minor >= 7 else 3
        self._write(f"RFB 003.{minor:03d}\n".encode())
        if minor >= 7:
            n = self._u8()
            if n == 0:
                raise ConnectionError(self._reason())
            types = list(self._read(n))
            stype = 2 if 2 in types else 1 if 1 in types else 0
            if not stype:
                raise ConnectionError("sicurezza VNC non supportata")
            self._write(bytes([stype]))
        else:
            stype = self._u32()
            if stype == 0:
                raise ConnectionError(self._reason())
        if stype == 2:
            self._write(vnc_response(password, self._read(16)))
        if stype == 2 or minor >= 8:
            if self._u32() != 0:
                raise AuthError(self._reason() if minor >= 8 else "codice errato")
        self.sock.settimeout(None)
        self._write(b"\x01")                         # ClientInit: condiviso
        self.width, self.height = self._u16(), self._u16()
        self._read(16)
        self.name = self._read(self._u32()).decode("utf-8", "replace")
        self.fb = bytearray(self.width * self.height * 4)
        # SetPixelFormat: 32 bpp, profondità 24, little endian, colore vero, R<<16 G<<8 B
        self._write(bytes([0, 0, 0, 0, 32, 24, 0, 1, 0, 255, 0, 255, 0, 255, 16, 8, 0, 0, 0, 0]))
        enc = [6, 1, 0, -223]                        # Zlib, CopyRect, Raw, DesktopSize
        self._write(struct.pack(">BBH", 2, 0, len(enc)) + b"".join(struct.pack(">i", e) for e in enc))
        self.request(False)

    def request(self, incremental=True):
        self._write(struct.pack(">BBHHHH", 3, 1 if incremental else 0, 0, 0, self.width, self.height))

    def pointer(self, buttons, x, y):
        x = max(0, min(self.width - 1, int(x)))
        y = max(0, min(self.height - 1, int(y)))
        self._write(struct.pack(">BBHH", 5, buttons & 0xFF, x, y))

    def key(self, keysym, down):
        self._write(struct.pack(">BBxxI", 4, 1 if down else 0, keysym))

    def close(self):
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

    # --- messaggi del server ---
    def loop(self, on_update, on_resize=None):
        while not self.closed:
            t = self._u8()
            if t == 0:
                self._update(on_update, on_resize)
                self.request(True)
            elif t == 1:                              # mappa colori (non usata)
                self._read(3)
                self._read(6 * self._u16())
            elif t == 2:                              # campanello
                pass
            elif t == 3:                              # appunti del server
                self._read(3)
                self._read(self._u32())
            else:
                raise ConnectionError(f"messaggio VNC sconosciuto: {t}")

    def _update(self, on_update, on_resize):
        self._read(1)
        for _ in range(self._u16()):
            x, y, w, h, enc = struct.unpack(">HHHHi", self._read(12))
            if enc == -223:
                with self.lock:
                    self.width, self.height = w, h
                    self.fb = bytearray(w * h * 4)
                if on_resize:
                    on_resize(w, h)
                continue
            if enc == 0:
                self._blit(x, y, w, h, self._read(w * h * 4))
            elif enc == 6:
                data = self._z.decompress(self._read(self._u32()))
                self._blit(x, y, w, h, data)
            elif enc == 1:
                sx, sy = self._u16(), self._u16()
                with self.lock:
                    stride, row = self.width * 4, w * 4
                    rows = [bytes(self.fb[(sy + j) * stride + sx * 4:(sy + j) * stride + sx * 4 + row]) for j in range(h)]
                    for j, r in enumerate(rows):
                        o = (y + j) * stride + x * 4
                        self.fb[o:o + row] = r
            else:
                raise ConnectionError(f"codifica VNC non supportata: {enc}")
            on_update(x, y, w, h)

    def _blit(self, x, y, w, h, data):
        if len(data) < w * h * 4:
            raise ConnectionError("dati dell'immagine incompleti")
        with self.lock:
            stride, row = self.width * 4, w * 4
            if x == 0 and w == self.width:
                self.fb[y * stride:(y + h) * stride] = data[:h * row]
            else:
                for j in range(h):
                    o = (y + j) * stride + x * 4
                    self.fb[o:o + row] = data[j * row:(j + 1) * row]
