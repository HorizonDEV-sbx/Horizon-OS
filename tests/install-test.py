#!/usr/bin/env python3
"""Installazione automatica di Horizon OS in QEMU tramite la vera interfaccia di Calamares,
poi avvio del sistema installato e verifiche.

  python3 tests/install-test.py essential|typical|max|workstation|lowspec [--mode uefi|sb] [--phase all|install|verify]
  HZ_ISO=<vecchia>.iso HZ_ISO2=<nuova>.iso python3 tests/install-test.py keep   ("Installa e conserva tutto")

Le coordinate dei clic si riferiscono allo schermo 1920x1080 (vedi tests/vm.py).
Credenziali di test: tests/fixtures/autotest.env. Screenshot e risultati: tests/runs/install-<modalità>/
"""
import argparse, base64, json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import vm  # noqa: E402

NEXT = (1825, 1048)
START = (960, 603)
FIELDS = {"fullname": (105, 119), "user": (105, 190), "pw1": (105, 332), "pw2": (310, 332)}
MODECARD = {"essential": (351, 440), "typical": (757, 440), "max": (1163, 440), "workstation": (1569, 440)}  # 4 card da 380 px
GPU_MESA = (960, 420)
FOUND = (1163, 411)      # pagina Disco, primo sistema trovato

EXPECT = {  # pacchetti attesi per modalità
    "essential": [],
    "typical": ["steam-installer", "gamemode", "mangohud", "gamescope", "gpu-viewer", "nvtop", "lutris"],
    "max": ["steam-installer", "gamemode", "mangohud", "gpu-viewer", "lact", "corectrl",
            "cpupower-gui", "goverlay", "claude-desktop"],
    "workstation": ["firefox"],
    "lowspec": ["firefox"],          # PC sotto i requisiti minimi (VM con 4 GB): l'installer offre solo Workstation
}
NEVER_BY_MODE = {"workstation": ["steam-installer", "gamemode", "lutris"],
                 "lowspec": ["steam-installer", "gamemode", "lutris"]}
INSTALL_TYPE = {"lowspec": "workstation"}
ALWAYS = ["dolphin", "konsole", "systemsettings", "plasma-systemmonitor", "kdeconnect", "flatpak", "localsend"]
NEVER = ["opera-gx-stable", "calamares", "casper", "snapd"]


def env():
    vals = {}
    for line in open(os.path.join(ROOT, "tests", "fixtures", "autotest.env")):
        m = re.match(r'(\w+)="(.*)"', line.strip())
        if m:
            vals[m.group(1)] = m.group(2)
    return vals


class Run:
    def __init__(self, name, outdir):
        self.name, self.out, self.n = name, outdir, 0
        os.makedirs(outdir, exist_ok=True)

    def st(self):
        return vm.load(self.name)

    def q(self):
        vm.load_state_for_q.state = self.st()
        return vm.qmp(self.name)

    def shot(self, label):
        self.n += 1
        p = os.path.join(self.out, f"{self.n:02d}-{label}.png")
        vm.screenshot(self.q(), p)
        print(f"[test] screenshot {p}", flush=True)
        return p

    def click(self, xy, wait=8):
        vm.click(self.q(), *xy); time.sleep(wait)

    def key(self, *keys):
        q = self.q()
        for k in keys:
            vm.send_keys(q, k.split("-"))

    def fill(self, field, text):
        q = self.q()
        vm.click(q, *FIELDS[field])
        vm.send_keys(q, ["end"])
        for _ in range(30):
            vm.send_keys(q, ["backspace"])
        vm.type_text(q, text, "it")            # dalla 1.0.1 l'installer usa la tastiera scelta (italiana)

    def sh(self, cmd, timeout=600):
        st = self.st()
        tag = f"HZ{int(time.time() * 1000) % 10**8}"
        n = len(vm.serial_log(st))
        vm.serial_send(st, f"echo {tag}B; {cmd}; echo {tag}E\r", 0.005)
        return vm.wait_serial(st, rf"(?s)\n{tag}B\n(.*?){tag}E", timeout, n).group(1).strip()

    def login(self, user, password=""):
        st = self.st()
        n = len(vm.serial_log(st))
        vm.serial_send(st, "\r")
        vm.wait_serial(st, r"login: *$", 300, max(0, n - 200))
        vm.serial_send(st, user + "\r"); time.sleep(3)
        if "assword" in vm.serial_log(st)[-200:]:
            vm.serial_send(st, password + "\r")
        vm.wait_serial(st, r"\$ *$", 180, n)


