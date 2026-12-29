#!/usr/bin/env python3
"""Aggiornamenti di Horizon OS da ISO di aggiornamento (offline, firmate).

  horizon-update status [--json]              versione installata e cronologia
  horizon-update scan [--json]                cerca le ISO nelle cartelle note (vedi SEARCH_DIRS)
  horizon-update info FILE.iso [--json]       legge e verifica una ISO senza installarla
  sudo horizon-update apply FILE.iso          installa (stampa PROGRESS/DONE/ERROR per l'app)
  horizon-update notify                       notifica sul desktop se c'è un aggiornamento nuovo
  sudo horizon-update auto                    aggiornamenti automatici (servizio di sistema, una volta al giorno)
  sudo horizon-update auto-config CHIAVE=VALORE  enabled=true|false, apps=true|false
  horizon-update auto-status [--json]         impostazioni e ultimo aggiornamento automatico

Formato della ISO (generata da build/stages/97-update-iso.sh):
  /horizon-update.json   versione, versione minima di partenza, note, pacchetti da installare/rimuovere
  /SHA256SUMS            hash di tutti gli altri file
  /SHA256SUMS.sig        firma Ed25519 di SHA256SUMS (chiave pubblica: KEY)
  /repo/                 repository APT (pacchetti .deb + Packages.gz)
  /scripts/post-update   script eseguito come root dopo i pacchetti
  /tools/horizon-update  copia di questo programma (per aggiornare versioni senza l'app)
Il volume ha application ID "HORIZON-OS-UPDATE <versione> FROM <minima>": la ricerca legge solo
quello (settore 16), senza montare nulla.
"""
import argparse
import contextlib
import datetime
import fcntl
import glob
import hashlib
import json
import os
import pwd
import re
import shutil
import signal
import subprocess
import sys
import tempfile

KEY = "/usr/share/horizon/keys/horizon-update.pub"
STATE = "/var/lib/horizon"
HISTORY = f"{STATE}/update-history.jsonl"
PENDING = f"{STATE}/update-pending"             # versione di un aggiornamento cominciato e non finito
LOG = "/var/log/horizon/update.log"
WORKDIR = "/run/horizon-update"
APP_ID = "HORIZON-OS-UPDATE"
SECTOR = 2048
ENV = {**os.environ, "DEBIAN_FRONTEND": "noninteractive", "LC_ALL": "C", "LANG": "C",
       "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}


# ------------------------------------------------------------------ versioni
def vtuple(v):
    """'0.2.0' -> (0, 2, 0); '0.2.1-test' -> (0, 2, 1, -1, 'test') (una pre-release viene prima)."""
    m = re.match(r"^(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.]+))?$", (v or "").strip())
    if not m:
        return (0,)
    nums = tuple(int(x) for x in m.group(1).split("."))
    nums += (0,) * (3 - len(nums))
    return nums + ((-1, m.group(2)) if m.group(2) else (0,))


def current_version(root="/"):
    for path in ("etc/os-release", "usr/lib/os-release"):
        try:
            for line in open(os.path.join(root, path), encoding="utf-8"):
                if line.startswith("VERSION_ID="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
    return "0"


# ------------------------------------------------------------------ lettura ISO senza montarla
def _read(f, lba, size):
    f.seek(lba * SECTOR)
    return f.read(size)


def iso_header(path):
    """(volume_id, application_id) dal Primary Volume Descriptor, o None se non è una ISO."""
    try:
        with open(path, "rb") as f:
            pvd = _read(f, 16, SECTOR)
    except OSError:
        return None
    if len(pvd) < SECTOR or pvd[0] != 1 or pvd[1:6] != b"CD001":
        return None
    return pvd[40:72].decode("ascii", "replace").strip(), pvd[574:702].decode("ascii", "replace").strip()


INSTALL_ISO_HINT = ("questa è la ISO di installazione di Horizon OS, non quella di aggiornamento: "
                    "usa il file horizon-update-VERSIONE-amd64.iso (pochi MB), che si trova "
                    "nella cartella \"updates\" accanto alla ISO di installazione")


def not_update_reason(path):
    """Perché il file non è una ISO di aggiornamento (testo per l'utente)."""
    hdr = iso_header(path)
    if hdr is None:
        return "il file non è un'immagine ISO"
    if hdr[0].upper().startswith("HORIZON"):
        return INSTALL_ISO_HINT
    return "non è una ISO di aggiornamento di Horizon OS"


def parse_app_id(app_id):
    m = re.match(rf"^{APP_ID} (\S+) FROM (\S+)", app_id or "")
    # ISO9660 salva l'application ID in maiuscolo: "0.2.1-TEST" -> "0.2.1-test"
    return (m.group(1).lower(), m.group(2).lower()) if m else None


def iso_files(path, names):
    """Legge alcuni file della radice della ISO (albero Joliet, poi ISO9660) -> {nome: bytes}."""
    out = {}
    with open(path, "rb") as f:
        roots = []
        for lba in range(16, 32):
            vd = _read(f, lba, SECTOR)
            if len(vd) < SECTOR or vd[1:6] != b"CD001" or vd[0] == 255:
                break
            joliet = vd[0] == 2 and vd[88:91] in (b"%/@", b"%/C", b"%/E")
            if vd[0] == 1 or joliet:
                rec = vd[156:190]
                roots.append((joliet, int.from_bytes(rec[2:6], "little"), int.from_bytes(rec[10:14], "little")))
        roots.sort(key=lambda r: not r[0])          # Joliet per primo: nomi completi
        for joliet, lba, size in roots:
            data, i = _read(f, lba, size), 0
            while i < len(data):
                ln = data[i]
                if ln == 0:                          # i record non attraversano i settori
                    i = (i // SECTOR + 1) * SECTOR
                    continue
                rec = data[i:i + ln]
                nl = rec[32]
                raw = rec[33:33 + nl]
                name = raw.decode("utf-16-be", "replace") if joliet else raw.decode("ascii", "replace")
                name = name.split(";")[0].rstrip(".").lower()
                if name in names and name not in out and not rec[25] & 2:
                    out[name] = _read(f, int.from_bytes(rec[2:6], "little"), int.from_bytes(rec[10:14], "little"))
                i += ln
            if len(out) == len(names):
                break
    return out


def verify_signature(sums, sig, key=None):
    """True se sig è una firma Ed25519 valida di sums con la chiave pubblica di Horizon."""
    key = key or KEY
    if not (os.path.exists(key) and shutil.which("openssl")):
        return False
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "sums"), os.path.join(d, "sig")
        open(a, "wb").write(sums)
        open(b, "wb").write(sig)
        p = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", key, "-rawin",
                            "-in", a, "-sigfile", b], capture_output=True)
        return p.returncode == 0


