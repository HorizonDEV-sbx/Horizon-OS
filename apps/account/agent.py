#!/usr/bin/env python3
"""horizon-account-agent — servizio utente di Horizon Account (Horizon OS 0.3.2).

Quando l'utente ha fatto l'accesso a Horizon Account:
- profilo: nome e foto dell'account diventano il nome e l'immagine dell'utente del PC (schermata di
  accesso, menu Start) tramite AccountsService, come fa Impostazioni → Utenti;
- impostazioni sincronizzate (se attive): tema dei colori, colore di accento, icone, puntatore e sfondo
  vanno sul server e arrivano agli altri PC dell'account. Vince l'ultima modifica (se cambiano su due PC
  nello stesso momento, quella del PC che la manda per ultimo); su un PC appena collegato vincono
  quelle dell'account;
- presenza: annuncia agli altri dispositivi dell'account i servizi accesi su questo PC (es. Horizon
  Kinect), che le app scrivono in $XDG_RUNTIME_DIR/horizon-account/presence/.

  agent.py            # servizio (systemd --user: horizon-account-agent.service)
  agent.py --once     # un giro solo (prove)
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(HERE, "..", "common", "python"))
import hzaccount as hza  # noqa: E402

CYCLE = 30                  # secondi tra un giro e l'altro
PROFILE_EVERY = 300
WALLPAPER_MAX = 4 * 1024 * 1024
SYNC_KEYS = ("plasma", "wallpaper")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def state_path():
    return os.path.join(hza.conf_dir(), "agent-state.json")


def data_dir():
    return os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "horizon-account")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ---------------------------------------------------------------- desktop (Plasma)

class PlasmaDesktop:
    """Legge e applica le impostazioni di Plasma con gli strumenti di KDE (kreadconfig6, plasma-apply-*)."""

    APPLETS = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")

    def _run(self, *cmd, timeout=30):
        if not shutil.which(cmd[0]) and not os.path.isfile(cmd[0]):
            return ""
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    def _read(self, file, group, key):
        return self._run("kreadconfig6", "--file", file, "--group", group, "--key", key)

    def read_plasma(self):
        return {"colorscheme": self._read("kdeglobals", "General", "ColorScheme"),
                "accent": self._read("kdeglobals", "General", "AccentColor"),
                "icons": self._read("kdeglobals", "Icons", "Theme"),
                "cursor": self._read("kcminputrc", "Mouse", "cursorTheme")}

    def apply_plasma(self, d):
        if d.get("colorscheme"):
            self._run("plasma-apply-colorscheme", d["colorscheme"])
        if d.get("accent"):
            rgb = [int(x) for x in d["accent"].split(",")[:3]] if "," in d["accent"] else None
            color = "#%02x%02x%02x" % tuple(rgb) if rgb else d["accent"]
            self._run("plasma-apply-colorscheme", "--accent-color", color)
        if d.get("icons"):
            helper = next((p for p in ("/usr/lib/x86_64-linux-gnu/libexec/plasma-changeicons",
                                       "/usr/libexec/plasma-changeicons") if os.path.isfile(p)), "")
            if helper:
                self._run(helper, d["icons"])
            else:
                self._run("kwriteconfig6", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme", d["icons"])
        if d.get("cursor"):
            self._run("plasma-apply-cursortheme", d["cursor"])

    def wallpaper_path(self):
        """Immagine dello sfondo del primo desktop (plasma-org.kde.plasma.desktop-appletsrc)."""
        try:
            with open(self.APPLETS, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            return ""
        group = ""
        for ln in lines:
            if ln.startswith("["):
                group = ln
            elif group.endswith("[Wallpaper][org.kde.image][General]") and ln.startswith("Image="):
                v = ln[6:].strip()
                return v[7:] if v.startswith("file://") else v
        return ""

    def apply_wallpaper(self, path):
        self._run("plasma-apply-wallpaperimage", path)

    def set_user(self, name, photo_path):
        """Nome e immagine dell'utente tramite AccountsService (polkit: change-own-user-data, senza password)."""
        user = os.environ.get("USER") or ""
        out = self._run("gdbus", "call", "--system", "--dest", "org.freedesktop.Accounts", "--object-path",
                        "/org/freedesktop/Accounts", "--method", "org.freedesktop.Accounts.FindUserByName", user)
        obj = out.split("'")[1] if "'" in out else ""
        if not obj:
            return False
        base = ["gdbus", "call", "--system", "--dest", "org.freedesktop.Accounts", "--object-path", obj, "--method"]
        if name is not None:
            self._run(*base, "org.freedesktop.Accounts.User.SetRealName", name)
        if photo_path is not None:
            self._run(*base, "org.freedesktop.Accounts.User.SetIconFile", photo_path)
        return True


