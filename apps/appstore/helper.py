#!/usr/bin/env python3
"""Helper privilegiato dell'App Store di Horizon (eseguito con pkexec).

  helper.py install apt PKG [PKG...]     helper.py remove apt PKG
  helper.py install flatpak APP_ID       helper.py remove flatpak APP_ID
  helper.py update                       (APT + Flatpak)
  helper.py install-deb FILE.deb         installa un file .deb con le sue dipendenze
  helper.py containers                   Distrobox e Podman per i gestori di pacchetti aggiuntivi

Stampa righe "PROGRESS <0-100> <messaggio>" per la barra di avanzamento e termina con
"DONE" (successo) o "ERROR <messaggio>". I nomi sono convalidati: niente opzioni o percorsi.
"""
import os
import re
import subprocess
import sys

APT_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]+(:[a-z0-9]+)?$")
FLATPAK_RE = re.compile(r"^[A-Za-z0-9_\-]+(\.[A-Za-z0-9_\-]+){2,}$")
ENV = {**os.environ, "DEBIAN_FRONTEND": "noninteractive", "LC_ALL": "C"}
CONTAINER_PKGS = ["distrobox", "podman", "uidmap", "passt", "catatonit", "containers-storage", "bsdextrautils"]
DEB_DIR = "/run/horizon-appstore"


def say(*parts):
    print(*parts, flush=True)


def apt(args, base=0, span=100):
    """apt-get con APT::Status-Fd per l'avanzamento (pmstatus/dlstatus)."""
    r, w = os.pipe()
    cmd = ["apt-get", "-y", "-q", "-o", f"APT::Status-Fd={w}",
           "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold"] + args
    p = subprocess.Popen(cmd, env=ENV, pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    os.close(w)
    with os.fdopen(r) as status:
        for line in status:
            f = line.strip().split(":", 3)
            if len(f) == 4 and f[0] in ("pmstatus", "dlstatus"):
                pct = float(f[2])
                if f[0] == "dlstatus":
                    pct = pct * 0.5          # download = prima metà
                else:
                    pct = 50 + pct * 0.5     # installazione = seconda metà
                say("PROGRESS", int(base + pct * span / 100), f[3])
    err = p.stderr.read()
    if p.wait() != 0:
        raise RuntimeError(err.strip().splitlines()[-1] if err.strip() else "apt-get non riuscito")


def flatpak(args, base=0, span=100):
    """flatpak in uno pseudo-terminale: senza tty non stampa l'avanzamento."""
    import pty
    master, slave = pty.openpty()
    p = subprocess.Popen(["flatpak"] + args + ["--system", "-y"], env={**ENV, "COLUMNS": "120"},
                         stdin=subprocess.DEVNULL, stdout=slave, stderr=slave, close_fds=True)
    os.close(slave)
    buf, last, step, steps, shown = "", "", 1, 1, -1
    while True:
        try:
            chunk = os.read(master, 4096).decode("utf-8", "replace")
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
        *parts, buf = re.split(r"[\r\n]", buf)
        for line in parts:
            line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line).strip()
            if not line:
                continue
            last = line
            m = re.search(r"(\d+)/(\d+)", line)          # "Installazione 2/3…"
            if m and int(m.group(2)) < 100:
                step, steps = int(m.group(1)), int(m.group(2))
            pm = re.search(r"(\d{1,3})%", line)
            if pm:
                pct = ((step - 1) + int(pm.group(1)) / 100) / max(steps, 1) * 100
                val = int(base + pct * span / 100)
                if val != shown:
                    say("PROGRESS", val, "Download e installazione"); shown = val
    os.close(master)
    if p.wait() != 0:
        raise RuntimeError(last or "flatpak non riuscito")


def install_deb(path):
    """Copia il file in una cartella di root (nessuno può cambiarlo durante l'installazione) e lo installa
    con apt, che scarica anche le dipendenze dai repository."""
    import shutil
    import tempfile
    if not path.endswith(".deb") or not os.path.isfile(path) or os.path.islink(path):
        raise RuntimeError("non è un file .deb")
    os.makedirs(DEB_DIR, mode=0o700, exist_ok=True)
    os.chmod(DEB_DIR, 0o700)
    tmp = tempfile.mkdtemp(dir=DEB_DIR)
    try:
        copy = os.path.join(tmp, "pacchetto.deb")
        say("PROGRESS", 2, "Lettura del file")
        shutil.copyfile(path, copy)
        os.chmod(tmp, 0o755)        # apt legge il file come utente _apt
        os.chmod(copy, 0o644)
        r = subprocess.run(["dpkg-deb", "--info", copy], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("il file .deb è danneggiato")
        say("PROGRESS", 5, "Aggiornamento dell'elenco dei pacchetti")
        apt(["update"], 5, 10)
        apt(["install", "--no-install-recommends", copy], 15, 85)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def setup_containers():
    """Distrobox + Podman senza root, con gli intervalli di UID per l'utente che ha chiesto (PKEXEC_UID)."""
    say("PROGRESS", 1, "Aggiornamento dell'elenco dei pacchetti")
    apt(["update"], 0, 10)
    apt(["install", "--no-install-recommends"] + CONTAINER_PKGS, 10, 85)
    uid = os.environ.get("PKEXEC_UID", "")
    if uid.isdigit() and int(uid) >= 1000:
        import pwd
        user = pwd.getpwuid(int(uid)).pw_name
        for f, opt in (("/etc/subuid", "--add-subuids"), ("/etc/subgid", "--add-subgids")):
            try:
                have = any(ln.split(":")[0] in (user, uid) for ln in open(f))
            except OSError:
                have = False
            if not have:
                start = 100000 + (int(uid) - 1000) * 65536
                subprocess.run(["usermod", opt, f"{start}-{start + 65535}", user], check=True)


def main(argv):
    if os.geteuid() != 0:
        say("ERROR servono i privilegi di amministratore"); return 2
    if not argv:
        say("ERROR azione mancante"); return 2
    action = argv[0]
    try:
        if action == "update":
            say("PROGRESS", 2, "Aggiornamento dell'elenco dei pacchetti")
            apt(["update"], 0, 10)
            apt(["full-upgrade"], 10, 60)
            say("PROGRESS", 70, "Aggiornamento delle app Flatpak")
            flatpak(["update"], 70, 30)
        elif action == "install-deb" and len(argv) == 2:
            install_deb(argv[1])
        elif action == "containers":
            setup_containers()
        elif action in ("install", "remove") and len(argv) >= 3:
            source, names = argv[1], argv[2:]
            if source == "apt":
                if not all(APT_RE.match(n) for n in names):
                    raise RuntimeError("nome di pacchetto non valido")
                if action == "install":
                    say("PROGRESS", 1, "Aggiornamento dell'elenco dei pacchetti")
                    apt(["update"], 0, 5)
                    apt(["install", "--no-install-recommends"] + names, 5, 95)
                else:
                    apt(["remove", "--autoremove"] + names)
            elif source == "flatpak":
                if len(names) != 1 or not FLATPAK_RE.match(names[0]):
                    raise RuntimeError("identificativo Flatpak non valido")
                if action == "install":
                    flatpak(["install", "flathub", names[0]])
                else:
                    flatpak(["uninstall", names[0]])
            else:
                raise RuntimeError("origine sconosciuta")
        else:
            raise RuntimeError("azione non valida")
    except RuntimeError as e:
        say("ERROR", e); return 1
    say("PROGRESS", 100, "Completato")
    say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
