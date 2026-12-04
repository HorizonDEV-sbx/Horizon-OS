#!/usr/bin/env python3
"""Gestori di pacchetti aggiuntivi dell'App Store: pacman (Arch Linux) e dnf (Fedora) con Distrobox.

Ubuntu non può usare pacman o dnf direttamente (romperebbero il sistema): ogni gestore vive in un
contenitore Distrobox dell'utente, con la stessa cartella Home. Le app installate lì vengono
esportate nel menu con distrobox-export e si aprono come le altre.

  containers.py list                         gestori disponibili e stato (JSON)
  containers.py add ID | remove ID           crea / elimina il contenitore
  containers.py search ID TESTO              pacchetti trovati (JSON)
  containers.py install ID PKG | uninstall ID PKG

Gira come utente normale (Podman senza root). add/remove/install/uninstall stampano
"PROGRESS <0-100> <messaggio>" e finiscono con "DONE" o "ERROR <messaggio>", come helper.py.
"""
import json
import re
import shutil
import subprocess
import sys

MANAGERS = {
    "arch": {"name": "Arch Linux", "pm": "pacman", "container": "horizon-arch",
             "image": "docker.io/library/archlinux:latest", "color": "#1793d1",
             "summary": "pacman e i pacchetti di Arch Linux (molto aggiornati)"},
    "fedora": {"name": "Fedora", "pm": "dnf", "container": "horizon-fedora",
               "image": "quay.io/fedora/fedora:latest", "color": "#51a2da",
               "summary": "dnf e i pacchetti RPM di Fedora"},
}
PKG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._@-]*$")


def say(*parts):
    print(*parts, flush=True)


def tools_ready():
    return bool(shutil.which("distrobox") and shutil.which("podman"))