def parse_sums(text):
    sums = {}
    for line in text.splitlines():
        m = re.match(r"^([0-9a-f]{64}) [ *](?:\./)?(.+)$", line.strip())
        if m:
            sums[m.group(2)] = m.group(1)
    return sums


def describe(path, deep=True):
    """Informazioni su una ISO di aggiornamento (o None se non lo è)."""
    hdr = iso_header(path)
    ids = parse_app_id(hdr[1]) if hdr else None
    if not ids:
        return None
    version, minimum = ids
    cur = current_version()
    info = {"path": path, "file": os.path.basename(path), "dir": os.path.dirname(path),
            "size": os.path.getsize(path), "version": version, "min_version": minimum,
            "current": cur, "notes": [], "date": "", "verified": None}
    if vtuple(version) <= vtuple(cur) and not unfinished(version, cur):
        info["state"] = "installed"
    elif vtuple(cur) < vtuple(minimum):
        info["state"] = "incompatible"
    else:
        info["state"] = "available"
    if deep:
        try:
            files = iso_files(path, {"horizon-update.json", "sha256sums", "sha256sums.sig"})
            man = json.loads(files["horizon-update.json"])
            info.update({k: man.get(k, info.get(k)) for k in ("notes", "date", "packages", "kernel", "title")})
            sums = parse_sums(files["sha256sums"].decode())
            ok_manifest = sums.get("horizon-update.json") == hashlib.sha256(files["horizon-update.json"]).hexdigest()
            info["verified"] = ok_manifest and verify_signature(files["sha256sums"], files["sha256sums.sig"])
        except (KeyError, ValueError, OSError):
            info["verified"] = False
    return info


# ------------------------------------------------------------------ dove cercare
def user_home():
    """La home dell'utente anche quando giriamo come root tramite pkexec/sudo."""
    uid = os.environ.get("PKEXEC_UID") or os.environ.get("SUDO_UID")
    if uid:
        try:
            return pwd.getpwuid(int(uid)).pw_dir, pwd.getpwuid(int(uid)).pw_name
        except (KeyError, ValueError):
            pass
    return os.path.expanduser("~"), pwd.getpwuid(os.getuid()).pw_name


def xdg_download(home):
    try:
        for line in open(os.path.join(home, ".config", "user-dirs.dirs"), encoding="utf-8"):
            m = re.match(r'XDG_DOWNLOAD_DIR="(.+)"', line.strip())
            if m:
                return m.group(1).replace("$HOME", home)
    except OSError:
        pass
    return None


def search_dirs():
    """Cartelle in cui l'app cerca le ISO di aggiornamento, nell'ordine."""
    home, user = user_home()
    dirs = [os.path.join(home, "Aggiornamenti")]
    for d in (xdg_download(home), os.path.join(home, "Scaricati"), os.path.join(home, "Downloads")):
        if d and d not in dirs:
            dirs.append(d)                       # LocalSend salva qui i file ricevuti
    for base in (f"/media/{user}", f"/run/media/{user}"):  # chiavette USB (e la loro cartella Aggiornamenti)
        for m in sorted(glob.glob(os.path.join(base, "*"))):
            dirs += [m, os.path.join(m, "Aggiornamenti")]
    dirs.append(os.path.join(STATE, "updates"))
    return dirs