MEM = 8192


def start(name, **kw):
    a = argparse.Namespace(name=name, iso=None, disk="40G", disk_file=None, new_disk=False, mode="uefi",
                           mem=MEM, autotest=True, diag=False, boot="cdrom", keep_vars=False, keep_log=False)
    for k, v in kw.items():
        setattr(a, k, v)
    vm.cmd_start(a)


def wait_stopped(name, timeout):
    st = vm.load(name)
    end = time.time() + timeout
    while time.time() < end:
        try:
            os.kill(int(open(st["pidfile"]).read()), 0)
        except (ProcessLookupError, FileNotFoundError, ValueError):
            return True
        time.sleep(5)
    return False


def wait_install(r):
    t0 = time.time()
    while True:
        try:
            done = r.sh("test -e /run/horizon-install-done && echo DONE || "
                        "(sudo grep -q 'Installation failed' /root/.cache/calamares/session.log && echo FAILED) || "
                        "(pgrep -x calamares >/dev/null && echo RUN || echo DEAD)", 180)
        except TimeoutError:
            print("[test] console seriale lenta, riprovo", flush=True); time.sleep(30); continue
        if done.endswith("DONE"):
            break
        if done.endswith("FAILED"):
            r.shot("errore")
            err = r.sh("sudo grep -A3 'Installation failed' /root/.cache/calamares/session.log | cut -c1-300; sudo tail -20 /var/log/horizon-installer.log", 120)
            open(os.path.join(r.out, "errore.log"), "w").write(err)
            raise RuntimeError("installazione fallita:\n" + err)
        if done.endswith("DEAD"):
            raise RuntimeError("Calamares terminato senza completare l'installazione")
        if time.time() - t0 > 3 * 3600:
            raise TimeoutError("installazione oltre 3 ore")
        if int(time.time() - t0) % 600 < 60:
            r.shot("progresso")
        time.sleep(60)
    print(f"[test] installazione completata in {int(time.time() - t0)} s", flush=True)
    time.sleep(10); r.shot("fine")
    r.sh("sudo cp /var/log/horizon-installer.log /root/.cache/calamares/session.log /tmp/ 2>/dev/null; true")
    log = r.sh("sudo tail -40 /var/log/horizon-installer.log", 120)
    open(os.path.join(r.out, "installer-tail.log"), "w").write(log)
    r.click((960, 657), 25)  # "Riavvia ora" -> riavvio -> QEMU (-no-reboot) termina
    try:
        r.shot("dopo-riavvia")
        diag = r.sh("pgrep -a calamares | cut -c1-60; sudo tail -15 /root/.cache/calamares/session.log | cut -c1-200", 120)
        open(os.path.join(r.out, "dopo-riavvia.log"), "w").write(diag)
        print("[test] dopo 'Riavvia ora':\n" + diag, flush=True)
    except Exception as ex:  # la VM potrebbe essere già in riavvio
        print(f"[test] VM non raggiungibile dopo il clic ({ex.__class__.__name__}): probabilmente in riavvio", flush=True)
    for _ in range(4):                       # "Please remove the installation medium, then press ENTER"
        try:
            vm.serial_send(r.st(), "\r"); r.key("ret")
        except Exception:
            break
        time.sleep(5)
    r.rebooted = wait_stopped(r.name, 90)
    print(f"[test] riavvio dopo 'Riavvia ora': {'sì' if r.rebooted else 'NO (VM fermata a mano)'}", flush=True)
    if not r.rebooted:
        vm.cmd_stop(argparse.Namespace(name=r.name))


