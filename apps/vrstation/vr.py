#!/usr/bin/env python3
"""Horizon VR Station — logica senza interfaccia (usata dall'app e provabile da terminale).

    vr.py status            stato di scheda video, Steam, SteamVR, componenti e Quest (JSON)
    vr.py download          scarica e controlla i componenti mancanti
    vr.py library           scrive ~/.local/share/horizon-vr/library.json (giochi VR e app per la Home)
    vr.py install-quest     installa l'app ALVR sul Quest collegato con il cavo

Il PC fa i calcoli: SteamVR con il driver ALVR manda le immagini al Quest (Wi-Fi o cavo USB-C, via adb).
La Home VR è un progetto Godot 4 (home/) che gira con OpenXR su SteamVR; il desktop del PC nel visore
è WayVR. ALVR si comanda dalla sua API locale (http://127.0.0.1:8082, attiva mentre SteamVR è acceso).
"""
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
DATA = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local", "share")), "horizon-vr")
COMP = os.path.join(DATA, "components")
LIBRARY = os.path.join(DATA, "library.json")
HOME_PROJECT = os.path.join(HERE, "home")
STEAMVR_APPID = "250820"
ALVR_API = "http://127.0.0.1:8082/api/dashboard-request"
ALVR_SESSION = os.path.join(HOME, ".config", "alvr", "session.json")


def components():
    with open(os.path.join(HERE, "components.json")) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


# ------------------------------------------------------------------ scheda video
def gpu():
    """Prima scheda video "vera": {"vendor": "nvidia|amd|intel|altro", "ok": bool, "name": str}."""
    names = {"0x10de": "nvidia", "0x1002": "amd", "0x8086": "intel"}
    found = []
    for card in sorted(glob.glob("/sys/class/drm/card[0-9]")):
        try:
            with open(os.path.join(card, "device", "vendor")) as f:
                found.append(names.get(f.read().strip(), "altro"))
        except OSError:
            pass
    label = ""
    try:
        out = subprocess.run(["lspci"], capture_output=True, text=True, timeout=5).stdout
        vga = [ln.split(": ", 1)[-1] for ln in out.splitlines() if re.search(r"VGA|3D controller|Display", ln)]
        label = vga[0] if vga else ""
    except (OSError, subprocess.SubprocessError):
        pass
    for v in ("nvidia", "amd", "intel"):
        if v in found:
            return {"vendor": v, "ok": v in ("nvidia", "amd"), "name": label or v.upper()}
    return {"vendor": "altro", "ok": False, "name": label or "nessuna scheda video riconosciuta"}


# ------------------------------------------------------------------ Steam e SteamVR
def steam_root():
    for d in (os.path.join(HOME, ".steam", "steam"), os.path.join(HOME, ".local", "share", "Steam"),
              os.path.join(HOME, ".steam", "root")):
        if os.path.isdir(os.path.join(d, "steamapps")):
            return os.path.realpath(d)
    return None


def steam_libraries():
    root = steam_root()
    if not root:
        return []
    libs = [root]
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            for p in re.findall(r'"path"\s+"([^"]+)"', f.read()):
                p = p.replace("\\\\", "\\")
                if os.path.isdir(p) and os.path.realpath(p) not in libs:
                    libs.append(os.path.realpath(p))
    except OSError:
        pass
    return libs


def steamvr_dir():
    for lib in steam_libraries():
        d = os.path.join(lib, "steamapps", "common", "SteamVR")
        if os.path.isfile(os.path.join(lib, "steamapps", f"appmanifest_{STEAMVR_APPID}.acf")) and os.path.isdir(d):
            return d
    return None


def steam_installed():
    return shutil.which("steam") is not None


# ------------------------------------------------------------------ componenti
def comp_dir(name):
    return os.path.join(COMP, name)


def comp_ready(name):
    with_marker = os.path.join(comp_dir(name), ".horizon-ok")
    try:
        with open(with_marker) as f:
            return f.read().strip() == components()[name]["sha256"]
    except OSError:
        return False


def godot_bin():
    found = glob.glob(os.path.join(comp_dir("godot"), "Godot_v*_linux.x86_64"))
    return found[0] if found else None


def alvr_root():
    d = os.path.join(comp_dir("alvr"), "alvr_streamer_linux")
    return d if os.path.isdir(d) else None


def wayvr_bin():
    p = os.path.join(comp_dir("wayvr"), "squashfs-root", "AppRun")
    return p if os.path.isfile(p) else None


def client_apk():
    c = components()["alvr_client"]
    return os.path.join(comp_dir("alvr_client"), os.path.basename(c["url"]))