def scan(deep=True):
    found, seen = [], set()
    for d in search_dirs():
        for p in sorted(glob.glob(os.path.join(glob.escape(d), "*.[iI][sS][oO]"))):
            rp = os.path.realpath(p)
            if rp in seen or not os.path.isfile(rp):
                continue
            seen.add(rp)
            info = describe(p, deep)
            if info:
                found.append(info)
    found.sort(key=lambda i: vtuple(i["version"]), reverse=True)
    return found


def history():
    runs = []
    try:
        for line in open(HISTORY, encoding="utf-8"):
            try:
                runs.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return list(reversed(runs))


def unfinished(version, cur):
    """L'aggiornamento a questa versione è rimasto a metà (corrente mancata, errore)? Il sistema può già dire di essere
    alla versione nuova, ma vanno finiti i pacchetti: si può rifare."""
    if version != cur:
        return False
    try:
        with open(PENDING, encoding="utf-8") as f:
            if f.read().strip() == version:
                return True
    except OSError:
        pass
    runs = [h for h in history() if h.get("to") == version]      # interrotto con una versione che non lasciava il segno
    return bool(runs) and not runs[0].get("ok")


# ------------------------------------------------------------------ installazione (root)
class Fail(Exception):
    pass


def say(*parts):
    print(*parts, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {' '.join(str(p) for p in parts)}\n")
    except OSError:
        pass


def progress(pct, msg):
    say("PROGRESS", int(pct), msg)


def sh(cmd, check=True, **kw):
    p = subprocess.run(cmd, env=ENV, capture_output=True, text=True, **kw)
    if check and p.returncode != 0:
        tail = (p.stderr or p.stdout).strip().splitlines()
        raise Fail(f"{cmd[0]}: {tail[-1] if tail else 'errore ' + str(p.returncode)}")
    return p


def apt_opts(lists):
    return ["-o", f"Dir::Etc::SourceList={WORKDIR}/sources.list",
            "-o", f"Dir::Etc::SourceParts={WORKDIR}/sources.list.d",
            "-o", f"Dir::State::Lists={lists}",
            "-o", "Dir::Cache::pkgcache=", "-o", "Dir::Cache::srcpkgcache=",
            "-o", "APT::Get::List-Cleanup=false",
            "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold",
            "-o", "APT::Install-Recommends=false"]


def apt_run(args, opts, base, span, label):
    """apt-get con APT::Status-Fd per la barra di avanzamento."""
    r, w = os.pipe()
    cmd = ["apt-get", "-y", "-q", "-o", f"APT::Status-Fd={w}"] + opts + args
    p = subprocess.Popen(cmd, env=ENV, pass_fds=(w,), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    os.close(w)
    with os.fdopen(r) as status:
        for line in status:
            f = line.strip().split(":", 3)
            if len(f) == 4 and f[0] == "pmstatus":
                progress(base + float(f[2]) * span / 100, f"{label}: {f[3]}")
    out = p.stdout.read()
    with open(LOG, "a", encoding="utf-8") as lf:
        lf.write(out)
    if p.wait() != 0:
        errs = [l for l in out.splitlines() if l.startswith(("E:", "dpkg:"))]
        raise Fail(errs[-1] if errs else f"apt-get {args[0]} non riuscito")


def simulate(args, opts):
    out = sh(["apt-get", "-s", "-q"] + opts + args).stdout
    removes = re.findall(r"^Remv (\S+)", out, re.M)
    changes = len(re.findall(r"^(Inst|Remv) ", out, re.M))
    return removes, changes


def verify_tree(mnt, trust_iso_key):
    sums_raw = open(os.path.join(mnt, "SHA256SUMS"), "rb").read()
    sig = open(os.path.join(mnt, "SHA256SUMS.sig"), "rb").read()
    key = KEY
    if not os.path.exists(key):
        if not trust_iso_key:
            raise Fail("questo sistema non ha la chiave degli aggiornamenti: usa --trust-iso-key "
                       "solo con ISO generate da te (vedi docs/UPDATES.md)")
        key = os.path.join(mnt, "tools", "horizon-update.pub")
        say("ATTENZIONE: firma verificata con la chiave contenuta nella ISO (--trust-iso-key)")
    if not shutil.which("openssl"):
        if not trust_iso_key:
            raise Fail("openssl non disponibile: impossibile verificare la firma")
        say("ATTENZIONE: openssl assente, controllo solo gli hash (--trust-iso-key)")
    elif not verify_signature(sums_raw, sig, key):
        raise Fail("firma non valida: la ISO non è stata creata da Horizon OS o è stata modificata")
    sums = parse_sums(sums_raw.decode())
    present = set()
    for dp, _dn, fn in os.walk(mnt):
        for n in fn:
            rel = os.path.relpath(os.path.join(dp, n), mnt)
            if rel not in ("SHA256SUMS", "SHA256SUMS.sig", "boot.catalog"):
                present.add(rel)
    extra = present - set(sums)
    if extra:
        raise Fail(f"file non firmati nella ISO: {', '.join(sorted(extra)[:3])}")
    total = sum(os.path.getsize(os.path.join(mnt, r)) for r in sums if os.path.exists(os.path.join(mnt, r))) or 1
    done = 0
    for rel, want in sums.items():
        p = os.path.join(mnt, rel)
        if not os.path.isfile(p):
            raise Fail(f"file mancante nella ISO: {rel}")
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
                done += len(chunk)
                progress(3 + 22 * done / total, "Verifica dell'integrità")
        if h.hexdigest() != want:
            raise Fail(f"file danneggiato: {rel} (copia di nuovo la ISO)")


STAGING = f"{STATE}/staging"
LOCK = "/run/horizon-update.lock"


def _private_copy(path):
    """Copia la ISO in /var/lib/horizon/staging (0700, root) e restituisce il percorso della copia."""
    os.makedirs(STATE, exist_ok=True)
    shutil.rmtree(STAGING, ignore_errors=True)
    os.makedirs(STAGING, mode=0o700)
    os.chmod(STAGING, 0o700)
    dst = os.path.join(STAGING, "update.iso")
    # O_NOFOLLOW: il file aperto è quello indicato, non un collegamento cambiato nel frattempo
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as src, open(dst, "wb") as out:
        if not os.path.isfile(path) or os.fstat(src.fileno()).st_size > 4 << 30:
            raise Fail("file non valido")
        shutil.copyfileobj(src, out, 1 << 20)
    os.chmod(dst, 0o600)
    return dst


@contextlib.contextmanager
def single(lock=LOCK):
    """Un aggiornamento alla volta: il secondo (per esempio quello automatico mentre si aggiorna a mano) toglierebbe
    la copia della ISO e la cartella di lavoro al primo, lasciando i pacchetti a metà (fino alla 1.0.1)."""
    fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)     # non passa ai processi figli: si libera quando finiamo
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Fail("un altro aggiornamento è già in corso: aspetta che finisca")
        yield
    finally:
        os.close(fd)


def apply(path, force=False, trust_iso_key=False):
    if os.geteuid() != 0:
        raise Fail("servono i privilegi di amministratore")
    with single():
        _apply(path, force, trust_iso_key)


def _apply(path, force, trust_iso_key):
    path = os.path.realpath(path)
    if not (os.path.isfile(path) and path.lower().endswith(".iso")):
        raise Fail("file non valido")
    # Sicurezza: la ISO sta in una cartella dell'utente, che potrebbe cambiarla dopo la verifica della
    # firma. Si lavora su una copia in una cartella accessibile solo a root (0.2.7).
    origin = path
    path = _private_copy(path)
    hdr = iso_header(path)
    ids = parse_app_id(hdr[1]) if hdr else None
    if not ids:
        raise Fail(not_update_reason(path))
    cur = current_version()
    if vtuple(ids[0]) <= vtuple(cur) and not force and not unfinished(ids[0], cur):
        raise Fail(f"Horizon OS {ids[0]} è già installato (versione attuale {cur})")
    if vtuple(cur) < vtuple(ids[1]):
        raise Fail(f"questo aggiornamento richiede almeno la versione {ids[1]} (attuale {cur})")

    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    say(f"=== aggiornamento {cur} -> {ids[0]} da {origin}")
    # Un aggiornamento interrotto a metà è peggio di uno lento: ignoriamo la chiusura dell'app
    for s in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(s, signal.SIG_IGN)

    mnt = os.path.join(WORKDIR, "iso")
    lists = os.path.join(WORKDIR, "lists")
    shutil.rmtree(WORKDIR, ignore_errors=True) if not os.path.ismount(mnt) else None
    os.makedirs(mnt, exist_ok=True)
    os.makedirs(os.path.join(lists, "partial"), exist_ok=True)
    os.makedirs(os.path.join(WORKDIR, "sources.list.d"), exist_ok=True)
    started = datetime.datetime.now().isoformat(timespec="seconds")
    progress(1, "Apertura della ISO")
    if os.path.ismount(mnt):
        sh(["umount", mnt], check=False)
    sh(["mount", "-o", "loop,ro,nodev,nosuid", path, mnt])
    try:
        verify_tree(mnt, trust_iso_key)
        man = json.load(open(os.path.join(mnt, "horizon-update.json"), encoding="utf-8"))
        if str(man.get("version", "")).lower() != ids[0]:
            raise Fail("intestazione e contenuto della ISO non corrispondono")
        with open(os.path.join(WORKDIR, "sources.list"), "w") as f:
            f.write(f"deb [trusted=yes] file:{mnt}/repo ./\n")   # integrità già verificata con la firma
        opts = apt_opts(lists)

        progress(26, "Preparazione dei pacchetti")
        if shutil.which("fuser") and subprocess.run(["fuser", "/var/lib/dpkg/lock-frontend"],
                                                    capture_output=True).returncode == 0:
            raise Fail("un altro programma sta installando software: riprova fra qualche minuto")
        sh(["dpkg", "--configure", "-a"], check=False)
        sh(["apt-get", "-q", "update"] + opts)

        allowed = set(man.get("remove", []))
        with open(PENDING, "w", encoding="utf-8") as f:
            f.write(ids[0] + "\n")
        os.chmod(PENDING, 0o644)
        # Resti di un aggiornamento interrotto: prima si finisce quello, altrimenti APT rifiuta tutto il resto
        if sh(["dpkg", "--audit"], check=False).stdout.strip() or sh(["apt-get", "check"] + opts, check=False).returncode != 0:
            fix = ["--fix-broken", "install"]
            bad = [p for p in simulate(fix, opts)[0] if p not in allowed]
            if bad:
                raise Fail("la riparazione rimuoverebbe pacchetti installati: " + ", ".join(sorted(set(bad))[:8]))
            apt_run(fix, opts, 26, 2, "Riparazione dell'aggiornamento interrotto")

        installed = set(sh(["dpkg-query", "-W", "-f=${Package}\\n"]).stdout.split())
        want = [p for p in man.get("install", []) if p not in installed]
        core = man.get("core_package")
        if core:
            want.append(core)
        removes = []
        for args in (["dist-upgrade"], ["install"] + want if want else None):
            if args:
                r, _ = simulate(args, opts)
                removes += [p for p in r if p not in allowed]
        if removes:
            raise Fail("l'aggiornamento rimuoverebbe pacchetti installati: " + ", ".join(sorted(set(removes))[:8]))

        apt_run(["dist-upgrade"], opts, 28, 42, "Aggiornamento")
        if want:
            apt_run(["install"] + want, opts, 70, 15, "Nuovi componenti")
        gone = [p for p in man.get("remove", []) if p in installed]
        if gone:
            apt_run(["purge"] + gone, opts, 85, 4, "Rimozione")

        post = os.path.join(mnt, "scripts", "post-update")
        if os.path.exists(post):
            progress(90, "Configurazione finale (avvio e driver)")
            p = subprocess.run(["bash", post, ids[0]], env=ENV, capture_output=True, text=True)
            with open(LOG, "a", encoding="utf-8") as lf:
                lf.write(p.stdout + p.stderr)
            if p.returncode != 0:
                raise Fail("configurazione finale non riuscita (dettagli in " + LOG + ")")
        new = current_version()
        os.makedirs(STATE, exist_ok=True)
        with open(HISTORY, "a", encoding="utf-8") as f:
            f.write(json.dumps({"date": started, "from": cur, "to": new, "file": os.path.basename(path),
                                "ok": True}, ensure_ascii=False) + "\n")
        if os.path.exists(PENDING):
            os.remove(PENDING)
        open("/run/reboot-required", "w").write("*** Riavvio necessario per completare l'aggiornamento ***\n")
        say(f"=== completato: ora Horizon OS {new}")
    except Fail as e:
        os.makedirs(STATE, exist_ok=True)
        with open(HISTORY, "a", encoding="utf-8") as f:
            f.write(json.dumps({"date": started, "from": cur, "to": ids[0], "file": os.path.basename(path),
                                "ok": False, "error": str(e)}, ensure_ascii=False) + "\n")
        raise
    finally:
        subprocess.run(["umount", mnt], capture_output=True)
        shutil.rmtree(WORKDIR, ignore_errors=True)


# ------------------------------------------------------------------ notifica sul desktop (utente)
def notify():
    avail = [i for i in scan(deep=False) if i["state"] == "available"]
    if not avail:
        return 0
    best = avail[0]
    state_dir = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "horizon")
    mark = os.path.join(state_dir, "update-notified")
    key = f"{best['version']} {best['path']}"
    try:
        if open(mark).read().strip() == key:
            return 0
    except OSError:
        pass
    os.makedirs(state_dir, exist_ok=True)
    open(mark, "w").write(key + "\n")
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        return 0
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    loop = GLib.MainLoop()
    nid = bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                        "org.freedesktop.Notifications", "Notify",
                        GLib.Variant("(susssasa{sv}i)", ("Aggiornamenti", 0, "horizon-update",
                                     f"Horizon OS {best['version']} disponibile",
                                     f"Trovato {best['file']}. Apri Aggiornamenti per installarlo.",
                                     ["default", "Apri", "open", "Apri Aggiornamenti"],
                                     {"desktop-entry": GLib.Variant("s", "org.horizon.update")}, 0)),
                        GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None).unpack()[0]

    def on_signal(_c, _s, _p, _i, name, params):
        if name == "ActionInvoked" and params[0] == nid:
            subprocess.Popen(["horizon-update-gui"], start_new_session=True)
            loop.quit()
        elif name == "NotificationClosed" and params[0] == nid:
            loop.quit()
    bus.signal_subscribe(None, "org.freedesktop.Notifications", None, "/org/freedesktop/Notifications",
                         None, Gio.DBusSignalFlags.NONE, on_signal)
    GLib.timeout_add_seconds(600, loop.quit)
    loop.run()
    return 0