def phase_install(mode, fw, r, e):
    iso = os.environ.get("HZ_ISO") or sorted(f for f in os.listdir(os.path.join(ROOT, "out")) if f.endswith(".iso"))[-1]
    start(r.name, iso=os.path.join(ROOT, "out", iso), new_disk=True, diag=True, mode=fw)
    r.login("horizon")
    print("[test] live: login seriale ok", flush=True)
    if os.environ.get("HZ_LIVE_DATE"):
        # PC con l'orologio indietro (es. HZ_LIVE_DATE=2026-11-15): niente NTP, data sbagliata nel sistema live
        print("[test] data del sistema live:", r.sh("sudo systemctl stop systemd-timesyncd 2>/dev/null; "
              f"sudo date -u -s '{os.environ['HZ_LIVE_DATE']}' >/dev/null; date -u"), flush=True)
    r.sh("until nmcli -t general status | grep -q '^connected'; do sleep 2; done", 600)
    r.sh("until pgrep -x calamares >/dev/null; do sleep 3; done", 900)
    time.sleep(45)  # Calamares ricontrolla i requisiti (rete) ogni 5 s
    r.shot("benvenuto")
    diskpage = r.sh("grep -c 'packagechooserq@disk' /etc/calamares/settings.conf || true").endswith("1")
    if diskpage:                      # 0.3.0.1+: pagina "Disco", resta "Cancella e installa"
        r.click(START, 12); r.shot("disco")
        r.click(NEXT, 12); r.shot("posizione")
    else:
        r.click(START, 12); r.shot("posizione")
    r.click(NEXT, 10); r.shot("tastiera")
    r.click(NEXT, 15); r.shot("partizioni")
    r.click(NEXT, 12)
    r.fill("fullname", e["TEST_FULLNAME"]); r.fill("user", e["TEST_USER"])
    r.fill("pw1", e["TEST_PASSWORD"]); r.fill("pw2", e["TEST_PASSWORD"])
    time.sleep(4); r.shot("utenti")
    r.click(NEXT, 12)
    if mode == "lowspec":
        r.key("2"); time.sleep(2)     # il tasto della Tipica non deve cambiare la scelta: c'è solo Workstation
    else:
        r.click(MODECARD[mode], 3)
    r.shot("tipo")
    r.click(NEXT, 12)
    r.click(GPU_MESA, 3); r.shot("driver")          # Intel/AMD (Mesa) in VM
    r.click(NEXT, 15); r.shot("riepilogo")
    summary = r.sh("sudo grep -E 'Erase|mountPoint|\"/\"' /root/.cache/calamares/session.log | tail -5 || true", 120)
    print("[test] riepilogo partizioni:", summary.replace("\n", " | ")[:400], flush=True)
    r.click(NEXT, 6); r.shot("conferma")
    # Dialogo "Installare ora?": il pulsante di conferma è a sinistra del centro
    r.key("ret"); time.sleep(20); r.shot("installazione")
    wait_install(r)