class FakeDesktop:
    """Per le prove senza Plasma: le impostazioni stanno in un file JSON."""

    def __init__(self, path):
        self.path = path

    def _load(self):
        try:
            with open(self.path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save(self, d):
        with open(self.path, "w") as f:
            json.dump(d, f)

    def read_plasma(self):
        return self._load().get("plasma", {"colorscheme": "HorizonDark", "accent": "204,77,240", "icons": "breeze-dark",
                                           "cursor": "breeze_cursors"})

    def apply_plasma(self, d):
        s = self._load()
        s["plasma"] = d
        self._save(s)

    def wallpaper_path(self):
        return self._load().get("wallpaper", "")

    def apply_wallpaper(self, path):
        s = self._load()
        s["wallpaper"] = path
        self._save(s)

    def set_user(self, name, photo_path):
        s = self._load()
        if name is not None:
            s["realname"] = name
        if photo_path is not None:
            s["icon"] = photo_path
        self._save(s)
        return True


# ---------------------------------------------------------------- agente

class Agent:
    def __init__(self, desktop):
        self.desktop = desktop
        self.state = hza._read_json(state_path())
        self.last_profile = 0
        self.stamp = None

    def save(self):
        hza._write_json(state_path(), self.state)

    def cycle(self):
        stamp = hza.session_stamp()
        if stamp != self.stamp:          # accesso, uscita o cambio di account
            self.stamp = stamp
            s = hza.session()
            if s.get("device_id") != self.state.get("device_id"):
                self.state = {"device_id": s.get("device_id", "")}
                self.save()
                self.last_profile = 0
        if not hza.logged_in():
            return "fuori"
        done = []
        try:
            self.presence()
            done.append("presenza")
            if time.time() - self.last_profile > PROFILE_EVERY or hza.settings().get("profile_dirty"):
                self.profile()
                done.append("profilo")
            if hza.settings().get("sync", True):
                done += self.sync()
        except hza.AccountError as e:
            log("errore:", e.message)
            return "errore: " + e.message
        return ", ".join(done)

    # ---------- presenza ----------

    def presence(self):
        hza.publish_presence(hza.local_services())

    # ---------- profilo ----------

    def profile(self):
        self.last_profile = time.time()
        if hza.settings().get("profile_dirty"):
            hza.save_settings(profile_dirty=False)
        p = hza.profile()
        key = digest([p.get("name"), p.get("photo")])
        if key == self.state.get("profile"):
            return
        photo_path = None
        if p.get("photo"):
            raw = base64.b64decode(p["photo"])
            os.makedirs(data_dir(), exist_ok=True)
            photo_path = os.path.join(data_dir(), "photo")
            with open(photo_path, "wb") as f:
                f.write(raw)
            try:   # ~/.face.icon: la leggono alcune app di KDE anche senza AccountsService
                face = os.path.expanduser("~/.face.icon")
                if not os.path.exists(face) or os.path.islink(face):
                    if os.path.islink(face):
                        os.remove(face)
                    os.symlink(photo_path, face)
            except OSError:
                pass
        if self.desktop.set_user(p.get("name") or None, photo_path):
            log("profilo applicato:", p.get("name") or "(senza nome)", "con foto" if photo_path else "")
            self.state["profile"] = key
            self.save()

    # ---------- impostazioni sincronizzate ----------

    def snapshot(self):
        out = {"plasma": {k: v for k, v in self.desktop.read_plasma().items() if v}}
        wp = self.desktop.wallpaper_path()
        if wp and os.path.isfile(wp) and os.path.getsize(wp) <= WALLPAPER_MAX:
            with open(wp, "rb") as f:
                raw = f.read()
            out["wallpaper"] = {"name": os.path.basename(wp), "sha256": hashlib.sha256(raw).hexdigest(),
                                "_raw": raw}
        return out

    def sync(self):
        done = []
        local = self.snapshot()
        remote = {i["key"]: i for i in hza.sync_list()}
        pushed = self.state.setdefault("pushed", {})       # digest di quanto questo PC ha mandato o applicato
        seen = self.state.setdefault("seen", {})           # data dell'ultima versione del server già considerata
        me = hza.session().get("device_id")
        for key in SYNC_KEYS:
            item = local.get(key)
            lh = digest({k: v for k, v in item.items() if k != "_raw"}) if item else ""
            r = remote.get(key)
            newer = r and r["updated"] > seen.get(key, 0) and r.get("device") != me
            first = key not in pushed            # PC appena collegato: vincono le impostazioni dell'account
            if newer and (first or lh == pushed.get(key)):
                got = hza.sync_get(key)
                applied = self.apply(key, got["data"])
                seen[key] = got["updated"]
                if applied is not None:
                    pushed[key] = applied
                    done.append(f"{key} ricevuto")
            elif item and lh != pushed.get(key):
                data = {k: v for k, v in item.items() if k != "_raw"}
                if key == "wallpaper":
                    data["data"] = base64.b64encode(item["_raw"]).decode()
                # cambiata qui (anche se nel frattempo è cambiata altrove: vince chi la sta usando adesso)
                r2 = hza.sync_put(key, data)
                pushed[key], seen[key] = lh, r2["updated"]
                done.append(f"{key} inviato")
        self.save()
        return done

    def apply(self, key, data):
        """Applica un'impostazione ricevuta; restituisce il digest locale dopo l'applicazione."""
        if not isinstance(data, dict):
            return None
        if key == "plasma":
            clean = {k: str(v) for k, v in data.items() if k in ("colorscheme", "accent", "icons", "cursor") and v}
            self.desktop.apply_plasma(clean)
            log("impostazioni ricevute:", clean)
            return digest(clean)
        if key == "wallpaper" and data.get("data"):
            raw = base64.b64decode(data["data"])
            sha = hashlib.sha256(raw).hexdigest()
            if sha != data.get("sha256"):
                return None
            name = os.path.basename(str(data.get("name") or "sfondo.jpg")) or "sfondo.jpg"
            d = os.path.join(data_dir(), "sfondi")
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, f"{sha[:12]}-{name}")
            with open(path, "wb") as f:
                f.write(raw)
            self.desktop.apply_wallpaper(path)
            log("sfondo ricevuto:", name)
            return digest({"name": os.path.basename(path), "sha256": sha})
        return None


def main():
    ap = argparse.ArgumentParser(description="Servizio di Horizon Account")
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    fake = os.environ.get("HORIZON_ACCOUNT_FAKE_DESKTOP")
    agent = Agent(FakeDesktop(fake) if fake else PlasmaDesktop())
    if args.once:
        print(agent.cycle())
        return
    log("Horizon Account agent", hza.VERSION)
    wake = os.path.join(hza.runtime_dir(), "wake")
    last_wake = None
    while True:
        try:
            r = agent.cycle()
            if r and r not in ("fuori", "presenza"):
                log(r)
        except Exception as e:  # noqa: BLE001 — il servizio non deve fermarsi per un errore imprevisto
            log("errore imprevisto:", repr(e))
        # dorme CYCLE secondi, ma si sveglia subito se un'app annuncia un servizio o si accede/esce
        end = time.time() + CYCLE
        stamp = hza.session_stamp()
        while time.time() < end:
            time.sleep(1)
            try:
                w = os.path.getmtime(wake)
            except OSError:
                w = None
            if w != last_wake or hza.session_stamp() != stamp:
                last_wake = w
                break


if __name__ == "__main__":
    threading.current_thread().name = "agent"
    main()
