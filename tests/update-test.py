#!/usr/bin/env python3
"""Prova dell'aggiornamento offline in QEMU, su una COPIA del disco di un sistema già installato.

  python3 tests/update-test.py bootstrap   UPDATE_BASE -> HORIZON_VERSION (config/horizon.conf) con la ISO
                                           di aggiornamento: horizon-update del sistema se c'è (firma con la
                                           chiave installata), altrimenti tools/horizon-update --trust-iso-key
  python3 tests/update-test.py verify      avvia il sistema aggiornato e controlla versione e servizi

Il disco di partenza è tests/runs/disk-inst-typical.qcow2 (installazione Tipica 0.1.0, non viene
modificato: si usa un overlay qcow2). Le ISO di aggiornamento sono servite da out/updates via HTTP
(porta 18765; nella VM l'host è 10.0.2.2). Credenziali di test: tests/fixtures/autotest.env.
"""
import argparse
import http.server
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import vm  # noqa: E402

spec = importlib.util.spec_from_file_location("it", os.path.join(ROOT, "tests", "install-test.py"))
it = importlib.util.module_from_spec(spec)
spec.loader.exec_module(it)

NAME = "upd"
BASE_MODE = "typical"     # --base: installazione di partenza (tests/runs/disk-inst-<modo>.qcow2)
DISK = os.path.join(vm.RUNS, "disk-upd.qcow2")
PORT = 18765


def conf(key):
    for line in open(os.path.join(ROOT, "config", "horizon.conf")):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].split("#")[0].strip().strip('"')


VERSION = os.environ.get("HZ_VERSION") or conf("HORIZON_VERSION")   # HZ_VERSION=0.3.3: passaggio intermedio


def serve():
    d = os.path.join(ROOT, "out", "updates")
    h = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=d, **k)  # noqa: E731
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def boot(r, e, fresh):
    if fresh:
        if os.path.exists(DISK):
            os.remove(DISK)
        subprocess.run(["qemu-img", "create", "-f", "qcow2", "-b", os.path.join(vm.RUNS, f"disk-inst-{BASE_MODE}.qcow2"), "-F", "qcow2", DISK], check=True,
                       stdout=subprocess.DEVNULL)
        shutil.copy(os.path.join(vm.RUNS, f"vars-inst-{BASE_MODE}.fd"), os.path.join(vm.RUNS, f"vars-{NAME}.fd"))
    it.start(NAME, boot="disk", keep_vars=True, disk_file=DISK)
    r.login(e["TEST_USER"], e["TEST_PASSWORD"])
    r.sh(f"printf '%s\\n' '{e['TEST_PASSWORD']}' | sudo -S -v 2>/dev/null; echo ok")


def bootstrap(r, e):
    iso = f"horizon-update-{VERSION}-amd64.iso"
    srv = serve()
    boot(r, e, not os.environ.get("HZ_CONTINUE"))       # HZ_CONTINUE=1: riparte dal disco già aggiornato
    res = {"before": r.sh("grep VERSION_ID /etc/os-release")}
    r.sh("mkdir -p ~/Aggiornamenti && cd ~/Aggiornamenti && "
         f"python3 -c \"import urllib.request as u;u.urlretrieve('http://10.0.2.2:{PORT}/{iso}','{iso}')\"; ls -la", 900)
    r.shot("prima")
    t0 = time.time()
    res["scan_before"] = r.sh("horizon-update scan 2>&1 | tail -3; true")
    # Come sul PC di prova reale: il passo della barra della 0.2.1 risulta già fatto ma la barra è vecchia
    r.sh("mkdir -p ~/.local/state/horizon && touch ~/.local/state/horizon/migrated-0.2.1-panel; "
         "for i in $(seq 1 300); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; echo ok", 400)
    time.sleep(30)
    # ...e la barra attaccata al bordo (non sospesa), come nelle installazioni più vecchie
    # (chi ha già fatto il passo della 0.2.3 l'ha già sospesa: da lì in poi è una scelta dell'utente e non si tocca)
    r.sh("test -e ~/.local/state/horizon/migrated-0.2.3-panel || { touch ~/.local/state/horizon/migrated-0.2.2-panel; "
         "export DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; "
         "qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "
         "'panels().forEach(function (p) { p.floating = false; })'; }; echo ok", 60)
    time.sleep(10)
    r.shot("barra-non-sospesa")
    out = r.sh(f"if command -v horizon-update >/dev/null; then sudo horizon-update apply ~/Aggiornamenti/{iso}; "
               f"else sudo mkdir -p /mnt/upd && sudo mount -o loop,ro ~/Aggiornamenti/{iso} /mnt/upd && "
               f"sudo /mnt/upd/tools/horizon-update apply ~/Aggiornamenti/{iso} --trust-iso-key; sudo umount /mnt/upd; fi "
               "2>&1 | grep -v '^PROGRESS' | tail -15", 7200)
    res["apply_seconds"] = int(time.time() - t0)
    # Quello che fa l'app Aggiornamenti a fine installazione: user-migrate nella sessione, senza riavviare
    res["migrate_now"] = r.sh("export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; "
                              "/usr/lib/horizon/user-migrate; tail -4 ~/.local/state/horizon/migrate.log; "
                              "kreadconfig6 --file plasmarc --group Theme --key name; "
                              "grep -c start-button.svg ~/.config/plasma-org.kde.plasma.desktop-appletsrc; true", 300)
    r.sh("for i in $(seq 1 120); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; echo ok", 200)
    time.sleep(40)
    r.shot("subito-dopo-aggiornamento")
    res["apply_output"] = out
    res["after"] = r.sh("grep -E 'VERSION_ID|PRETTY' /etc/os-release | tr '\\n' ' '")
    res["core"] = r.sh("dpkg-query -W -f='${Version}' horizon-os-core 2>&1")
    res["history"] = r.sh("horizon-update status 2>&1 | head -3")
    srv.shutdown()
    print(json.dumps(res, indent=1, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(r.out, "bootstrap.json"), "w"), indent=1, ensure_ascii=False)
    # l'aggiornamento può durare più dei 15 minuti in cui sudo ricorda la password
    r.sh(f"printf '%s\\n' '{e['TEST_PASSWORD']}' | sudo -S -v 2>/dev/null; sudo systemctl reboot; true", 60)
    it.wait_stopped(NAME, 600)          # -no-reboot: la VM si ferma al riavvio
    return "DONE" in out and VERSION in res["after"]