def phase_verify(mode, fw, r, e):
    start(r.name, boot="disk", keep_vars=True, mode=fw)
    r.login(e["TEST_USER"], e["TEST_PASSWORD"])
    res = {"mode": mode, "firmware": fw}
    res["os"] = r.sh("grep PRETTY /etc/os-release")
    res["secure_boot"] = r.sh("mokutil --sb-state 2>&1")
    res["install_type"] = r.sh("cat /etc/horizon/install-type")
    res["browser"] = r.sh("cat /etc/horizon-browser 2>/dev/null; XDG_CURRENT_DESKTOP=KDE xdg-mime query default x-scheme-handler/https 2>/dev/null; true")
    res["efi_entries"] = r.sh("efibootmgr 2>/dev/null | grep -iE 'horizon|ubuntu' | cut -c1-60; ls /boot/efi/EFI/*/ 2>/dev/null | tr '\\n' ' '")
    pk = EXPECT[mode] + ALWAYS
    never = NEVER + NEVER_BY_MODE.get(mode, [])
    status = r.sh("for p in " + " ".join(pk + never) + "; do printf '%s=' $p; dpkg-query -W -f='${db:Status-Status}' $p 2>/dev/null || printf none; echo; done")
    st = dict(l.split("=", 1) for l in status.splitlines() if "=" in l)
    res["missing"] = [p for p in pk if st.get(p) != "installed"]
    res["unwanted_present"] = [p for p in never if st.get(p) == "installed"]
    res["variant"] = r.sh("/usr/lib/horizon/variant status; grep -h -E '^AccentColor|^DecorationFocus' /etc/xdg/kdeglobals "
                          "/usr/share/color-schemes/HorizonDark.colors | head -2 | tr '\\n' ' '")
    res["decoration"] = r.sh("grep -E 'library|theme|ButtonsOnLeft' /etc/xdg/kwinrc | tr '\\n' ' '; ls /usr/share/aurorae/themes/")
    res["updater"] = r.sh("horizon-update status | head -1; dpkg-query -W -f='${Version}' horizon-os-core; echo; "
                          "systemctl --global is-enabled horizon-update-watch.path; ls -d ~/Aggiornamenti")
    res["failed_units"] = r.sh("systemctl --failed --no-legend | awk '{print $2}' | tr '\\n' ' '; true")
    res["firstboot"] = r.sh("cat /etc/horizon/firstboot-flatpaks.list 2>/dev/null | tr '\\n' ' '; systemctl is-enabled horizon-firstboot 2>&1")
    res["groups"] = r.sh("id")
    res["horizon_apps"] = r.sh("for c in horizon-browser horizon-specsheet horizon-neo-diagnostics-gui horizon-appstore horizon-neo-diagnostics; "
                                "do command -v $c >/dev/null && printf '%s ' $c; done; horizon-specsheet --text | head -1")
    res["neo_profile"] = r.sh("python3 -c \"import json;d=json.load(open('/run/horizon/neo-profile.json'));print(d['label'],'-',d['reason'])\" 2>&1")
    res["timers"] = r.sh("systemctl is-enabled horizon-neo-diagnostics.timer horizon-flatpak-appstream.timer horizon-neo-profile.service | tr '\\n' ' '")
    res["diagnostics"] = r.sh("horizon-neo-diagnostics | awk '{print $1}' | sort | uniq -c | tr '\\n' ' '")
    res["menu_names"] = r.sh("grep -h '^Name=' /usr/local/share/applications/*.desktop | tr '\\n' ' '")
    res["rebooted_by_installer"] = getattr(r, "rebooted", None)
    # RAM a riposo sul sistema installato (autologin attivato solo in autotest): 120 s dopo l'avvio di Plasma
    up = r.sh("for i in $(seq 1 600); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; pgrep -x 'plasmashell|horizon-shell' >/dev/null && echo up || echo down", 900)
    res["plasma"] = up
    if up.endswith("up"):
        time.sleep(120)
        res["ram"] = r.sh("awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}/Shmem:/{s=$2}/SwapTotal/{st=$2}/SwapFree/{sf=$2}"
                          "END{printf \"used=%d MiB shmem=%d MiB swap_used=%d MiB\", (t-a)/1024, s/1024, (st-sf)/1024}' /proc/meminfo")
        res["top_uss"] = r.sh("for f in /proc/[0-9]*/smaps_rollup; do awk -v c=\"$(cat ${f%/*}/comm 2>/dev/null)\" "
                              "'/^Private_Clean:/{u+=$2}/^Private_Dirty:/{u+=$2}END{if(u>0)printf \"%d %s\\n\",u/1024,c}' $f 2>/dev/null; "
                              "done | sort -rn | head -12 | tr '\\n' ';'")
    print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(r.out, "verify.json"), "w"), indent=2, ensure_ascii=False)
    r.shot("desktop-installato")
    ok = (not res["missing"] and not res["unwanted_present"] and res["install_type"] == INSTALL_TYPE.get(mode, mode)
          and ("firefox" if mode in ("workstation", "lowspec") else "org.horizon.browser") in res["browser"].splitlines()[-1]
          and "horizon-browser" in res["horizon_apps"] and "horizon-appstore" in res["horizon_apps"] and "Specsheet" in res["horizon_apps"]
          and "enabled enabled enabled" in res["timers"]
          and (mode not in ("workstation", "lowspec") or res["variant"].startswith("workstation")))
    print("ESITO:", "OK" if ok else "FALLITO", flush=True)
    return ok

