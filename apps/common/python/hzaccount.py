"""Horizon Account di sistema (Horizon OS 0.3.2): una sola sessione per utente, usata da tutte le app.

La sessione sta in ~/.config/horizon-account/session.json (permessi 600): indirizzo del server, email,
gettone del dispositivo. La scrivono l'app Horizon Account (Impostazioni → Horizon Account, o il
benvenuto al primo accesso) e la leggono Horizon Workspace, Cassaforte, Kinect e il servizio
horizon-account-agent (profilo, impostazioni sincronizzate, presenza).

Il server predefinito di Horizon OS sta in /usr/share/horizon/account.conf (riga server=https://…, arriva
con gli aggiornamenti: è config/account.conf nel repo); /etc/horizon/account.conf, se c'è, ha la precedenza
(scelta dell'amministratore del PC). Se è vuoto l'utente scrive l'indirizzo del proprio server
(self-hosted, vedi Horizon-Workspace server/).
"""
import base64
import ipaddress
import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.3.2"
SYSTEM_CONFS = ([os.environ["HORIZON_ACCOUNT_CONF"]] if os.environ.get("HORIZON_ACCOUNT_CONF")
                else ["/etc/horizon/account.conf", "/usr/share/horizon/account.conf"])


def conf_dir():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "horizon-account")


def runtime_dir():
    base = os.environ.get("XDG_RUNTIME_DIR") or os.path.join(conf_dir(), "run")
    return os.path.join(base, "horizon-account")


def session_path():
    return os.path.join(conf_dir(), "session.json")


def settings_path():
    return os.path.join(conf_dir(), "settings.json")


class AccountError(Exception):
    def __init__(self, code, message="", status=0):
        super().__init__(message or code)
        self.code, self.message, self.status = code, message or code, status


# ---------------------------------------------------------------- file

def _read_json(path):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def default_server():
    """Server predefinito di Horizon OS ("" se non è ancora stato scelto)."""
    if os.environ.get("HORIZON_ACCOUNT_SERVER"):
        return os.environ["HORIZON_ACCOUNT_SERVER"].rstrip("/")
    for path in SYSTEM_CONFS:
        try:
            with open(path) as f:
                for line in f:
                    k, _, v = line.strip().partition("=")
                    if k.strip() == "server" and v.strip():
                        return v.strip().strip('"').rstrip("/")
        except OSError:
            pass
    return ""


def session():
    s = _read_json(session_path())
    return s if s.get("token") and s.get("server") else {}


def session_stamp():
    """Cambia ogni volta che la sessione cambia (accesso, uscita): le app la controllano per aggiornarsi."""
    try:
        st = os.stat(session_path())
        return f"{st.st_mtime_ns}:{st.st_size}"
    except OSError:
        return ""


def logged_in():
    return bool(session())


def save_session(server, email, token, device_id, **extra):
    _write_json(session_path(), dict(extra, server=server, email=email, token=token, device_id=device_id,
                                     since=int(time.time())))


def clear_session():
    try:
        os.remove(session_path())
    except FileNotFoundError:
        pass


def settings():
    s = {"sync": True, "welcomed": False}
    s.update(_read_json(settings_path()))
    return s


def save_settings(**changes):
    s = settings()
    s.update(changes)
    _write_json(settings_path(), s)
    return s


def device_name():
    return (socket.gethostname().split(".")[0] or "PC Horizon")[:60]


# ---------------------------------------------------------------- rete

def check_server(url):
    """Indirizzo del server: https:// sempre, http:// solo per indirizzi della rete locale (prove in casa)."""
    url = str(url or "").strip().rstrip("/")
    if not url:
        raise AccountError("no_server", "scrivi l'indirizzo del server di Horizon Account")
    if "://" not in url:
        url = "https://" + url
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise AccountError("bad_server", "indirizzo del server non valido")
    if u.scheme == "http" and not _local_host(u.hostname):
        raise AccountError("bad_server", "in Internet il server deve usare https://")
    return url