def verify(r, e):
    boot(r, e, False)
    res = {"os": r.sh("grep PRETTY /etc/os-release"),
           "core": r.sh("dpkg-query -W -f='${Version}' horizon-os-core"),
           "failed_units": r.sh("systemctl --failed --no-legend | awk '{print $2}' | tr '\\n' ' '; true"),
           "apps": r.sh("for c in horizon-specsheet horizon-neo-diagnostics-gui horizon-appstore horizon-update-gui horizon-update; "
                        "do command -v $c >/dev/null && printf '%s ' $c; done"),
           "watch": r.sh("systemctl --user is-enabled horizon-update-watch.path horizon-update-login.service | tr '\\n' ' '; "
                         "systemctl --user is-active horizon-update-watch.path"),
           "kwin": r.sh("grep -E 'library|theme|Buttons' /etc/xdg/kwinrc | tr '\\n' ' '"),
           "scan": r.sh("horizon-update scan"),
           "dpkg_audit": r.sh("sudo dpkg --audit; echo rc=$?")}
    up = r.sh("for i in $(seq 1 600); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; echo ok", 900)
    time.sleep(60)
    res["migrated"] = r.sh("ls ~/.local/state/horizon/ 2>/dev/null | tr '\\n' ' '; true")
    res["plasma_theme"] = r.sh("kreadconfig6 --file plasmarc --group Theme --key name; true")
    res["start_icon"] = r.sh("grep -c start-button.svg ~/.config/plasma-org.kde.plasma.desktop-appletsrc; true")
    res["floating"] = r.sh("grep -c '^floating=1' ~/.config/plasmashellrc; grep -B4 '^floating=' ~/.config/plasmashellrc | tr '\\n' ' '; true")
    r.shot("desktop-aggiornato")
    print(json.dumps(res, indent=1, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(r.out, "verify.json"), "w"), indent=1, ensure_ascii=False)
    # dalla 1.0.0 il nome del sistema è "Horizon OS 1 Sunrise": la versione precisa è quella di horizon-os-core
    return res["core"].strip() == VERSION and not res["failed_units"].strip() and "horizon-update-gui" in res["apps"] and up \
        and res["plasma_theme"].strip() == "horizon" and res["start_icon"].strip() not in ("", "0") \
        and (res["floating"].split() or ["0"])[0] != "0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["bootstrap", "verify"])
    ap.add_argument("--base", default="typical")
    a = ap.parse_args()
    global BASE_MODE
    BASE_MODE = a.base
    it.MEM = int(os.environ.get("HZ_MEM", it.MEM))
    e = it.env()
    r = it.Run(NAME, os.path.join(vm.RUNS, "update"))
    ok = bootstrap(r, e) if a.phase == "bootstrap" else verify(r, e)
    print("ESITO:", "OK" if ok else "FALLITO", flush=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