# --- "Installa e conserva tutto" (0.3.0.1) -----------------------------------------------------------
# 1) install: la versione vecchia (HZ_ISO=horizon-os-0.3.0-amd64.iso) in modalità tipica
# 2) seed:    sul sistema installato si mettono file, impostazioni, una rete Wi-Fi e un nome del PC
# 3) keep:    con la ISO nuova (HZ_ISO2) si sceglie "Installa e conserva tutto" nella pagina Disco
# 4) verify:  stesso utente e password, file e impostazioni ancora lì, sistema nuovo
KEEP_FILES = {"Documenti/prova-conserva.txt": "ciao, file di prima",
              ".config/horizon-prova.conf": "tema=viola",
              "Giochi/salvataggio.dat": "livello=42"}


def sudo(e, cmd):
    return f"echo '{e['TEST_PASSWORD']}' | sudo -S -p '' sh -c \"{cmd}\""


def phase_seed(fw, r, e):
    start(r.name, boot="disk", keep_vars=True, mode=fw)
    r.login(e["TEST_USER"], e["TEST_PASSWORD"])
    for f, txt in KEEP_FILES.items():
        r.sh(f"mkdir -p ~/$(dirname {f}) && printf '%s' '{txt}' > ~/{f}")
    r.sh("dd if=/dev/urandom of=~/Giochi/grande.bin bs=1M count=64 status=none; sha256sum ~/Giochi/grande.bin > ~/Giochi/grande.sha")
    r.sh(sudo(e, "nmcli connection add type wifi ifname '*' con-name CasaProva ssid CasaProva >/dev/null; "
                 "hostnamectl set-hostname pc-di-prova"))
    seed = {"id": r.sh("id"), "hash": r.sh(sudo(e, f"getent shadow {e['TEST_USER']} | cut -d: -f2")),
            "os": r.sh("grep PRETTY /etc/os-release"), "flatpak": r.sh("flatpak list --app --columns=application | sort | tr '\\n' ' '"),
            "sha": r.sh("cat ~/Giochi/grande.sha | cut -d' ' -f1")}
    json.dump(seed, open(os.path.join(r.out, "seed.json"), "w"), indent=2, ensure_ascii=False)
    print("[test] seed:", json.dumps(seed, ensure_ascii=False), flush=True)
    r.sh("sync")
    vm.cmd_stop(argparse.Namespace(name=r.name))


def phase_keep(fw, r, e):
    if not os.environ.get("HZ_RESUME"):      # HZ_RESUME=1: la carta è già stata scelta
        iso = os.environ["HZ_ISO2"]
        start(r.name, iso=os.path.join(ROOT, "out", iso), diag=True, mode=fw)   # stesso disco, niente new_disk
        r.login("horizon")
        r.sh("until nmcli -t general status | grep -q '^connected'; do sleep 2; done", 600)
        r.sh("until pgrep -x calamares >/dev/null; do sleep 3; done", 900)
        time.sleep(45)
        found = r.sh("sudo cat /run/horizon-installer/systems.json | python3 -c \"import json,sys;"
                     "print([(s['kind'],s['name'],s['ok'],s.get('users')) for s in json.load(sys.stdin)])\"")
        print("[test] sistemi trovati:", found, flush=True)
        r.shot("benvenuto")
        r.click(START, 12); r.shot("disco")
        r.click(FOUND, 3); r.shot("disco-passaggio")      # seconda carta = primo sistema trovato
        r.sh("until sudo grep -q 'riapro l.installer con /etc/calamares/keep' /var/log/horizon-installer.log; do sleep 2; done", 120)
    r.sh("sleep 3; until pgrep -x calamares >/dev/null; do sleep 2; done", 120)
    time.sleep(40); r.shot("conserva")
    r.click(NEXT, 10); r.shot("posizione")
    r.click(NEXT, 10); r.shot("tastiera")
    r.click(NEXT, 12)
    r.click(MODECARD["typical"], 3); r.shot("tipo")
    r.click(NEXT, 12)
    r.click(GPU_MESA, 3); r.shot("driver")
    r.click(NEXT, 15); r.shot("riepilogo")
    r.click(NEXT, 6); r.shot("conferma")
    r.key("ret"); time.sleep(20); r.shot("installazione")
    wait_install(r)