def _local_host(host):
    if host == "localhost" or host.endswith(".local") or host.endswith(".lan"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


def request(method, path, body=None, server=None, token=None, timeout=15, auth=True):
    """Chiamata al server. Con auth usa la sessione dell'utente. Errori come AccountError (messaggi in italiano)."""
    s = session() if (auth and not token) or not server else {}
    server = server or s.get("server") or ""
    token = token or (s.get("token") if auth else None)
    if not server:
        raise AccountError("not_logged", "accedi a Horizon Account")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(server.rstrip("/") + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", f"HorizonOS-Account/{VERSION}")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read() or b"{}")
        except ValueError:
            d = {}
        if e.code == 404 and not d:
            raise AccountError("not_found", "il server non conosce questa funzione: aggiornalo", 404)
        raise AccountError(d.get("error", f"http_{e.code}"), d.get("message") or f"errore {e.code} del server", e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise AccountError("unreachable", f"server non raggiungibile ({getattr(e, 'reason', e)})")


def call(method, path, body=None, timeout=15):
    """Come request, ma con la sessione: se il server dice che l'accesso è scaduto la sessione viene chiusa."""
    try:
        return request(method, path, body, timeout=timeout)
    except AccountError as e:
        if e.status == 401 and e.code == "unauthorized":
            clear_session()
        raise


# ---------------------------------------------------------------- accesso

def health(server):
    return request("GET", "/v1/health", server=check_server(server), auth=False, timeout=8)


def register(server, email, password):
    request("POST", "/v1/auth/register", {"email": email, "password": password}, server=check_server(server), auth=False)


def login(server, email, password, name=None):
    server = check_server(server)
    email = str(email or "").strip().lower()
    r = request("POST", "/v1/auth/login", {"email": email, "password": password,
                                           "device": {"name": name or device_name(), "kind": "pc"}},
                server=server, auth=False)
    save_session(server, email, r["token"], r["device_id"])
    return r


def logout():
    if session():
        try:
            request("POST", "/v1/auth/logout", {}, timeout=6)
        except AccountError:
            pass
    clear_session()


def reset_request(server, email):
    request("POST", "/v1/auth/reset/request", {"email": str(email).strip().lower()}, server=check_server(server), auth=False)


def reset_confirm(server, email, code, password, logout_all=False):
    request("POST", "/v1/auth/reset/confirm", {"email": str(email).strip().lower(), "code": str(code).strip(),
                                               "password": password, "logout_all": bool(logout_all)},
            server=check_server(server), auth=False)


def change_password(old, new):
    call("POST", "/v1/account/password", {"password": old, "new_password": new})


def delete_account(password):
    call("POST", "/v1/account/delete", {"password": password})
    clear_session()


# ---------------------------------------------------------------- profilo e dispositivi

def account():
    return call("GET", "/v1/account")


def remove_device(device_id):
    call("DELETE", "/v1/devices/" + urllib.parse.quote(device_id, safe=""))


def profile():
    return call("GET", "/v1/profile")


def set_profile(name=None, photo=None):
    """photo: bytes PNG/JPEG (b"" toglie la foto), None la lascia com'è."""
    body = {}
    if name is not None:
        body["name"] = name
    if photo is not None:
        body["photo"] = base64.b64encode(photo).decode() if photo else ""
    return call("PUT", "/v1/profile", body)


# ---------------------------------------------------------------- impostazioni sincronizzate

def sync_list():
    return call("GET", "/v1/sync").get("items", [])


def sync_get(key):
    return call("GET", "/v1/sync/" + key, timeout=60)


def sync_put(key, data):
    return call("PUT", "/v1/sync/" + key, {"data": data}, timeout=60)


# ---------------------------------------------------------------- presenza

def presence_dir():
    return os.path.join(runtime_dir(), "presence")


def announce(service, info):
    """Un'app annuncia un suo servizio ai dispositivi dell'account (es. Kinect acceso); None lo toglie.
    Lo pubblica horizon-account-agent (entro mezzo minuto), così l'app non deve parlare con il server."""
    d = presence_dir()
    path = os.path.join(d, service + ".json")
    if info is None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    else:
        os.makedirs(d, mode=0o700, exist_ok=True)
        _write_json(path, info)
    try:   # sveglia l'agente
        os.makedirs(runtime_dir(), mode=0o700, exist_ok=True)
        with open(os.path.join(runtime_dir(), "wake"), "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass


def local_services():
    out = {}
    try:
        names = sorted(os.listdir(presence_dir()))
    except OSError:
        return out
    for n in names:
        if n.endswith(".json"):
            out[n[:-5]] = _read_json(os.path.join(presence_dir(), n))
    return out


def presence():
    return call("GET", "/v1/presence").get("devices", [])


def publish_presence(services):
    call("PUT", "/v1/presence", {"services": services})


# ---------------------------------------------------------------- Cassaforte

def vault_escrow(vault_id, secret, label):
    call("PUT", "/v1/vault", {"vault_id": vault_id, "secret": base64.b64encode(secret).decode(), "label": label})


def vault_forget(vault_id):
    call("DELETE", "/v1/vault/" + urllib.parse.quote(vault_id, safe=""))


def vault_list():
    return call("GET", "/v1/vault")


def vault_recover(vault_id):
    """Manda il codice all'email dell'account; restituisce l'email mascherata (es. ma•••@esempio.it)."""
    return call("POST", f"/v1/vault/{urllib.parse.quote(vault_id, safe='')}/recover", {}).get("email", "")


def vault_recover_confirm(vault_id, code):
    r = call("POST", f"/v1/vault/{urllib.parse.quote(vault_id, safe='')}/recover/confirm", {"code": str(code).strip()})
    return base64.b64decode(r["secret"])
