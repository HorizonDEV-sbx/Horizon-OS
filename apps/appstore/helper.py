#!/usr/bin/env python3
"""Helper privilegiato dell'App Store di Horizon (eseguito con pkexec).

  helper.py install apt PKG [PKG...]     helper.py remove apt PKG
  helper.py install flatpak APP_ID       helper.py remove flatpak APP_ID
  helper.py update                       (APT + Flatpak)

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