def containers():
    if not shutil.which("podman"):
        return set()
    try:
        out = subprocess.run(["podman", "ps", "-a", "--format", "{{.Names}}"], capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(out.split())


def enter(m, cmd, timeout=None, check=True):
    """Comando dentro il contenitore (bash -lc), stdout come testo."""
    p = subprocess.run(["distrobox", "enter", "--no-tty", m["container"], "--", "bash", "-lc", cmd],
                       capture_output=True, text=True, timeout=timeout)
    if check and p.returncode != 0:
        lines = [ln for ln in (p.stderr + p.stdout).strip().splitlines() if ln.strip()]
        raise RuntimeError(lines[-1] if lines else f"comando non riuscito ({p.returncode})")
    return p.stdout


def follow(cmd, label, base, span, timeout=3600):
    """Esegue cmd mostrando l'ultima riga come messaggio; l'avanzamento sale piano fino a base+span."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    last, pct = "", base
    for line in p.stdout:
        line = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line).strip()
        if line:
            last = line
            pct = min(base + span - 1, pct + 0.4)
            say("PROGRESS", int(pct), label)
    if p.wait(timeout) != 0:
        raise RuntimeError(last or f"{label}: non riuscito")


def manager(ident):
    if ident not in MANAGERS:
        raise RuntimeError("gestore sconosciuto")
    return MANAGERS[ident]


def cmd_list():
    have = containers()
    out = []
    for ident, m in MANAGERS.items():
        out.append({"id": ident, "name": m["name"], "pm": m["pm"], "summary": m["summary"], "color": m["color"],
                    "active": m["container"] in have})
    print(json.dumps({"tools": tools_ready(), "managers": out}, ensure_ascii=False))


def cmd_add(m):
    if not tools_ready():
        raise RuntimeError("mancano Distrobox e Podman")
    if m["container"] not in containers():
        say("PROGRESS", 3, f"Download di {m['name']}")
        follow(["distrobox", "create", "--yes", "--name", m["container"], "--image", m["image"]],
               f"Download di {m['name']}", 3, 47)
    # Il primo ingresso prepara il contenitore (utente, sudo, integrazione con il desktop): qualche minuto
    say("PROGRESS", 50, f"Preparazione di {m['name']}")
    follow(["distrobox", "enter", "--no-tty", m["container"], "--", "true"], f"Preparazione di {m['name']}", 50, 40)
    say("PROGRESS", 92, "Aggiornamento dell'elenco dei pacchetti")
    enter(m, "sudo pacman -Sy --noconfirm" if m["pm"] == "pacman" else "sudo dnf -y -q makecache", timeout=900)


def cmd_remove(m):
    if m["container"] in containers():
        say("PROGRESS", 10, f"Rimozione delle app di {m['name']} dal menu")
        try:      # toglie dal menu le app esportate (finché il contenitore esiste)
            for desk in exported(m):
                enter(m, f"distrobox-export --app {quote(desk)} --delete", timeout=60, check=False)
        except (OSError, subprocess.SubprocessError, RuntimeError):
            pass
        say("PROGRESS", 50, f"Eliminazione di {m['name']}")
        subprocess.run(["distrobox", "rm", "--force", m["container"]], capture_output=True, timeout=300)
    subprocess.run(["podman", "rmi", "--force", m["image"]], capture_output=True, timeout=300)


def quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def exported(m):
    """File .desktop delle app installate nel contenitore (per toglierle dal menu)."""
    import glob
    import os
    out = []
    for f in glob.glob(os.path.expanduser(f"~/.local/share/applications/{m['container']}-*.desktop")):
        out.append(os.path.basename(f)[len(m["container"]) + 1:-len(".desktop")])
    return out


def cmd_search(m, q):
    res = []
    if m["pm"] == "pacman":
        out = enter(m, f"pacman -Ss -- {quote(q)}", timeout=120, check=False)
        lines = out.splitlines()
        for i, ln in enumerate(lines):
            mm = re.match(r"^(\S+)/(\S+) (\S+)(.*)$", ln)
            if mm:
                desc = lines[i + 1].strip() if i + 1 < len(lines) else ""
                res.append({"pkg": mm.group(2), "version": mm.group(3), "summary": desc,
                            "installed": "[installed" in mm.group(4) or "[installato" in mm.group(4)})
    else:
        out = enter(m, "dnf -q repoquery --latest-limit=1 --arch=\"$(uname -m)\",noarch "
                       f"--queryformat '%{{name}}\\t%{{version}}\\t%{{summary}}\\n' -- {quote('*' + q + '*')}",
                    timeout=300, check=False)
        inst = set(enter(m, "rpm -qa --qf '%{NAME}\\n'", timeout=60, check=False).split())
        seen = set()
        for ln in out.splitlines():
            parts = ln.split("\t")
            if len(parts) == 3 and parts[0] not in seen:
                seen.add(parts[0])
                res.append({"pkg": parts[0], "version": parts[1], "summary": parts[2], "installed": parts[0] in inst})
    ql = q.lower()
    res.sort(key=lambda r: (r["pkg"].lower() != ql, not r["pkg"].lower().startswith(ql), r["pkg"]))
    print(json.dumps(res[:20], ensure_ascii=False))


def desktop_files(m, pkg):
    lst = "pacman -Qlq" if m["pm"] == "pacman" else "rpm -ql"
    out = enter(m, f"{lst} -- {quote(pkg)}", timeout=60, check=False)
    return [ln.strip() for ln in out.splitlines()
            if re.match(r"^/usr/share/applications/[^/]+\.desktop$", ln.strip())]


def cmd_install(m, pkg):
    say("PROGRESS", 5, f"Installazione con {m['pm']}")
    cmd = (f"sudo pacman -Syu --noconfirm --needed -- {quote(pkg)}" if m["pm"] == "pacman"
           else f"sudo dnf install -y -- {quote(pkg)}")
    follow(["distrobox", "enter", "--no-tty", m["container"], "--", "bash", "-lc", cmd],
           f"Installazione con {m['pm']}", 5, 85)
    say("PROGRESS", 92, "Aggiunta al menu")
    for desk in desktop_files(m, pkg):
        name = desk.rsplit("/", 1)[1][:-len(".desktop")]
        enter(m, f"distrobox-export --app {quote(name)}", timeout=60, check=False)


def cmd_uninstall(m, pkg):
    say("PROGRESS", 10, "Rimozione dal menu")
    for desk in desktop_files(m, pkg):
        name = desk.rsplit("/", 1)[1][:-len(".desktop")]
        enter(m, f"distrobox-export --app {quote(name)} --delete", timeout=60, check=False)
    say("PROGRESS", 40, f"Rimozione con {m['pm']}")
    cmd = (f"sudo pacman -Rns --noconfirm -- {quote(pkg)}" if m["pm"] == "pacman"
           else f"sudo dnf remove -y -- {quote(pkg)}")
    follow(["distrobox", "enter", "--no-tty", m["container"], "--", "bash", "-lc", cmd], "Rimozione", 40, 55)


def cmd_launch_cmd(m, pkg):
    """Comando per aprire l'app del pacchetto (prima voce di menu con Exec)."""
    for desk in desktop_files(m, pkg):
        text = enter(m, f"cat {quote(desk)}", timeout=30, check=False)
        if "NoDisplay=true" in text:
            continue
        mm = re.search(r"^Exec=(.+)$", text, re.M)
        if mm:
            print(json.dumps(["distrobox", "enter", m["container"], "--"] +
                             [a for a in mm.group(1).split() if not a.startswith("%")]))
            return
    print("[]")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    action = argv[0]
    if action == "list":
        cmd_list()
        return 0
    try:
        if len(argv) < 2:
            raise RuntimeError("manca il gestore")
        m = manager(argv[1])
        if action not in ("add", "remove") and m["container"] not in containers():
            # senza contenitore distrobox enter chiederebbe di crearlo (e resterebbe in attesa)
            if action == "search":
                print("[]")
                return 0
            raise RuntimeError(f"{m['name']} non è attivo: aggiungilo da Gestori di pacchetti")
        if action in ("search", "launch-cmd"):
            arg = argv[2] if len(argv) > 2 else ""
            if action == "search":
                cmd_search(m, arg)
            else:
                cmd_launch_cmd(m, arg)
            return 0
        if action in ("install", "uninstall"):
            if len(argv) < 3 or not PKG_RE.match(argv[2]):
                raise RuntimeError("nome di pacchetto non valido")
            (cmd_install if action == "install" else cmd_uninstall)(m, argv[2])
        elif action == "add":
            fresh = m["container"] not in containers()
            try:
                cmd_add(m)
            except (RuntimeError, OSError, subprocess.SubprocessError):
                if fresh:   # niente contenitori a metà: risulterebbero "attivi" senza funzionare
                    subprocess.run(["distrobox", "rm", "--force", m["container"]], capture_output=True, timeout=300)
                raise
        elif action == "remove":
            cmd_remove(m)
        else:
            raise RuntimeError("azione non valida")
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        say("ERROR", e)
        return 1
    say("PROGRESS", 100, "Completato")
    say("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
