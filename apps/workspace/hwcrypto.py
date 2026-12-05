"""Crittografia di Horizon Workspace, solo con la libreria standard di Python.

- X25519 (RFC 7748) per l'abbinamento con il codice: PC e iPhone si scambiano le chiavi pubbliche e
  ricavano la stessa chiave segreta senza che passi mai in rete (lato iPhone: CryptoKit Curve25519).
- HKDF-SHA256 (RFC 5869) per ricavare la chiave del dispositivo dal segreto X25519.
- Firma delle richieste: HMAC-SHA256 su metodo, percorso, ora, nonce e SHA-256 del corpo.
"""
import base64
import hashlib
import hmac
import os

_P = 2 ** 255 - 19
_A24 = 121665


def _clamp(k):
    k = bytearray(k)
    k[0] &= 248
    k[31] &= 127
    k[31] |= 64
    return int.from_bytes(k, "little")


def x25519(k, u):
    """Moltiplicazione scalare su Curve25519 (scala di Montgomery)."""
    if len(k) != 32 or len(u) != 32:
        raise ValueError("chiavi X25519 di 32 byte")
    n = _clamp(k)
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3 = 1, 0, x1, 1
    swap = 0
    for t in reversed(range(255)):
        kt = (n >> t) & 1
        swap ^= kt
        if swap:
            x2, x3 = x3, x2
            z2, z3 = z3, z2
        swap = kt
        a = (x2 + z2) % _P
        aa = a * a % _P
        b = (x2 - z2) % _P
        bb = b * b % _P
        e = (aa - bb) % _P
        c = (x3 + z3) % _P
        d = (x3 - z3) % _P
        da = d * a % _P
        cb = c * b % _P
        x3 = (da + cb) ** 2 % _P
        z3 = x1 * (da - cb) ** 2 % _P
        x2 = aa * bb % _P
        z2 = e * (aa + _A24 * e) % _P
    if swap:
        x2, x3 = x3, x2
        z2, z3 = z3, z2
    return (x2 * pow(z2, _P - 2, _P) % _P).to_bytes(32, "little")


def keypair():
    priv = os.urandom(32)
    return priv, x25519(priv, (9).to_bytes(32, "little"))


def shared_secret(priv, peer_pub):
    s = x25519(priv, peer_pub)
    if s == bytes(32):
        raise ValueError("chiave pubblica non valida")
    return s


def hkdf(ikm, salt, info, length=32):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def mac(key, data):
    return hmac.new(key, data, hashlib.sha256).digest()


def b64(b):
    return base64.b64encode(b).decode()


def unb64(s):
    return base64.b64decode(s, validate=True)


def signing_string(method, path, ts, nonce, body):
    return f"{method.upper()}\n{path}\n{ts}\n{nonce}\n{hashlib.sha256(body or b'').hexdigest()}".encode()


def sign(key, method, path, ts, nonce, body):
    return b64(mac(key, signing_string(method, path, ts, nonce, body)))


def account_lan_key(pc_secret, device_id):
    """Chiave con cui un dispositivo dell'account firma le richieste per questo PC (la calcola anche il server)."""
    return mac(pc_secret, b"lan-key:" + device_id.encode())