def phase_keepverify(fw, r, e):
    ok = phase_verify("typical", fw, r, e)            # stesse verifiche dell'installazione normale
    seed = json.load(open(os.path.join(r.out, "seed.json")))
    # phase_verify ha già fatto il login con utente e password di prima
    res = {"files": {}}
    for f, txt in KEEP_FILES.items():
        res["files"][f] = r.sh(f"cat ~/{f} 2>&1") == txt
    res["sha_ok"] = r.sh("cut -d' ' -f1 ~/Giochi/grande.sha; sha256sum ~/Giochi/grande.bin | cut -d' ' -f1 | sed 's/^/=/'")
    res["sha_ok"] = res["sha_ok"].count(seed["sha"]) == 2
    res["id"] = r.sh("id"); res["id_same"] = res["id"].split()[0] == seed["id"].split()[0]
    res["hash_same"] = r.sh(sudo(e, f"getent shadow {e['TEST_USER']} | cut -d: -f2")) == seed["hash"]
    res["sudo"] = r.sh(sudo(e, "id -u"))
    res["hostname"] = r.sh("hostname")
    res["wifi"] = r.sh("nmcli -t -f NAME connection show | grep -c CasaProva || true")
    res["flatpak"] = r.sh("flatpak list --app --columns=application | sort | tr '\\n' ' '")
    res["os_before"], res["os_after"] = seed["os"], r.sh("grep PRETTY /etc/os-release")
    res["leftovers"] = r.sh("ls -A / | tr '\\n' ' '; ls -d /.horizon-conserva 2>&1 | tail -1")
    res["keep_log"] = r.sh("grep -i horizonkeep /var/log/horizon/installer.log 2>/dev/null | tail -5; true")
    print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(r.out, "keep-verify.json"), "w"), indent=2, ensure_ascii=False)
    kok = (all(res["files"].values()) and res["sha_ok"] and res["id_same"] and res["hash_same"]
           and res["sudo"].endswith("0") and res["hostname"] == "pc-di-prova" and res["wifi"].endswith("1")
           and res["flatpak"] == seed["flatpak"] and res["os_after"] != res["os_before"])
    print("ESITO CONSERVA:", "OK" if kok else "FALLITO", flush=True)
    return ok and kok


# --- accanto a Windows --------------------------------------------------------------------------------
# Un FINTO Windows (partizioni e file come quelli veri, ma non si avvia): prova che l'installer lo trova, restringe la
# sua partizione senza perdere file e lo mette nel menu di avvio. Non prova l'avvio di un Windows vero.
WIN_DISK = "80G"
WIN_PREP = """set -e
sfdisk -q /dev/vda <<S
label: gpt
size=100M,type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B,name="EFI system partition"
size=16M,type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE,name="Microsoft reserved partition"
size=79G,type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7,name="Basic data partition"
type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC
S
udevadm settle
mkfs.vfat -F32 /dev/vda1; mkfs.ntfs -Q -L Windows /dev/vda3; mkfs.ntfs -Q -L Recovery /dev/vda4
mkdir -p /w /e; mount -t ntfs3 /dev/vda3 /w || mount -t ntfs-3g /dev/vda3 /w; mount /dev/vda1 /e
mkdir -p /w/Windows/System32/config /w/Users/Mario/Documents /w/ProgramData /e/EFI/Microsoft/Boot /e/EFI/Boot
echo k > /w/Windows/System32/ntoskrnl.exe; echo w > /w/Windows/System32/winload.efi; echo s > /w/Windows/System32/config/SOFTWARE
cp /usr/lib/shim/shimx64.efi.signed /e/EFI/Microsoft/Boot/bootmgfw.efi 2>/dev/null || cp /cdrom/EFI/boot/bootx64.efi /e/EFI/Microsoft/Boot/bootmgfw.efi
echo b > /e/EFI/Microsoft/Boot/BCD
for i in 1 2 3 4 5 6; do dd if=/dev/urandom of=/w/Users/Mario/Documents/$i.bin bs=1M count=100 status=none; done
cd /w/Users/Mario/Documents; sha256sum *.bin > prova.sha; cd /; sync; umount /w /e; echo WINOK
"""


