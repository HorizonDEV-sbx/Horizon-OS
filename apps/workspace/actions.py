"""Le azioni che Horizon Workspace sa fare sul PC.

Solo un elenco fisso: azioni predefinite (musica, volume, sistema, Steam, Kinect), app installate
(file .desktop) e giochi Steam installati. Ogni azione diventa una lista di argomenti eseguita senza
shell; nessun testo arrivato dalla rete finisce mai in un comando. L'agente esegue solo le azioni che
l'utente ha pubblicato nell'app Horizon Workspace.

Con HORIZON_WORKSPACE_DEMO=1 (prove su Mac o nei test) le azioni vengono solo scritte nel registro e
app e giochi sono di esempio.
"""
import glob
import os
import re
import shutil
import subprocess
import time

DEMO = os.environ.get("HORIZON_WORKSPACE_DEMO") == "1"
HOME = os.path.expanduser("~")

# id, etichetta, simbolo (SF Symbols, per iPhone e Watch), gruppo, chiede conferma
BUILTIN = [
    ("media.playpause", "Play/Pausa", "playpause.fill", "Musica", False),
    ("media.previous", "Brano precedente", "backward.fill", "Musica", False),
    ("media.next", "Brano successivo", "forward.fill", "Musica", False),
    ("volume.down", "Volume −", "speaker.wave.1.fill", "Volume", False),
    ("volume.up", "Volume +", "speaker.wave.3.fill", "Volume", False),
    ("volume.mute", "Muto", "speaker.slash.fill", "Volume", False),
    ("steam.open", "Apri Steam", "gamecontroller.fill", "Giochi", False),
    ("steam.bigpicture", "Steam Big Picture", "tv.fill", "Giochi", False),
    ("kinect.open", "Horizon Kinect", "rectangle.on.rectangle", "Horizon", False),
    ("system.lock", "Blocca il PC", "lock.fill", "Sistema", False),
    ("system.suspend", "Sospendi", "moon.fill", "Sistema", True),
    ("system.reboot", "Riavvia", "arrow.clockwise", "Sistema", True),
    ("system.poweroff", "Spegni", "power", "Sistema", True),
]
BUILTIN_IDS = [b[0] for b in BUILTIN]

_APP_RE = re.compile(r"^app:[A-Za-z0-9._+-]{1,120}\.desktop$")
_STEAM_RE = re.compile(r"^steam:[0-9]{1,10}$")
_STEAM_SKIP = ("Proton", "Steam Linux Runtime", "Steamworks Common", "SteamVR", "Steam Audio")


class ActionError(Exception):
    pass


def _builtin_meta(b):
    return {"id": b[0], "label": b[1], "symbol": b[2], "group": b[3], "confirm": b[4]}


# ---------- app installate ----------