# ------------------------------------------------------------------ aggiornamenti via Internet
# Le ISO di aggiornamento si pubblicano come file (asset) delle release GitHub del progetto: basta
# trascinarle nella pagina della release. Il PC scarica la più recente in ~/Aggiornamenti; da lì segue
# la strada di sempre (firma Ed25519 verificata prima di installare: GitHub non deve essere fidato).
ONLINE_CONF = ("/etc/horizon/update-online.conf", "~/.config/horizon/update-online.conf")
DEFAULT_REPO = "HorizonDEV-sbx/Horizon-OS"
ASSET_RE = re.compile(r"^horizon-update-([0-9][0-9A-Za-z.~+-]*?)-amd64\.iso$")


def online_config():
    """enabled=true|false, repo=proprietario/nome (il file dell'utente vince su quello di sistema)."""
    cfg = {"enabled": "true", "repo": DEFAULT_REPO}
    home, _ = user_home()
    for path in ONLINE_CONF:
        path = path.replace("~", home, 1)
        try:
            for line in open(path, encoding="utf-8"):
                k, sep, v = line.partition("=")
                if sep and not k.strip().startswith("#"):
                    cfg[k.strip()] = v.strip()
        except OSError:
            pass
    cfg["enabled"] = cfg["enabled"].lower() not in ("false", "no", "0", "off")
    return cfg