def phase_winprep(r):
    start(r.name, iso=os.path.join(ROOT, "out", os.environ["HZ_ISO"]), new_disk=True, disk=WIN_DISK, diag=True)
    r.login("horizon")
    r.sh("sudo systemctl mask --runtime poweroff.target; sudo systemctl stop sddm; sleep 3", 60)
    b = base64.b64encode(WIN_PREP.encode()).decode()
    r.sh(": > /tmp/w.b64")
    for i in range(0, len(b), 600):
        r.sh(f"printf %s {b[i:i + 600]} >> /tmp/w.b64")
    out = r.sh("base64 -d /tmp/w.b64 | sudo bash 2>&1 | tail -5", 600)
    print("[test] finto Windows:", out, flush=True)
    vm.cmd_stop(argparse.Namespace(name=r.name))
    if "WINOK" not in out:
        raise RuntimeError("finto Windows non preparato")


def phase_wininstall(r, e):
    start(r.name, iso=os.path.join(ROOT, "out", os.environ["HZ_ISO"]), disk=WIN_DISK, diag=True, keep_vars=True)
    r.login("horizon")
    r.sh("until nmcli -t general status | grep -q '^connected'; do sleep 2; done", 600)
    r.sh("until pgrep -x calamares >/dev/null; do sleep 3; done", 900)
    time.sleep(int(os.environ.get("HZ_SLOW", 45)))      # con un'altra VM accesa l'installer ci mette di più ad aprirsi
    print("[test] sistemi trovati:", r.sh("sudo cat /run/horizon-installer/systems.json | cut -c1-600"), flush=True)
    r.click(START, 12); r.shot("disco")
    r.click(FOUND, 3)
    r.sh("until sudo grep -q 'riapro l.installer con /etc/calamares/windows' /var/log/horizon-installer.log; do sleep 2; done", 120)
    r.sh("sleep 3; until pgrep -x calamares >/dev/null; do sleep 2; done", 120)
    time.sleep(int(os.environ.get("HZ_SLOW", 40))); r.shot("accanto")
    r.click(NEXT, 15); r.shot("posizione")
    r.click(NEXT, 10); r.shot("tastiera")
    r.click(NEXT, 20); r.shot("partizioni")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=list(EXPECT) + ["keep", "windows"])
    ap.add_argument("--fw", default="uefi", choices=["uefi", "sb", "bios"])
    ap.add_argument("--phase", default="all", choices=["all", "install", "verify", "seed", "keep", "winprep"])
    ap.add_argument("--mem", type=int, default=None, help="RAM della VM in MiB (8192; 4096 per lowspec)")
    a = ap.parse_args()
    global MEM
    MEM = a.mem or (4096 if a.mode == "lowspec" else 8192)
    e = env()
    name = os.environ.get("HZ_RUN") or (a.mode if a.fw == "uefi" else f"{a.mode}-{a.fw}")   # HZ_RUN: altro nome per disco e cartella
    r = Run(f"inst-{name}", os.path.join(vm.RUNS, f"install-{name}"))
    if a.mode == "windows":   # si ferma alla pagina Partizioni: la partizione da restringere si sceglie a mano
        phase_winprep(r)
        phase_wininstall(r, e)
        return
    if a.mode == "keep":   # HZ_ISO = versione vecchia, HZ_ISO2 = versione con "Installa e conserva tutto"
        if a.phase in ("all", "install"):
            phase_install("typical", a.fw, r, e)
        if a.phase in ("all", "seed"):
            phase_seed(a.fw, r, e)
        if a.phase in ("all", "keep"):
            phase_keep(a.fw, r, e)
        if a.phase in ("all", "verify"):
            ok = phase_keepverify(a.fw, r, e)
            vm.cmd_stop(argparse.Namespace(name=r.name))
            sys.exit(0 if ok else 1)
        return
    if a.phase in ("all", "install"):
        phase_install(a.mode, a.fw, r, e)
    if a.phase in ("all", "verify"):
        ok = phase_verify(a.mode, a.fw, r, e)
        vm.cmd_stop(argparse.Namespace(name=r.name))
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
