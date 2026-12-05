#!/usr/bin/env python3
"""Agente di Horizon Workspace: permette a iPhone e Apple Watch di comandare questo PC.

Gira come servizio utente (horizon-workspace-agent.service) nella sessione di Plasma.

- HTTP sulla porta TCP 47810: le app Apple chiedono il catalogo delle azioni e le eseguono.
  Ogni richiesta è firmata (HMAC-SHA256) con la chiave del dispositivo e vale una volta sola.
- Scoperta sulla porta UDP 47811: a "HZW?" risponde con nome e porta del PC.
- Abbinamento senza account: codice di 6 cifre mostrato dall'app del PC + scambio di chiavi X25519,
  poi l'utente approva il dispositivo sul PC.
- Horizon Account: il PC si registra sul server dell'account, pubblica il suo catalogo e riceve dal
  server le richieste firmate dei dispositivi dell'account (anche fuori casa). Ogni dispositivo
  dell'account va approvato una volta sul PC. Dalla 0.3.2 l'accesso è quello di sistema
  (Impostazioni → Horizon Account, hzaccount): qui restano solo i dati del PC registrato e le approvazioni.
- /local/...: solo da 127.0.0.1 e con il gettone in ~/.config/horizon-workspace/admin-token, per l'app del PC.

Il PC esegue solo azioni dell'elenco pubblicato dall'utente (actions.py): mai comandi arbitrari.
"""
import argparse
import hmac
import json
import os
import secrets
import socket
import subprocess
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))
import actions  # noqa: E402
import hwcrypto as hc  # noqa: E402
import hzaccount as hza  # noqa: E402

VERSION = "0.3.2"
HTTP_PORT = 47810
DISCOVERY_PORT = 47811
CODE_TTL = 300
MAX_CODE_TRIES = 5
CLOCK_SKEW = 120
CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "horizon-workspace")
CONFIG = os.path.join(CONF_DIR, "config.json")
ADMIN_TOKEN = os.path.join(CONF_DIR, "admin-token")
MAX_BODY = 64 * 1024

DEFAULT_PROFILES = [
    {"id": "musica", "name": "Musica", "symbol": "music.note",
     "items": [{"action": a} for a in ("media.playpause", "media.previous", "media.next",
                                        "volume.down", "volume.up", "volume.mute")]},
    {"id": "gioco", "name": "Gioco", "symbol": "gamecontroller.fill",
     "items": [{"action": a} for a in ("steam.bigpicture", "steam.open", "volume.down", "volume.up",
                                        "kinect.open", "system.lock")]},
    {"id": "pc", "name": "PC", "symbol": "desktopcomputer",
     "items": [{"action": a} for a in ("system.lock", "system.suspend", "system.reboot", "system.poweroff")]},
]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


class ApiError(Exception):
    def __init__(self, status, code, message=""):
        super().__init__(message or code)
        self.status, self.code, self.message = status, code, message or code


# ---------------------------------------------------------------- configurazione

class Config:
    def __init__(self):
        self.lock = threading.RLock()
        self.data = {}
        self.load()

    def load(self):
        try:
            with open(CONFIG) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        d = self.data
        d.setdefault("pc_id", secrets.token_hex(8))
        d.setdefault("name", socket.gethostname().split(".")[0] or "PC Horizon")
        d.setdefault("published", list(actions.BUILTIN_IDS))
        d.setdefault("profiles", json.loads(json.dumps(DEFAULT_PROFILES)))
        d.setdefault("active_profile", d["profiles"][0]["id"] if d["profiles"] else "")
        d.setdefault("devices", [])
        d.setdefault("account", {})
        d.setdefault("revision", 1)
        self.save()

    def save(self):
        with self.lock:
            os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
            tmp = CONFIG + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(self.data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, CONFIG)

    def __getitem__(self, k):
        return self.data[k]

    def touch(self):
        """Il catalogo è cambiato: nuova revisione (le app e il server si aggiornano)."""
        self.data["revision"] = int(self.data.get("revision", 0)) + 1
        self.save()