def _get(url, timeout=30):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "horizon-update",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def check_online():
    """ISO di aggiornamento pubblicate nelle release (non bozze né pre-release), dalla più recente."""
    cfg = online_config()
    with _get(f"https://api.github.com/repos/{cfg['repo']}/releases?per_page=30") as r:
        releases = json.load(r)
    out = []
    for rel in releases:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        assets = {a["name"]: a for a in rel.get("assets", [])}
        for name, a in assets.items():
            m = ASSET_RE.match(name)
            if m:
                sha = assets.get(name + ".sha256")
                out.append({"version": m.group(1).lower(), "name": name, "size": a["size"],
                            "url": a["browser_download_url"], "sha_url": sha["browser_download_url"] if sha else "",
                            "release": rel.get("tag_name", ""), "notes": rel.get("body") or ""})
    out.sort(key=lambda i: vtuple(i["version"]), reverse=True)
    return out


def fetch(dest=None):
    """Scarica in ~/Aggiornamenti (o in dest) la versione più recente pubblicata, se è più nuova di quella
    installata. Restituisce il percorso della ISO (anche se c'era già) oppure None."""
    cur = current_version()
    newer = [i for i in check_online() if vtuple(i["version"]) > vtuple(cur)]
    if not newer:
        return None
    best = newer[0]
    if dest is None:
        home, _ = user_home()
        dest = os.path.join(home, "Aggiornamenti")
    os.makedirs(dest, exist_ok=True)
    target = os.path.join(dest, best["name"])
    if os.path.isfile(target) and os.path.getsize(target) == best["size"] and describe(target, deep=False):
        return target
    want = ""
    if best["sha_url"]:
        with _get(best["sha_url"]) as r:
            want = r.read().decode("utf-8", "replace").split()[0].lower()
    part = target + ".part"            # non è una .iso: l'app e la notifica la ignorano finché non è completa
    h, done = hashlib.sha256(), 0
    try:
        with _get(best["url"], timeout=60) as r, open(part, "wb") as f:
            for chunk in iter(lambda: r.read(1 << 16), b""):
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                progress(100 * done / max(1, best["size"]), f"Download di {best['name']}")
        if done != best["size"] or (want and h.hexdigest() != want):
            raise Fail("download incompleto o danneggiato: riprova")
        os.replace(part, target)
    finally:
        if os.path.exists(part):
            os.remove(part)
    if not describe(target, deep=False):
        os.remove(target)
        raise Fail(f"{best['name']} non è una ISO di aggiornamento valida")
    return target