def download(name, progress=None):
    """Scarica, controlla lo SHA-256 ed estrae un componente. progress(nome, fatti, totale)."""
    c = components()[name]
    d = comp_dir(name)
    os.makedirs(COMP, exist_ok=True)
    tmp = d + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    path = os.path.join(tmp, os.path.basename(c["url"]))
    h = hashlib.sha256()
    req = urllib.request.Request(c["url"], headers={"User-Agent": "horizon-vr-station"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as out:
        total = int(r.headers.get("Content-Length") or c.get("size") or 0)
        done = 0
        while True:
            buf = r.read(1 << 20)
            if not buf:
                break
            out.write(buf)
            h.update(buf)
            done += len(buf)
            if done > 512 << 20:
                raise RuntimeError("file troppo grande")
            if progress:
                progress(name, done, total)
    if h.hexdigest() != c["sha256"]:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"{c['name']}: SHA-256 diverso, file scartato")
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            _safe_names(z.namelist(), tmp)
            z.extractall(tmp)
        os.remove(path)
        for f in glob.glob(os.path.join(tmp, "Godot_v*")):
            os.chmod(f, 0o755)
    elif path.endswith(".tar.gz"):
        with tarfile.open(path) as t:
            _safe_names(t.getnames(), tmp)
            t.extractall(tmp, filter="tar") if sys.version_info >= (3, 12) else t.extractall(tmp)
        os.remove(path)
    elif path.endswith(".AppImage"):
        os.chmod(path, 0o755)
        # estratta: così non serve FUSE per avviarla
        subprocess.run([path, "--appimage-extract"], cwd=tmp, check=True, capture_output=True, timeout=300)
        os.remove(path)
    with open(os.path.join(tmp, ".horizon-ok"), "w") as f:
        f.write(c["sha256"])
    shutil.rmtree(d, ignore_errors=True)
    os.rename(tmp, d)


def _safe_names(names, base):
    base = os.path.realpath(base)
    for n in names:
        p = os.path.realpath(os.path.join(base, n))
        if not (p == base or p.startswith(base + os.sep)):
            raise RuntimeError("archivio con percorsi non validi")


def missing_components():
    return [n for n in components() if not comp_ready(n)]


# ------------------------------------------------------------------ Quest (adb)
def adb(*args, timeout=30):
    return subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)


def quest():
    """Visore collegato via USB: {"state": "none|unauthorized|ready|noadb", "serial", "model", "client"}."""
    if not shutil.which("adb"):
        return {"state": "noadb"}
    try:
        out = adb("devices", "-l", timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return {"state": "none"}
    for ln in out.splitlines()[1:]:
        parts = ln.split()
        if len(parts) < 2:
            continue
        serial, st = parts[0], parts[1]
        model = next((p.split(":", 1)[1] for p in parts if p.startswith("model:")), "")
        if st == "unauthorized":
            return {"state": "unauthorized", "serial": serial, "model": model}
        if st == "device":
            pkg = components()["alvr_client"]["package"]
            has = pkg in adb("-s", serial, "shell", "pm", "list", "packages", pkg, timeout=15).stdout
            return {"state": "ready", "serial": serial, "model": model.replace("_", " "), "client": has}
    return {"state": "none"}


def install_client(serial):
    r = adb("-s", serial, "install", "-r", "-g", client_apk(), timeout=240)
    if r.returncode != 0 or "Success" not in r.stdout:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "adb install non riuscito")


# ------------------------------------------------------------------ libreria per la Home
def vr_games():
    """Giochi VR installati: dal file che Steam tiene per SteamVR (config/steamapps.vrmanifest)."""
    root = steam_root()
    if not root:
        return []
    try:
        with open(os.path.join(root, "config", "steamapps.vrmanifest"), encoding="utf-8") as f:
            apps = json.load(f).get("applications", [])
    except (OSError, ValueError):
        return []
    games = []
    for a in apps:
        m = re.match(r"steam\.app\.(\d+)$", a.get("app_key", ""))
        if not m or m.group(1) == STEAMVR_APPID:
            continue
        gid = m.group(1)
        if not any(os.path.isfile(os.path.join(lib, "steamapps", f"appmanifest_{gid}.acf")) for lib in steam_libraries()):
            continue
        strings = a.get("strings", {})
        name = (strings.get("it_it") or strings.get("en_us") or next(iter(strings.values()), {})).get("name", gid)
        games.append({"id": gid, "name": name, "url": a.get("url") or f"steam://launch/{gid}/VR",
                      "image": _cover(root, gid)})
    return sorted(games, key=lambda g: g["name"].lower())