def _app_dirs():
    data = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local", "share"))
    dirs = [data] + os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    dirs += [os.path.join(HOME, ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    out = []
    for d in dirs:
        p = os.path.join(d, "applications")
        if p not in out and os.path.isdir(p):
            out.append(p)
    return out


def _parse_desktop(path):
    entry, section = {}, None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    section = line
                    continue
                if section != "[Desktop Entry]" or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                entry.setdefault(k.strip(), v.strip())
    except OSError:
        return None
    return entry


def installed_apps():
    """App che compaiono nel menu: [{id, label, symbol, group, path}] (la prima cartella vince, come XDG)."""
    if DEMO:
        return [{"id": f"app:{d}", "label": n, "symbol": "app.fill", "group": "App", "confirm": False}
                for d, n in (("org.kde.dolphin.desktop", "Dolphin"), ("firefox.desktop", "Firefox"),
                             ("org.kde.konsole.desktop", "Konsole"), ("discord.desktop", "Discord"))]
    seen, out = set(), []
    for d in _app_dirs():
        for path in sorted(glob.glob(os.path.join(d, "*.desktop"))):
            did = os.path.basename(path)
            if did in seen:
                continue
            seen.add(did)
            e = _parse_desktop(path)
            if not e or e.get("Type") != "Application" or e.get("NoDisplay") == "true" or e.get("Hidden") == "true":
                continue
            if not e.get("Exec") or did == "org.horizon.workspace.desktop":
                continue
            aid = "app:" + did
            if not _APP_RE.match(aid):
                continue
            out.append({"id": aid, "label": e.get("Name[it]") or e.get("Name") or did[:-8],
                        "symbol": "app.fill", "group": "App", "confirm": False, "path": path})
    out.sort(key=lambda a: a["label"].lower())
    return out


# ---------- giochi Steam ----------

def _steam_roots():
    return [p for p in (os.path.join(HOME, ".local/share/Steam"), os.path.join(HOME, ".steam/steam"),
                        os.path.join(HOME, ".var/app/com.valvesoftware.Steam/.local/share/Steam"))
            if os.path.isdir(p)]


def _vdf_values(text, key):
    return re.findall(r'"%s"\s+"([^"]*)"' % re.escape(key), text)


def steam_games():
    if DEMO:
        return [{"id": f"steam:{i}", "label": n, "symbol": "gamecontroller", "group": "Steam", "confirm": False}
                for i, n in ((570, "Dota 2"), (730, "Counter-Strike 2"), (1086940, "Baldur's Gate 3"))]
    libs = []
    for root in _steam_roots():
        real = os.path.realpath(root)
        if real not in libs:
            libs.append(real)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                for p in _vdf_values(f.read(), "path"):
                    p = os.path.realpath(p.replace("\\\\", "\\"))
                    if p not in libs:
                        libs.append(p)
        except OSError:
            pass
    games = {}
    for lib in libs:
        for acf in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            try:
                with open(acf, encoding="utf-8", errors="replace") as f:
                    t = f.read()
            except OSError:
                continue
            ids, names = _vdf_values(t, "appid"), _vdf_values(t, "name")
            if not ids or not names or not ids[0].isdigit() or any(s in names[0] for s in _STEAM_SKIP):
                continue
            games[ids[0]] = names[0]
    out = [{"id": f"steam:{i}", "label": n, "symbol": "gamecontroller", "group": "Steam", "confirm": False}
           for i, n in games.items()]
    out.sort(key=lambda a: a["label"].lower())
    return out


# ---------- catalogo ----------

def available():
    """Tutto quello che si può pubblicare, per l'app del PC."""
    return {"builtin": [_builtin_meta(b) for b in BUILTIN], "apps": [_strip(a) for a in installed_apps()],
            "games": steam_games()}


def _strip(a):
    return {k: v for k, v in a.items() if k != "path"}


def valid_id(aid):
    return isinstance(aid, str) and (aid in BUILTIN_IDS or bool(_APP_RE.match(aid)) or bool(_STEAM_RE.match(aid)))


def describe(ids):
    """Metadati delle azioni pubblicate, nell'ordine dato. Le app o i giochi disinstallati restano
    nell'elenco (con il loro id) ma segnati come non disponibili."""
    apps = {a["id"]: a for a in installed_apps()} if any(i.startswith("app:") for i in ids) else {}
    games = {g["id"]: g for g in steam_games()} if any(i.startswith("steam:") for i in ids) else {}
    builtin = {b[0]: _builtin_meta(b) for b in BUILTIN}
    out = []
    for i in ids:
        m = builtin.get(i) or apps.get(i) or games.get(i)
        if m:
            out.append(dict(_strip(m), available=True))
        elif valid_id(i):
            out.append({"id": i, "label": i.split(":", 1)[1].removesuffix(".desktop"), "symbol": "questionmark",
                        "group": "App" if i.startswith("app:") else "Steam", "confirm": False, "available": False})
    return out


# ---------- esecuzione ----------

def _spawn(argv):
    if DEMO:
        print("[demo] eseguirei:", argv, flush=True)
        return
    if not shutil.which(argv[0]):
        raise ActionError(f"manca il programma {argv[0]}")
    subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _run(argv, timeout=8):
    if DEMO:
        print("[demo] eseguirei:", argv, flush=True)
        return ""
    if not shutil.which(argv[0]):
        raise ActionError(f"manca il programma {argv[0]}")
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ActionError("il comando non ha risposto in tempo")
    if p.returncode != 0:
        raise ActionError((p.stderr or p.stdout or "comando non riuscito").strip().splitlines()[-1][:200])
    return p.stdout


_SINK = "@DEFAULT_AUDIO_SINK@"
_ARGV = {
    "media.playpause": ["playerctl", "play-pause"],
    "media.previous": ["playerctl", "previous"],
    "media.next": ["playerctl", "next"],
    "volume.up": ["wpctl", "set-volume", "-l", "1.0", _SINK, "5%+"],
    "volume.down": ["wpctl", "set-volume", _SINK, "5%-"],
    "volume.mute": ["wpctl", "set-mute", _SINK, "toggle"],
    "system.lock": ["loginctl", "lock-session"],
    "system.suspend": ["systemctl", "suspend"],
    "system.reboot": ["systemctl", "reboot"],
    "system.poweroff": ["systemctl", "poweroff"],
}
_MESSAGES = {
    "media.playpause": "Play/Pausa", "media.previous": "Brano precedente", "media.next": "Brano successivo",
    "volume.up": "Volume alzato", "volume.down": "Volume abbassato", "volume.mute": "Muto cambiato",
    "system.lock": "PC bloccato", "system.suspend": "PC in sospensione", "system.reboot": "Il PC si riavvia",
    "system.poweroff": "Il PC si spegne",
}


def execute(aid):
    """Esegue un'azione già controllata (valida e pubblicata). Restituisce un messaggio per l'utente."""
    if aid in ("system.suspend", "system.reboot", "system.poweroff"):
        # risponde prima al telefono, poi agisce
        argv = _ARGV[aid]
        if DEMO:
            print("[demo] eseguirei:", argv, flush=True)
        else:
            subprocess.Popen(["sh", "-c", 'sleep 1; exec "$@"', "sh"] + argv, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return _MESSAGES[aid]
    if aid in _ARGV:
        _run(_ARGV[aid])
        return _MESSAGES[aid]
    if aid == "steam.open":
        _open_url("steam://open/main")
        return "Steam si apre"
    if aid == "steam.bigpicture":
        _open_url("steam://open/bigpicture")
        return "Steam Big Picture si apre"
    if aid == "kinect.open":
        _spawn(["horizon-kinect"])
        return "Horizon Kinect si apre"
    if aid.startswith("steam:"):
        _open_url("steam://rungameid/" + aid[6:])
        name = next((g["label"] for g in steam_games() if g["id"] == aid), "il gioco")
        return f"Avvio {name}"
    if aid.startswith("app:"):
        app = next((a for a in installed_apps() if a["id"] == aid), None)
        if app is None:
            raise ActionError("questa app non è più installata")
        if DEMO:
            print("[demo] aprirei:", aid, flush=True)
        elif shutil.which("kioclient"):
            _spawn(["kioclient", "exec", app["path"]])
        elif shutil.which("gio"):
            _spawn(["gio", "launch", app["path"]])
        else:
            _spawn(["gtk-launch", aid[4:]])
        return f"{app['label']} si apre"
    raise ActionError("azione sconosciuta")


def _open_url(url):
    _spawn(["xdg-open", url])


# ---------- stato (musica e volume) ----------

_status_cache = (0.0, None)


def status():
    global _status_cache
    if time.time() - _status_cache[0] < 1.5:
        return _status_cache[1]
    st = {"playing": None, "volume": None}
    if DEMO:
        st = {"playing": {"status": "Playing", "artist": "Artista di prova", "title": "Brano di prova"},
              "volume": {"level": 40, "muted": False}}
    else:
        try:
            out = _run(["playerctl", "metadata", "--format", "{{status}}\t{{artist}}\t{{title}}"], timeout=3)
            parts = out.rstrip("\n").split("\t")
            if len(parts) == 3 and parts[0]:
                st["playing"] = {"status": parts[0], "artist": parts[1][:100], "title": parts[2][:150]}
        except ActionError:
            pass
        try:
            m = re.search(r"Volume:\s*([0-9.]+)(.*)", _run(["wpctl", "get-volume", _SINK], timeout=3))
            if m:
                st["volume"] = {"level": round(float(m.group(1)) * 100), "muted": "MUTED" in m.group(2)}
        except ActionError:
            pass
    _status_cache = (time.time(), st)
    return st