# ------------------------------------------------------------------ aggiornamenti automatici (root)
# horizon-update-auto.timer (sistema) lo avvia una volta al giorno, solo con il PC collegato alla
# corrente: scarica e installa le nuove versioni di Horizon OS (sempre verificate con la firma) e,
# se apps=true, aggiorna anche i programmi (APT) e le app Flatpak. Poi avvisa gli utenti collegati.
AUTO_CONF = "/etc/horizon/update-auto.conf"
AUTO_STATE = f"{STATE}/auto-update.json"
AUTO_DIR = f"{STATE}/updates"


def auto_config():
    cfg = {"enabled": True, "apps": True}
    try:
        for line in open(AUTO_CONF, encoding="utf-8"):
            k, sep, v = line.partition("=")
            if sep and k.strip() in cfg:
                cfg[k.strip()] = v.strip().lower() not in ("false", "no", "0", "off")
    except OSError:
        pass
    return cfg


def set_auto_config(pairs):
    cfg = auto_config()
    for p in pairs:
        k, sep, v = p.partition("=")
        if not sep or k not in cfg:
            raise Fail(f"impostazione sconosciuta: {p}")
        cfg[k] = v.lower() in ("true", "yes", "1", "on")
    os.makedirs(os.path.dirname(AUTO_CONF), exist_ok=True)
    with open(AUTO_CONF, "w", encoding="utf-8") as f:
        f.write("# Horizon OS: aggiornamenti automatici (si cambia dall'app Aggiornamenti)\n")
        for k, v in cfg.items():
            f.write(f"{k}={'true' if v else 'false'}\n")
    return cfg


