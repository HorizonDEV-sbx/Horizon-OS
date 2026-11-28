#!/usr/bin/env python3
"""Neo Diagnostics — rileva e corregge automaticamente i problemi più comuni del sistema.

  horizon-neo-diagnostics            solo analisi (non modifica nulla)
  horizon-neo-diagnostics --fix      analisi + correzione automatica (richiede root)
  opzioni: --json (report JSON su stdout), --quiet, --only ID[,ID...]

Ogni esecuzione con --fix viene registrata in:
  /var/log/horizon/neo-diagnostics.log    (leggibile)
  /var/log/horizon/neo-diagnostics.jsonl  (un report JSON per riga, letto dall'app)
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time

LOG_DIR = "/var/log/horizon"
LOG_TXT = os.path.join(LOG_DIR, "neo-diagnostics.log")
LOG_JSON = os.path.join(LOG_DIR, "neo-diagnostics.jsonl")

# Unità che non tentiamo di riavviare (gestite altrove o pericolose da toccare)
SKIP_UNITS = {"horizon-neo-diagnostics.service"}


class Runner:
    """Esegue comandi; sostituibile nei test."""
    def __call__(self, cmd, timeout=600, env=None):
        if not shutil.which(cmd[0]):
            return 127, ""
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                               env={**os.environ, "DEBIAN_FRONTEND": "noninteractive", "LC_ALL": "C", **(env or {})})
            return p.returncode, (p.stdout + p.stderr).strip()
        except subprocess.TimeoutExpired:
            return 124, "timeout"


class Check:
    id = ""
    title = ""

    def __init__(self, run, fix):
        self.run, self.fix = run, fix
        self.status, self.details, self.actions = "ok", "", []

    def act(self, description, cmd, timeout=900):
        rc, out = self.run(cmd, timeout=timeout)
        self.actions.append({"action": description, "command": " ".join(cmd), "ok": rc == 0,
                             "output": out[-1500:]})
        return rc == 0

    def result(self):
        return {"id": self.id, "title": self.title, "status": self.status,
                "details": self.details, "actions": self.actions}


class FailedUnits(Check):
    id, title = "services", "Servizi di sistema"

    def execute(self):
        _, out = self.run(["systemctl", "--failed", "--plain", "--no-legend"])
        units = [l.split()[0] for l in out.splitlines() if l.strip() and l.split()[0] not in SKIP_UNITS]
        if not units:
            self.details = "Nessun servizio fallito"
            return
        self.status, self.details = "warn", "Servizi falliti: " + ", ".join(units)
        if not self.fix:
            return
        still = []
        _, swaps = self.run(["swapon", "--show=NAME", "--noheadings"])
        for u in units:
            if u.startswith("systemd-zram-setup@") and "zram" in swaps:
                # Unità di preparazione fallita ma zram è attiva come swap: va solo azzerato l'errore
                self.act(f"Azzeramento dell'errore di {u} (zram già attiva)", ["systemctl", "reset-failed", u])
                continue
            self.act(f"Riavvio di {u}", ["systemctl", "reset-failed", u])
            self.act(f"Riavvio di {u}", ["systemctl", "restart", u], timeout=120)
            rc, state = self.run(["systemctl", "is-active", u])
            if state.strip() not in ("active", "activating"):
                rc2, _ = self.run(["systemctl", "is-failed", "--quiet", u])
                if rc2 == 0:
                    still.append(u)
        if still:
            self.status, self.details = "failed", "Ancora in errore dopo il riavvio: " + ", ".join(still)
        else:
            self.status, self.details = "fixed", "Riavviati correttamente: " + ", ".join(units)


class BrokenPackages(Check):
    id, title = "packages", "Pacchetti software"

    def _broken(self):
        _, audit = self.run(["dpkg", "--audit"])
        rc, _ = self.run(["apt-get", "check", "-q", "-o", "Debug::NoLocking=1"])
        return audit.strip(), rc != 0

    def execute(self):
        audit, check_failed = self._broken()
        if not audit and not check_failed:
            self.details = "Nessun pacchetto danneggiato o configurazione interrotta"
            return
        self.status = "warn"
        self.details = "Installazione o aggiornamento interrotti" if audit else "Dipendenze non soddisfatte"
        if not self.fix:
            return
        self.act("Completamento delle configurazioni interrotte", ["dpkg", "--configure", "-a"])
        self.act("Riparazione delle dipendenze", ["apt-get", "-f", "install", "-y"])
        audit, check_failed = self._broken()
        self.status = "failed" if (audit or check_failed) else "fixed"
        self.details = "Pacchetti riparati" if self.status == "fixed" else "Riparazione incompleta: vedi i dettagli"


class DiskSpace(Check):
    id, title = "disk", "Spazio su disco"
    MIN_FREE_GB, MIN_FREE_PCT = 5, 10

    def _free(self):
        st = os.statvfs("/")
        free = st.f_bavail * st.f_frsize
        return free, free * 100 / max(st.f_blocks * st.f_frsize, 1)

    def execute(self):
        free, pct = self._free()
        gb = free / 1024 ** 3
        self.details = f"{gb:.1f} GB liberi ({pct:.0f}%)"
        if gb >= self.MIN_FREE_GB and pct >= self.MIN_FREE_PCT:
            return
        self.status = "warn"
        if not self.fix:
            return
        self.act("Pulizia della cache dei pacchetti", ["apt-get", "clean"])
        self.act("Rimozione di kernel e pacchetti non più necessari", ["apt-get", "autoremove", "--purge", "-y"])
        self.act("Riduzione dei log di sistema a 200 MB", ["journalctl", "--vacuum-size=200M"])
        self.act("Rimozione dei runtime Flatpak inutilizzati", ["flatpak", "uninstall", "--unused", "-y", "--noninteractive"])
        free2, pct2 = self._free()
        freed = (free2 - free) / 1024 ** 2
        self.status = "fixed" if free2 / 1024 ** 3 >= self.MIN_FREE_GB else "failed"
        self.details = f"Liberati {freed:.0f} MB: ora {free2 / 1024 ** 3:.1f} GB liberi ({pct2:.0f}%)"


class GpuDriver(Check):
    id, title = "gpu", "Driver grafici"

    def execute(self):
        _, lspci = self.run(["lspci", "-nn"])
        gpus = [l for l in lspci.splitlines() if re.search(r"VGA compatible|3D controller|Display controller", l)]
        nvidia = any("[10de:" in l for l in gpus)
        _, mods = self.run(["lsmod"])
        has_render = any(n.startswith("renderD") for n in (os.listdir("/dev/dri") if os.path.isdir("/dev/dri") else []))
        if nvidia:
            loaded = re.search(r"^nvidia(_drm)?\s", mods, re.M) is not None
            _, pk = self.run(["dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\\n", "nvidia-driver-*"])
            installed = [l.split()[0] for l in pk.splitlines() if l.endswith(" installed")]
            if loaded:
                self.details = "Driver NVIDIA attivo (" + (installed[0] if installed else "nvidia") + ")"
                return
            if installed:
                self.status = "warn"
                _, sb = self.run(["mokutil", "--sb-state"])
                self.details = ("Driver NVIDIA installato ma non caricato" +
                                (": con Secure Boot attivo serve la registrazione della chiave MOK" if "enabled" in sb else
                                 ": riavvia il PC per attivarlo"))
                return
            self.status, self.details = "warn", "GPU NVIDIA senza driver proprietario"
            if self.fix:
                if self.act("Installazione del driver NVIDIA consigliato", ["ubuntu-drivers", "install"], timeout=3600):
                    self.status, self.details = "fixed", "Driver NVIDIA installato: riavvia il PC per attivarlo"
                else:
                    self.status, self.details = "failed", "Installazione del driver NVIDIA non riuscita (serve Internet)"
            return
        if not has_render:
            self.status, self.details = "warn", "Nessuna accelerazione grafica disponibile (/dev/dri/renderD* mancante)"
            return
        self.details = "Grafica " + ("Intel/AMD (Mesa) attiva" if gpus else "attiva")


class NetworkManaged(Check):
    id, title = "network", "Rete"
    OVERRIDE = "/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"

    def execute(self):
        rc, out = self.run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device"])
        if rc != 0:
            self.status, self.details = "warn", "NetworkManager non risponde"
            if self.fix and self.act("Riavvio di NetworkManager", ["systemctl", "restart", "NetworkManager"]):
                self.status, self.details = "fixed", "NetworkManager riavviato"
            return
        unmanaged = [l.split(":")[0] for l in out.splitlines()
                     if l.split(":")[1:2] in (["ethernet"], ["wifi"]) and "unmanaged" in l]
        if not unmanaged:
            self.details = "Tutte le interfacce sono gestite"
            return
        self.status, self.details = "warn", "Interfacce non gestite: " + ", ".join(unmanaged)
        if not self.fix:
            return
        os.makedirs(os.path.dirname(self.OVERRIDE), exist_ok=True)
        with open(self.OVERRIDE, "w") as f:
            f.write("# Horizon OS / Neo Diagnostics: tutte le interfacce gestite da NetworkManager\n")
        self.actions.append({"action": f"Scritto {self.OVERRIDE}", "command": "", "ok": True, "output": ""})
        self.act("Riavvio di NetworkManager", ["systemctl", "restart", "NetworkManager"])
        time.sleep(3)
        _, out = self.run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device"])
        left = [d for d in unmanaged if f"{d}:" in out and "unmanaged" in out.split(f"{d}:", 1)[1].split("\n", 1)[0]]
        self.status = "failed" if left else "fixed"
        self.details = "Interfacce ora gestite: " + ", ".join(unmanaged) if not left else "Ancora non gestite: " + ", ".join(left)


class Zram(Check):
    id, title = "zram", "Memoria compressa (zram)"

    def execute(self):
        _, out = self.run(["swapon", "--show=NAME", "--noheadings"])
        if "zram" in out:
            self.details = "Attiva"
            return
        self.status, self.details = "warn", "zram non attiva"
        if not self.fix:
            return
        # Dispositivo già configurato (es. swapoff manuale): basta riattivarlo; altrimenti si ricrea
        if not (os.path.exists("/sys/block/zram0") and self.act("Riattivazione dello swap zram", ["swapon", "-p", "100", "/dev/zram0"])):
            self.act("Ricreazione di zram", ["systemctl", "restart", "systemd-zram-setup@zram0.service"])
        _, out = self.run(["swapon", "--show=NAME", "--noheadings"])
        self.status = "fixed" if "zram" in out else "failed"
        self.details = "zram riattivata" if self.status == "fixed" else "zram non avviabile"


class Flathub(Check):
    id, title = "flathub", "App Store (Flathub)"

    def execute(self):
        _, out = self.run(["flatpak", "remotes", "--system", "--columns=name"])
        if "flathub" in out.split():
            pending = os.path.exists("/etc/horizon/firstboot-flatpaks.list")
            if pending:
                self.status, self.details = "warn", "App Flatpak scelte nell'installazione ancora da scaricare"
                if self.fix and self.act("Installazione delle app Flatpak in sospeso", ["/usr/lib/horizon/firstboot"], timeout=3600):
                    left = os.path.exists("/etc/horizon/firstboot-flatpaks.list")
                    self.status = "failed" if left else "fixed"
                    self.details = "App Flatpak installate" if not left else "Download non riuscito (serve Internet)"
            else:
                self.details = "Flathub configurato"
            return
        self.status, self.details = "warn", "Repository Flathub mancante"
        if self.fix and self.act("Aggiunta di Flathub", ["flatpak", "remote-add", "--if-not-exists", "--system", "flathub",
                                                         "https://dl.flathub.org/repo/flathub.flatpakrepo"]):
            self.status, self.details = "fixed", "Flathub aggiunto"


class NeoProfile(Check):
    id, title = "neo", "Profilo hardware Neo"

    def execute(self):
        try:
            with open("/run/horizon/neo-profile.json") as f:
                prof = json.load(f)
        except (OSError, ValueError):
            prof = None
        if prof and prof.get("applied"):
            self.details = f"{prof.get('label', prof.get('profile'))}: ottimizzazioni attive"
            return
        self.status, self.details = "warn", "Ottimizzazioni del profilo hardware non applicate"
        if self.fix and self.act("Applicazione del profilo hardware", ["/usr/lib/horizon/neo-profile", "apply"]):
            self.status, self.details = "fixed", "Profilo hardware applicato"


class BootErrors(Check):
    id, title = "journal", "Errori dall'ultimo avvio"

    def execute(self):
        _, out = self.run(["journalctl", "-b", "-p", "err", "-o", "cat", "--no-pager", "-q"], timeout=60)
        lines = [l for l in out.splitlines() if l.strip()]
        if not lines:
            self.details = "Nessun errore registrato"
            return
        self.status = "info"
        self.details = f"{len(lines)} messaggi di errore nel registro (solo informativo)"
        self.actions.append({"action": "Ultimi errori", "command": "journalctl -b -p err", "ok": True,
                             "output": "\n".join(lines[-10:])})


CHECKS = [FailedUnits, BrokenPackages, DiskSpace, GpuDriver, NetworkManaged, Zram, Flathub, NeoProfile, BootErrors]


def diagnose(fix=False, only=None, run=None):
    run = run or Runner()
    results = []
    for cls in CHECKS:
        if only and cls.id not in only:
            continue
        c = cls(run, fix)
        try:
            c.execute()
        except Exception as e:  # un controllo che si rompe non deve fermare gli altri
            c.status, c.details = "failed", f"Errore interno del controllo: {e}"
        results.append(c.result())
    counts = {s: sum(r["status"] == s for r in results) for s in ("ok", "warn", "fixed", "failed", "info")}
    return {"time": datetime.datetime.now().isoformat(timespec="seconds"), "fix": fix,
            "host": os.uname().nodename, "counts": counts, "checks": results}


def write_logs(report):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(LOG_JSON, "a", encoding="utf-8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")
    labels = {"ok": "OK", "warn": "ATTENZIONE", "fixed": "CORRETTO", "failed": "NON RISOLTO", "info": "INFO"}
    with open(LOG_TXT, "a", encoding="utf-8") as f:
        f.write(f"\n=== {report['time']}  ({'analisi e correzione' if report['fix'] else 'solo analisi'}) ===\n")
        for r in report["checks"]:
            f.write(f"[{labels[r['status']]:>11}] {r['title']}: {r['details']}\n")
            for a in r["actions"]:
                f.write(f"              -> {a['action']} {'(ok)' if a['ok'] else '(errore)'}\n")
    for p in (LOG_JSON, LOG_TXT):
        os.chmod(p, 0o644)
    # Tieni il registro JSON sotto controllo (ultime 200 esecuzioni)
    with open(LOG_JSON, encoding="utf-8") as f:
        lines = f.readlines()
    if len(lines) > 200:
        with open(LOG_JSON, "w", encoding="utf-8") as f:
            f.writelines(lines[-200:])


def main():
    ap = argparse.ArgumentParser(description="Neo Diagnostics")
    ap.add_argument("--fix", action="store_true", help="correggi automaticamente i problemi (richiede root)")
    ap.add_argument("--json", action="store_true", help="stampa il report in JSON")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--only", help="controlli da eseguire, separati da virgole")
    a = ap.parse_args()
    if a.fix and os.geteuid() != 0:
        sys.exit("--fix richiede i privilegi di amministratore (usa pkexec o sudo)")
    report = diagnose(fix=a.fix, only=set(a.only.split(",")) if a.only else None)
    if a.fix:
        write_logs(report)
    if a.json:
        print(json.dumps(report, ensure_ascii=False))
    elif not a.quiet:
        for r in report["checks"]:
            print(f"{r['status']:>7}  {r['title']}: {r['details']}")
    sys.exit(1 if report["counts"]["failed"] else 0)


if __name__ == "__main__":
    main()