def ensure_admin_token():
    os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
    try:
        with open(ADMIN_TOKEN) as f:
            t = f.read().strip()
        if len(t) >= 32:
            return t
    except OSError:
        pass
    t = secrets.token_urlsafe(32)
    fd = os.open(ADMIN_TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)
    return t


def validate_profiles(profiles, published):
    if not isinstance(profiles, list) or len(profiles) > 12:
        raise ApiError(400, "bad_profiles", "al massimo 12 profili")
    out, ids = [], set()
    for p in profiles:
        if not isinstance(p, dict):
            raise ApiError(400, "bad_profiles")
        pid = str(p.get("id", ""))
        if not pid or len(pid) > 40 or not all(c.isalnum() or c in "-_" for c in pid) or pid in ids:
            raise ApiError(400, "bad_profiles", "id di profilo non valido")
        ids.add(pid)
        name = str(p.get("name", "")).strip()[:30] or "Profilo"
        items = p.get("items", [])
        if not isinstance(items, list) or len(items) > 16:
            raise ApiError(400, "bad_profiles", "al massimo 16 azioni per profilo")
        clean = []
        for it in items:
            if not isinstance(it, dict) or it.get("action") not in published:
                raise ApiError(400, "not_published", "un'azione del profilo non è pubblicata sul PC")
            c = {"action": it["action"]}
            if isinstance(it.get("label"), str) and it["label"].strip():
                c["label"] = it["label"].strip()[:40]
            if isinstance(it.get("symbol"), str) and _symbol_ok(it["symbol"]):
                c["symbol"] = it["symbol"]
            clean.append(c)
        q = {"id": pid, "name": name, "items": clean}
        if isinstance(p.get("symbol"), str) and _symbol_ok(p["symbol"]):
            q["symbol"] = p["symbol"]
        out.append(q)
    return out


def _symbol_ok(s):
    return 0 < len(s) <= 60 and all(c.isalnum() or c == "." for c in s)


# ---------------------------------------------------------------- agente