def _cover(root, gid):
    lc = os.path.join(root, "appcache", "librarycache")
    for pat in (f"{gid}/library_600x900*.jpg", f"{gid}/*/library_600x900*.jpg", f"{gid}_library_600x900*.jpg",
                f"{gid}/header*.jpg", f"{gid}_header*.jpg"):
        found = sorted(glob.glob(os.path.join(lc, pat)))
        if found:
            return found[0]
    return ""


HORIZON_APPS = [
    ("Specsheet", "horizon-specsheet", "horizon-specsheet"),
    ("App Store", "horizon-appstore", "horizon-appstore"),
    ("Horizon Kinect", "horizon-kinect", "horizon-kinect"),
    ("Aggiornamenti", "horizon-update-gui", "horizon-update"),
    ("File", "dolphin", "system-file-manager"),
    ("Impostazioni", "systemsettings", "preferences-system"),
    ("Steam", "steam", "steam"),
]


def _icon_png(name):
    for size in ("256x256", "128x128", "64x64", "48x48"):
        for base in ("/usr/share/icons/hicolor", os.path.join(HOME, ".local/share/icons/hicolor")):
            p = os.path.join(base, size, "apps", name + ".png")
            if os.path.isfile(p):
                return p
    return ""


def horizon_apps():
    return [{"name": n, "exec": e, "icon": _icon_png(i)} for n, e, i in HORIZON_APPS if shutil.which(e.split()[0])]


def write_library():
    desktop = shlex.quote(wayvr_bin()) if wayvr_bin() else ""
    lib = {"games": vr_games(), "apps": horizon_apps(), "desktop": desktop}
    os.makedirs(DATA, exist_ok=True)
    tmp = LIBRARY + ".tmp"
    with open(tmp, "w") as f:
        json.dump(lib, f, ensure_ascii=False, indent=1)
    os.replace(tmp, LIBRARY)
    return lib


# ------------------------------------------------------------------ ALVR e SteamVR
def register_alvr_driver():
    """Registra il driver ALVR in SteamVR (vrpathreg), come fa la dashboard di ALVR."""
    svr, root = steamvr_dir(), alvr_root()
    if not svr or not root:
        return False
    reg = os.path.join(svr, "bin", "vrpathreg.sh")
    drv = os.path.join(root, "lib64", "alvr")
    if not os.path.isfile(reg):
        return False
    r = subprocess.run([reg, "adddriver", drv], capture_output=True, text=True, timeout=60)
    return r.returncode == 0


def alvr_request(obj, timeout=3):
    req = urllib.request.Request(ALVR_API, data=json.dumps(obj).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-ALVR": "true"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status == 200


def alvr_ready():
    try:
        return alvr_request("GetSession", timeout=1)
    except OSError:
        return False


def alvr_set(path, value):
    return alvr_request({"SetValues": [{"path": [{"Name": p} for p in path.split(".")], "value": value}]})


def alvr_clients():
    """Visori visti da ALVR: [{"hostname", "name", "trusted", "state"}] (da ~/.config/alvr/session.json)."""
    try:
        with open(ALVR_SESSION) as f:
            conns = json.load(f).get("client_connections", {})
    except (OSError, ValueError):
        return []
    out = []
    for host, c in conns.items():
        out.append({"hostname": host, "name": c.get("display_name") or host, "trusted": bool(c.get("trusted")),
                    "state": c.get("connection_state", "Disconnected")})
    return out


def alvr_trust(hostname):
    return alvr_request({"UpdateClientList": {"hostname": hostname, "action": "Trust"}})


def steamvr_running():
    try:
        return subprocess.run(["pgrep", "-x", "vrserver"], capture_output=True).returncode == 0
    except OSError:
        return False


def openxr_runtime_json():
    svr = steamvr_dir()
    p = os.path.join(svr, "steamxr_linux64.json") if svr else ""
    return p if p and os.path.isfile(p) else ""


def status():
    q = quest()
    return {"gpu": gpu(), "steam": steam_installed(), "steamvr": steamvr_dir() is not None,
            "components": {n: comp_ready(n) for n in components()}, "quest": q,
            "games": len(vr_games()), "steamvr_running": steamvr_running()}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        print(json.dumps(status(), indent=1, ensure_ascii=False))
    elif cmd == "download":
        for n in missing_components():
            print("scarico", n, flush=True)
            download(n, lambda name, d, t: None)
        print("componenti pronti:", ", ".join(components()))
    elif cmd == "library":
        print(json.dumps(write_library(), indent=1, ensure_ascii=False))
    elif cmd == "install-quest":
        q = quest()
        if q["state"] != "ready":
            sys.exit(f"Quest non pronto: {q['state']}")
        install_client(q["serial"])
        print("app ALVR installata sul", q.get("model") or "Quest")
    else:
        sys.exit(__doc__)