def auto_status():
    st = {}
    try:
        st = json.load(open(AUTO_STATE, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {"config": auto_config(), "last": st}


def desktop_users():
    """Utenti con una sessione grafica aperta: (nome, uid)."""
    out = []
    for d in glob.glob("/run/user/[0-9]*"):
        uid = int(os.path.basename(d))
        if uid >= 1000 and os.path.exists(os.path.join(d, "bus")):
            try:
                out.append((pwd.getpwuid(uid).pw_name, uid))
            except KeyError:
                pass
    return out


def tell_users(title, body):
    for name, uid in desktop_users():
        subprocess.run(["runuser", "-u", name, "--", "env", f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus",
                        f"XDG_RUNTIME_DIR=/run/user/{uid}", sys.executable, os.path.abspath(__file__),
                        "message", title, body], capture_output=True, timeout=60)


def message(title, body):
    """Notifica semplice sul desktop (eseguita come utente)."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                      "org.freedesktop.Notifications", "Notify",
                      GLib.Variant("(susssasa{sv}i)", ("Aggiornamenti", 0, "horizon-update", title, body, [],
                                   {"desktop-entry": GLib.Variant("s", "org.horizon.update")}, -1)),
                      GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None)
    except Exception:  # noqa: BLE001 — senza sessione grafica non c'è nessuno da avvisare
        return 1
    return 0


def _apps_update():
    """APT (solo se non rimuove nulla) e Flatpak. Restituisce quanti pacchetti/app sono stati aggiornati."""
    n = 0
    if shutil.which("fuser") and subprocess.run(["fuser", "/var/lib/dpkg/lock-frontend"],
                                                capture_output=True).returncode == 0:
        raise Fail("un altro programma sta installando software")
    sh(["apt-get", "-q", "update"], check=False)
    opts = ["-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold"]
    r, upgr = simulate(["full-upgrade"], opts)
    if r:
        say(f"APT: aggiornamento saltato, rimuoverebbe {', '.join(r[:5])}")
    elif upgr:
        sh(["apt-get", "-y", "-q"] + opts + ["full-upgrade"])
        n += upgr
    if shutil.which("flatpak"):
        before = sh(["flatpak", "remote-ls", "--updates", "--system", "--columns=application"], check=False).stdout.split()
        if before:
            sh(["flatpak", "update", "--system", "-y", "--noninteractive"], check=False)
            n += len(before)
    return n


def auto():
    if os.geteuid() != 0:
        raise Fail("servono i privilegi di amministratore")
    cfg = auto_config()
    if not cfg["enabled"]:
        return 0
    os.makedirs(STATE, exist_ok=True)
    st = {"date": datetime.datetime.now().isoformat(timespec="seconds"), "from": current_version()}
    try:
        try:
            fetch(AUTO_DIR)
        except (Fail, OSError) as e:                 # niente rete: si riprova domani
            st["online_error"] = str(e)
        avail = [i for i in scan(deep=True) if i["state"] == "available" and i.get("verified")]
        if avail:
            best = avail[0]
            apply(best["path"])
            st["installed"] = best["version"]
            tell_users(f"Horizon OS aggiornato alla {best['version']}",
                       "L'aggiornamento è installato: riavvia il PC quando vuoi per completarlo.")
            for old in glob.glob(os.path.join(AUTO_DIR, "*.iso")):   # la ISO non serve più
                os.remove(old)
        if cfg["apps"]:
            st["apps"] = _apps_update()
            if st["apps"] and not avail:
                tell_users("App aggiornate", f"{st['apps']} programmi e app sono stati aggiornati in automatico.")
        st["ok"] = True
    except Fail as e:
        st.update(ok=False, error=str(e))
        say("ERROR", e)
    with open(AUTO_STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    return 0 if st.get("ok") else 1


# ------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="horizon-update", description="Aggiornamenti di Horizon OS da ISO")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("scan"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("info"); p.add_argument("iso"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("apply"); p.add_argument("iso"); p.add_argument("--force", action="store_true")
    p.add_argument("--trust-iso-key", action="store_true",
                   help="per sistemi senza la chiave (es. 0.1.0): usa la chiave inclusa nella ISO")
    sub.add_parser("notify")
    p = sub.add_parser("fetch"); p.add_argument("--if-enabled", action="store_true")
    p = sub.add_parser("online"); p.add_argument("--json", action="store_true")
    sub.add_parser("dirs")
    sub.add_parser("auto")
    p = sub.add_parser("auto-config"); p.add_argument("pairs", nargs="+")
    p = sub.add_parser("auto-status"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("message"); p.add_argument("title"); p.add_argument("body")
    a = ap.parse_args(argv)

    if a.cmd == "status":
        data = {"version": current_version(), "history": history(), "dirs": search_dirs()}
        print(json.dumps(data, ensure_ascii=False, indent=1) if a.json
              else f"Horizon OS {data['version']}\n" + "\n".join(
                  f"  {h['date']}  {h['from']} -> {h['to']}  {'ok' if h['ok'] else 'ERRORE: ' + h.get('error', '')}"
                  for h in data["history"]))
    elif a.cmd == "dirs":
        print("\n".join(search_dirs()))
    elif a.cmd == "scan":
        res = scan()
        if a.json:
            print(json.dumps(res, ensure_ascii=False))
        else:
            for i in res:
                print(f"{i['version']:10} {i['state']:12} {'firmata' if i['verified'] else 'NON VERIFICATA':14} {i['path']}")
            if not res:
                print("Nessuna ISO di aggiornamento trovata in:\n  " + "\n  ".join(search_dirs()[:3]))
    elif a.cmd == "info":
        i = describe(a.iso)
        if not i:
            print(not_update_reason(a.iso), file=sys.stderr)
            return 1
        print(json.dumps(i, ensure_ascii=False, indent=None if a.json else 1))
    elif a.cmd == "online":
        items = check_online()
        if a.json:
            print(json.dumps(items, ensure_ascii=False))
        else:
            for i in items:
                print(f"{i['version']:10} {i['release']:10} {i['name']}")
    elif a.cmd == "fetch":
        if a.if_enabled and (not online_config()["enabled"] or auto_config()["enabled"]):
            return 0       # con gli aggiornamenti automatici scarica e installa il servizio di sistema
        try:
            path = fetch()
        except Fail as e:
            print(f"ERROR {e}")
            return 1
        except OSError as e:                       # rete assente, GitHub non raggiungibile
            print(f"ERROR nessuna connessione con il server degli aggiornamenti ({e})")
            return 1
        print(f"DONE {path}" if path else "DONE")
    elif a.cmd == "notify":
        return notify()
    elif a.cmd == "message":
        return message(a.title, a.body)
    elif a.cmd == "auto-status":
        st = auto_status()
        print(json.dumps(st, ensure_ascii=False, indent=None if a.json else 1))
    elif a.cmd == "auto-config":
        if os.geteuid() != 0:
            print("ERROR servono i privilegi di amministratore")
            return 1
        try:
            print(json.dumps(set_auto_config(a.pairs)))
        except Fail as e:
            print(f"ERROR {e}")
            return 1
        print("DONE")
    elif a.cmd == "auto":
        if not os.environ.get("HZ_INHIBITED") and shutil.which("systemd-inhibit"):
            os.environ["HZ_INHIBITED"] = "1"
            os.execvp("systemd-inhibit", ["systemd-inhibit", "--what=shutdown:sleep",
                                          "--who=Horizon OS", "--why=Aggiornamento automatico in corso",
                                          sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        try:
            return auto()
        except Fail as e:
            print(f"ERROR {e}")
            return 1
    elif a.cmd == "apply":
        if not os.environ.get("HZ_INHIBITED") and shutil.which("systemd-inhibit") and os.geteuid() == 0:
            os.environ["HZ_INHIBITED"] = "1"   # niente sospensione o spegnimento durante l'aggiornamento
            os.execvp("systemd-inhibit", ["systemd-inhibit", "--what=shutdown:sleep:idle",
                                          "--who=Horizon OS", "--why=Aggiornamento del sistema in corso",
                                          sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        try:
            apply(a.iso, a.force, a.trust_iso_key)
        except Fail as e:
            say("ERROR", e)
            return 1
        progress(100, "Completato")
        say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