class Agent:
    def __init__(self, port=HTTP_PORT):
        self.port = port
        self.cfg = Config()
        self.admin_token = ensure_admin_token()
        self.lock = threading.RLock()
        self.code = None            # {"code", "expires", "tries"}
        self.pending = {}           # richieste di abbinamento: id -> {...}
        self.nonces = {}            # nonce -> scadenza (anti-ripetizione)
        self.acct_devices = {}      # dispositivi dell'account (dal server): id -> {name, kind}
        self.acct_pending = {}      # dispositivi dell'account in attesa di approvazione
        self.acct_state = {"online": False, "error": ""}
        self.acct_wake = threading.Event()
        self.acct_dirty = threading.Event()
        self.last_devices_refresh = 0.0
        self.unknown_tried = {}
        self.migrate_account()

    # ---------- Horizon Account di sistema ----------

    def migrate_account(self):
        """Fino alla 0.3.1 l'accesso a Horizon Account stava qui: diventa l'accesso di sistema."""
        with self.cfg.lock:
            a = self.cfg.data["account"]
            if a.get("token") and a.get("server"):
                if not hza.logged_in():
                    hza.save_session(a["server"], a.get("email", ""), a["token"], a.get("device_id", ""))
                    log("accesso a Horizon Account spostato nelle impostazioni di sistema")
                for k in ("server", "email", "token"):
                    a.pop(k, None)
                self.cfg.save()

    def acct(self):
        """Sessione di sistema (server, email, gettone) + dati del PC registrato con quella sessione."""
        s = hza.session()
        with self.cfg.lock:
            a = self.cfg.data["account"]
            if (s.get("device_id") or "") != (a.get("device_id") or ""):
                # accesso nuovo, cambio di account o uscita: il PC registrato con l'accesso di prima non vale più
                self.cfg.data["account"] = a = {"device_id": s["device_id"], "approved": []} if s else {}
                self.cfg.save()
                self.acct_devices, self.acct_pending = {}, {}
                self.acct_state = {"online": False, "error": ""}
                self.acct_dirty.set()
                self.acct_wake.set()
            return dict(a, server=s.get("server", ""), email=s.get("email", ""), token=s.get("token", ""))

    # ---------- catalogo ----------

    def catalog(self):
        with self.cfg.lock:
            published = list(self.cfg["published"])
            return {"pc": {"id": self.cfg["pc_id"], "name": self.cfg["name"], "version": VERSION},
                    "revision": self.cfg["revision"], "actions": actions.describe(published),
                    "profiles": self.cfg["profiles"], "active_profile": self.cfg["active_profile"]}

    def status(self):
        st = dict(actions.status())
        st["active_profile"] = self.cfg["active_profile"]
        st["revision"] = self.cfg["revision"]
        return st

    def set_published(self, ids):
        if not isinstance(ids, list) or len(ids) > 200 or not all(actions.valid_id(i) for i in ids):
            raise ApiError(400, "bad_actions", "elenco di azioni non valido")
        ids = list(dict.fromkeys(ids))
        with self.cfg.lock:
            self.cfg.data["published"] = ids
            # le azioni non più pubblicate escono anche dai profili
            for p in self.cfg.data["profiles"]:
                p["items"] = [it for it in p["items"] if it["action"] in ids]
            self.cfg.touch()
        self.acct_dirty.set()

    def set_profiles(self, profiles, active=None):
        with self.cfg.lock:
            clean = validate_profiles(profiles, self.cfg["published"])
            self.cfg.data["profiles"] = clean
            ids = [p["id"] for p in clean]
            if active is not None:
                if active not in ids:
                    raise ApiError(400, "bad_profile", "profilo sconosciuto")
                self.cfg.data["active_profile"] = active
            elif self.cfg.data["active_profile"] not in ids:
                self.cfg.data["active_profile"] = ids[0] if ids else ""
            self.cfg.touch()
        self.acct_dirty.set()

    def set_active(self, pid):
        with self.cfg.lock:
            if pid not in [p["id"] for p in self.cfg["profiles"]]:
                raise ApiError(400, "bad_profile", "profilo sconosciuto")
            self.cfg.data["active_profile"] = pid
            self.cfg.touch()
        self.acct_dirty.set()

    def run_action(self, aid, who):
        if aid not in self.cfg["published"]:
            raise ApiError(403, "not_published", "questa azione non è pubblicata sul PC")
        try:
            msg = actions.execute(aid)
        except actions.ActionError as e:
            raise ApiError(500, "action_failed", str(e))
        log(f"azione {aid} da {who}")
        return {"ok": True, "message": msg}

    # ---------- abbinamento con codice ----------

    def start_pairing(self):
        with self.lock:
            self.code = {"code": f"{secrets.randbelow(1000000):06d}", "expires": time.time() + CODE_TTL, "tries": 0}
            return dict(self.code)

    def pair(self, body):
        try:
            name = str(body.get("name", "")).strip()[:40] or "Dispositivo"
            dev_pub = hc.unb64(body["pub"])
            proof = hc.unb64(body["proof"])
            kind = body.get("kind") if body.get("kind") in ("phone", "watch", "tablet") else "phone"
        except (KeyError, ValueError, TypeError):
            raise ApiError(400, "bad_request")
        if len(dev_pub) != 32:
            raise ApiError(400, "bad_request")
        with self.lock:
            c = self.code
            if not c or c["expires"] < time.time():
                self.code = None
                raise ApiError(409, "pairing_closed", "sul PC apri Horizon Workspace e premi Abbina un dispositivo")
            code = c["code"].encode()
            if not hmac.compare_digest(hc.mac(code, b"hzw-pair-1" + dev_pub), proof):
                c["tries"] += 1
                if c["tries"] >= MAX_CODE_TRIES:
                    self.code = None
                    raise ApiError(429, "too_many_tries", "troppi tentativi: chiedi un nuovo codice sul PC")
                raise ApiError(403, "wrong_code", "codice sbagliato")
            self.code = None          # un codice vale per un solo dispositivo
            priv, pub = hc.keypair()
            try:
                shared = hc.shared_secret(priv, dev_pub)
            except ValueError:
                raise ApiError(400, "bad_request")
            key = hc.hkdf(shared, code, b"hzw-key-1" + dev_pub + pub)
            rid = secrets.token_urlsafe(16)
            self.pending[rid] = {"id": rid, "name": name, "kind": kind, "key": hc.b64(key), "status": "pending",
                                 "device": "dev-" + secrets.token_hex(6), "created": time.time()}
        log(f"richiesta di abbinamento da «{name}»")
        threading.Thread(target=self.notify_pair, args=(rid,), daemon=True).start()
        return {"request": rid, "pub": hc.b64(pub), "proof": hc.b64(hc.mac(code, b"hzw-pair-pc-1" + pub + dev_pub)),
                "pc": {"id": self.cfg["pc_id"], "name": self.cfg["name"]}}

    def pair_status(self, rid):
        with self.lock:
            r = self.pending.get(rid)
            if not r or time.time() - r["created"] > 900:
                raise ApiError(404, "unknown_request")
            out = {"status": r["status"]}
            if r["status"] == "approved":
                out["device"] = r["device"]
            return out

    def decide_pair(self, rid, allow):
        with self.lock:
            r = self.pending.get(rid)
            if not r or r["status"] != "pending":
                raise ApiError(404, "unknown_request")
            r["status"] = "approved" if allow else "denied"
            if allow:
                with self.cfg.lock:
                    self.cfg.data["devices"].append({"id": r["device"], "name": r["name"], "kind": r["kind"],
                                                     "key": r["key"], "via": "code", "created": int(time.time())})
                    self.cfg.save()
        log(("approvato" if allow else "rifiutato"), r["name"])

    def revoke_device(self, did):
        with self.cfg.lock:
            before = len(self.cfg.data["devices"])
            self.cfg.data["devices"] = [d for d in self.cfg.data["devices"] if d["id"] != did]
            acct = self.cfg.data["account"]
            if did in acct.get("approved", []):
                acct["approved"].remove(did)
            elif len(self.cfg.data["devices"]) == before:
                raise ApiError(404, "unknown_device")
            self.cfg.save()

    def notify_pair(self, rid):
        r = self.pending.get(rid)
        ans = r and self._ask(f"Abbinare «{r['name']}»?", "Potrà usare le azioni che hai pubblicato in Horizon Workspace.")
        if ans is not None:
            try:
                self.decide_pair(rid, ans)
            except ApiError:
                pass  # già deciso dall'app

    def _ask(self, title, body):
        """Notifica di Plasma con Consenti/Rifiuta. Restituisce None se non c'è risposta."""
        if actions.DEMO or not shutil.which("notify-send"):
            return None
        try:
            p = subprocess.run(["notify-send", "-a", "Horizon Workspace", "-i", "horizon-workspace", "-u", "critical",
                                "-A", "allow=Consenti", "-A", "deny=Rifiuta", "--wait", title, body],
                               capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.SubprocessError):
            return None
        ans = p.stdout.strip()
        return {"allow": True, "deny": False}.get(ans)

    # ---------- verifica delle richieste firmate ----------

    def verify(self, method, path, headers, body):
        dev = headers.get("X-HW-Device", "")
        ts = headers.get("X-HW-Time", "")
        nonce = headers.get("X-HW-Nonce", "")
        sig = headers.get("X-HW-Sig", "")
        if not dev or not ts.isdigit() or not (8 <= len(nonce) <= 64) or not sig:
            raise ApiError(401, "unsigned", "richiesta senza firma")
        if abs(time.time() - int(ts)) > CLOCK_SKEW:
            raise ApiError(401, "clock", "l'ora del telefono e quella del PC sono troppo diverse")
        key, who = self._key_for(dev)
        expected = hc.sign(key, method, path, ts, nonce, body)
        if not hmac.compare_digest(expected, sig):
            raise ApiError(401, "bad_signature", "firma non valida: abbina di nuovo il dispositivo")
        now = time.time()
        with self.lock:
            if nonce in self.nonces:
                raise ApiError(401, "replay", "richiesta già usata")
            self.nonces[nonce] = now + 2 * CLOCK_SKEW
            if len(self.nonces) > 5000:
                self.nonces = {n: e for n, e in self.nonces.items() if e > now}
        return who

    def _key_for(self, dev):
        if dev.startswith("acct:"):
            did = dev[5:]
            acct = self.acct()
            if not acct.get("pc_secret"):
                raise ApiError(401, "no_account", "questo PC non ha Horizon Account")
            if did not in self.acct_devices and time.time() - self.unknown_tried.get(did, 0) > 10:
                # dispositivo appena aggiunto all'account: chiede l'elenco al server (al massimo ogni 10 s per id)
                self.unknown_tried[did] = time.time()
                if len(self.unknown_tried) > 1000:
                    self.unknown_tried.clear()
                self.refresh_account_devices()
            info = self.acct_devices.get(did)
            if info is None:
                raise ApiError(401, "unknown_device", "dispositivo non più collegato all'account")
            if did not in acct.get("approved", []):
                self._request_account_approval(did, info)
                raise ApiError(403, "approval_required", "approva questo dispositivo sul PC (Horizon Workspace)")
            return hc.account_lan_key(hc.unb64(acct["pc_secret"]), did), info.get("name", did)
        for d in self.cfg["devices"]:
            if d["id"] == dev:
                return hc.unb64(d["key"]), d["name"]
        raise ApiError(401, "unknown_device", "questo dispositivo non è abbinato al PC")

    def _request_account_approval(self, did, info):
        with self.lock:
            if did in self.acct_pending:
                return
            self.acct_pending[did] = {"id": did, "name": info.get("name", ""), "kind": info.get("kind", ""),
                                      "since": time.time()}

        def ask():
            ans = self._ask(f"Consentire «{info.get('name', did)}»?",
                            "È un dispositivo del tuo Horizon Account e vuole comandare questo PC.")
            if ans is not None:
                self.decide_account_device(did, ans)
        threading.Thread(target=ask, daemon=True).start()

    def decide_account_device(self, did, allow):
        with self.lock:
            self.acct_pending.pop(did, None)
        if allow:
            with self.cfg.lock:
                ap = self.cfg.data["account"].setdefault("approved", [])
                if did not in ap:
                    ap.append(did)
                self.cfg.save()

    # ---------- gestione di una richiesta (rete locale o inoltrata dal server) ----------

    def handle(self, method, path, headers, body, remote_addr="", via="lan"):
        if path == "/v1/info" and method == "GET":
            return 200, {"app": "horizon-workspace", "id": self.cfg["pc_id"], "name": self.cfg["name"],
                         "version": VERSION, "port": self.port,
                         "account": bool(self.acct().get("pc_id"))}
        if path == "/v1/pair" and method == "POST":
            if via != "lan":
                raise ApiError(403, "lan_only")
            return 200, self.pair(_json(body))
        if path.startswith("/v1/pair/") and method == "GET":
            return 200, self.pair_status(path[9:])
        if path.startswith("/local/"):
            if via != "lan" or remote_addr not in ("127.0.0.1", "::1") or \
                    not hmac.compare_digest(headers.get("X-HW-Admin", ""), self.admin_token):
                raise ApiError(403, "forbidden")
            return self.handle_local(method, path, _json(body) if body else {})
        if not path.startswith("/v1/"):
            raise ApiError(404, "not_found")
        who = self.verify(method, path, headers, body)
        if path == "/v1/catalog" and method == "GET":
            return 200, self.catalog()
        if path == "/v1/status" and method == "GET":
            return 200, self.status()
        if path == "/v1/run" and method == "POST":
            return 200, self.run_action(_json(body).get("action"), f"{who} ({via})")
        if path == "/v1/profiles" and method == "PUT":
            b = _json(body)
            self.set_profiles(b.get("profiles"), b.get("active_profile"))
            return 200, self.catalog()
        if path == "/v1/profile" and method == "POST":
            self.set_active(_json(body).get("id"))
            return 200, {"ok": True, "active_profile": self.cfg["active_profile"]}
        raise ApiError(404, "not_found")

    def handle_local(self, method, path, b):
        if path == "/local/state":
            return 200, self.local_state()
        if path == "/local/available":
            return 200, actions.available()
        if path == "/local/pairing/start":
            return 200, self.start_pairing()
        if path == "/local/pairing/cancel":
            with self.lock:
                self.code = None
            return 200, {"ok": True}
        if path == "/local/pairing/decide":
            self.decide_pair(b.get("id"), bool(b.get("allow")))
            return 200, {"ok": True}
        if path == "/local/devices/revoke":
            self.revoke_device(b.get("id"))
            return 200, {"ok": True}
        if path == "/local/config" and method == "PUT":
            if "name" in b:
                with self.cfg.lock:
                    self.cfg.data["name"] = str(b["name"]).strip()[:40] or self.cfg["name"]
                    self.cfg.touch()
                self.acct_dirty.set()
            if "published" in b:
                self.set_published(b["published"])
            if "profiles" in b:
                self.set_profiles(b["profiles"], b.get("active_profile"))
            elif "active_profile" in b:
                self.set_active(b["active_profile"])
            return 200, self.local_state()
        if path == "/local/account/login":
            return 200, self.account_login(b)
        if path == "/local/account/logout":
            self.account_logout()
            return 200, {"ok": True}
        if path == "/local/account/decide":
            self.decide_account_device(b.get("id"), bool(b.get("allow")))
            return 200, {"ok": True}
        raise ApiError(404, "not_found")

    def local_state(self):
        with self.lock:
            code = None
            if self.code and self.code["expires"] > time.time():
                code = {"code": self.code["code"], "left": int(self.code["expires"] - time.time())}
            pending = [{"id": r["id"], "name": r["name"], "kind": r["kind"]}
                       for r in self.pending.values() if r["status"] == "pending"]
            acct_pending = list(self.acct_pending.values())
        a = self.acct()
        approved = a.get("approved", [])
        devices = [{"id": d["id"], "name": d["name"], "kind": d.get("kind", "phone"), "via": "code"}
                   for d in self.cfg["devices"]]
        devices += [{"id": did, "name": self.acct_devices.get(did, {}).get("name", "Dispositivo dell'account"),
                     "kind": self.acct_devices.get(did, {}).get("kind", "phone"), "via": "account"}
                    for did in approved]
        return {"name": self.cfg["name"], "pc_id": self.cfg["pc_id"], "version": VERSION, "port": self.port,
                "addresses": local_addresses(), "code": code, "pending": pending, "devices": devices,
                "account": {"server": a.get("server", ""), "email": a.get("email", ""),
                            "logged": bool(a.get("token")), "online": self.acct_state["online"],
                            "error": self.acct_state["error"], "pending": acct_pending},
                "published": self.cfg["published"], "profiles": self.cfg["profiles"],
                "active_profile": self.cfg["active_profile"], "catalog": actions.describe(self.cfg["published"])}

    # ---------- Horizon Account ----------

    def _api(self, method, path, body=None, token=None, server=None, timeout=15):
        a = self.acct()
        url = (server or a.get("server", "")).rstrip("/") + path
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("User-Agent", f"HorizonWorkspace-PC/{VERSION}")
        tok = token or a.get("token")
        if tok:
            req.add_header("Authorization", "Bearer " + tok)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                return e.code, {}

    def account_login(self, b):
        """Accesso dall'app di Workspace (compatibilità): diventa l'accesso di sistema a Horizon Account."""
        server, email, pw = str(b.get("server", "")).strip(), str(b.get("email", "")).strip(), str(b.get("password", ""))
        try:
            if b.get("register"):
                hza.register(server, email, pw)
            hza.login(server, email, pw, self.cfg["name"])
        except hza.AccountError as e:
            raise ApiError(502 if e.code == "unreachable" else 400, e.code, e.message)
        self.acct()
        return {"ok": True}

    def account_logout(self):
        hza.logout()
        self.acct()

    def refresh_account_devices(self):
        a = self.acct()
        if not a.get("pc_id"):
            return
        self.last_devices_refresh = time.time()
        try:
            st, r = self._api("GET", f"/v1/pcs/{a['pc_id']}/devices", timeout=8)
        except (urllib.error.URLError, OSError):
            return
        if st == 200:
            self.acct_devices = {d["id"]: d for d in r.get("devices", []) if d.get("kind") != "pc"}
            # i dispositivi tolti dall'account perdono anche l'approvazione
            with self.cfg.lock:
                ap = self.cfg.data["account"].get("approved", [])
                keep = [d for d in ap if d in self.acct_devices]
                if keep != ap:
                    self.cfg.data["account"]["approved"] = keep
                    self.cfg.save()

    def account_sync_loop(self):
        backoff = 5
        while True:
            a = self.acct()
            if not a.get("token"):
                self.acct_wake.wait(5)      # l'accesso si fa da Horizon Account: se ne accorge entro 5 s
                self.acct_wake.clear()
                continue
            try:
                if not a.get("pc_id"):
                    st, r = self._api("POST", "/v1/pcs", {"name": self.cfg["name"], "local_id": self.cfg["pc_id"]})
                    if st == 401:
                        self._account_lost()
                        continue
                    if st not in (200, 201):
                        raise OSError(r.get("message", f"errore {st}"))
                    with self.cfg.lock:
                        self.cfg.data["account"].update(pc_id=r["pc_id"], pc_secret=r["pc_secret"])
                        self.cfg.save()
                    a = self.acct()
                st, r = self._api("PUT", f"/v1/pcs/{a['pc_id']}/state",
                                  {"name": self.cfg["name"], "catalog": self.catalog(),
                                   "lan": {"addresses": local_addresses(), "port": self.port}})
                if st == 401:
                    self._account_lost()
                    continue
                if st != 200:
                    raise OSError(r.get("message", f"errore {st}"))
                self.refresh_account_devices()
                self.acct_state = {"online": True, "error": ""}
                backoff = 5
                self.acct_dirty.wait(60)
                self.acct_dirty.clear()
            except (urllib.error.URLError, OSError, KeyError, ValueError) as e:
                self.acct_state = {"online": False, "error": f"server non raggiungibile: {getattr(e, 'reason', e)}"}
                time.sleep(backoff)
                backoff = min(backoff * 2, 120)

    def _account_lost(self):
        hza.clear_session()      # il server non riconosce più il gettone: l'accesso di sistema è scaduto
        self.acct()
        self.acct_state = {"online": False, "error": "accesso scaduto: accedi di nuovo a Horizon Account"}

    def account_command_loop(self):
        """Riceve dal server le richieste dei dispositivi dell'account fuori dalla rete di casa."""
        while True:
            a = self.acct()
            if not (a.get("token") and a.get("pc_id")):
                time.sleep(3)
                continue
            try:
                st, r = self._api("GET", f"/v1/pcs/{a['pc_id']}/commands/next?wait=25", timeout=40)
            except (urllib.error.URLError, OSError, ValueError):
                time.sleep(10)
                continue
            if st == 200 and r.get("event") == "devices_changed":
                self.refresh_account_devices()
                continue
            if st != 200 or not r.get("command"):
                if st not in (200, 204):
                    time.sleep(10)
                continue
            cmd = r["command"]
            req = cmd.get("request", {})
            try:
                body = hc.unb64(req.get("body", "")) if req.get("body") else b""
                code, out = self.handle(str(req.get("method", "GET")), str(req.get("path", "")),
                                        {k: str(v) for k, v in (req.get("headers") or {}).items()}, body, via="account")
            except ApiError as e:
                code, out = e.status, {"error": e.code, "message": e.message}
            except (ValueError, TypeError):
                code, out = 400, {"error": "bad_request"}
            try:
                self._api("POST", f"/v1/commands/{cmd['id']}/result", {"status": code, "body": out}, timeout=10)
            except (urllib.error.URLError, OSError):
                pass

    # ---------- avvio ----------

    def serve(self, host="0.0.0.0"):
        agent = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            server_version = "HorizonWorkspace/" + VERSION

            def log_message(self, fmt, *args):
                pass

            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY:
                    return self._send(413, {"error": "too_large"})
                body = self.rfile.read(n) if n else b""
                try:
                    st, out = agent.handle(self.command, self.path, self.headers, body, self.client_address[0])
                except ApiError as e:
                    st, out = e.status, {"error": e.code, "message": e.message}
                except Exception as e:  # noqa: BLE001 — un errore non deve fermare l'agente
                    log("errore:", repr(e))
                    st, out = 500, {"error": "internal", "message": "errore interno dell'agente"}
                self._send(st, out)

            def _send(self, st, out):
                data = json.dumps(out, ensure_ascii=False).encode()
                self.send_response(st)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = _do

        ThreadingHTTPServer.allow_reuse_address = True
        httpd = ThreadingHTTPServer((host, self.port), H)
        threading.Thread(target=self.discovery, daemon=True).start()
        threading.Thread(target=self.account_sync_loop, daemon=True).start()
        threading.Thread(target=self.account_command_loop, daemon=True).start()
        log(f"Horizon Workspace {VERSION}: in ascolto su {host}:{self.port} (scoperta UDP {DISCOVERY_PORT})"
            + (" — modalità demo" if actions.DEMO else ""))
        httpd.serve_forever()

    def discovery(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", DISCOVERY_PORT))
        except OSError as e:
            log("scoperta non disponibile:", e)
            return
        while True:
            try:
                data, addr = s.recvfrom(256)
            except OSError:
                continue
            if data.strip() == b"HZW?":
                info = {"app": "horizon-workspace", "id": self.cfg["pc_id"], "name": self.cfg["name"],
                        "port": self.port, "version": VERSION}
                try:
                    s.sendto(json.dumps(info).encode(), addr)
                except OSError:
                    pass


def _json(body):
    try:
        v = json.loads(body or b"{}")
    except ValueError:
        raise ApiError(400, "bad_json")
    if not isinstance(v, dict):
        raise ApiError(400, "bad_json")
    return v


def local_addresses():
    out = []
    try:
        p = subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"], capture_output=True, text=True, timeout=3)
        for line in p.stdout.splitlines():
            parts = line.split()
            if "inet" in parts:
                out.append(parts[parts.index("inet") + 1].split("/")[0])
    except (OSError, subprocess.SubprocessError):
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


def main():
    ap = argparse.ArgumentParser(description="Agente di Horizon Workspace")
    ap.add_argument("--port", type=int, default=HTTP_PORT)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--pair", action="store_true", help="apre l'abbinamento e scrive il codice (per le prove)")
    args = ap.parse_args()
    agent = Agent(args.port)
    if args.pair:
        log("codice di abbinamento:", agent.start_pairing()["code"])
    agent.serve(args.host)


if __name__ == "__main__":
    main()
