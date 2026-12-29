#!/usr/bin/env python3
"""Horizon SoftLock: blocca le impostazioni del BIOS/UEFI da Horizon OS e l'installazione di un altro sistema sopra Horizon OS.
Si comanda dalla scheda "Horizon SoftLock" di Impostazioni (apps/settings/softlock).

  horizon-softlock status [--json]      attivo o no, e cosa protegge
  sudo horizon-softlock on | off        attiva o disattiva
  sudo horizon-softlock apply           rimette le protezioni (all'avvio e allo spegnimento)

Con SoftLock attivo:
  - Horizon OS non apre le impostazioni del BIOS/UEFI: né dal menu di spegnimento, né con systemctl (anche da root: la
    richiesta viene tolta allo spegnimento), né dal menu di GRUB, né con fwupd (system/40-horizon-softlock.rules);
  - le chiavette USB e la rete stanno dopo i sistemi installati nell'ordine di avvio UEFI;
  - le partizioni di Horizon OS hanno l'attributo GPT "RequiredPartition" (richiesta dal PC);
  - collegando una chiavetta di installazione arriva un avviso;
  - Horizon Recovery non prepara un altro sistema finché SoftLock non è disattivato (qui o nella Recovery).

È un blocco "soft": il tasto del BIOS e il menu di avvio all'accensione arrivano prima di Horizon OS, che non può
fermarli. Il blocco completo è la password del BIOS/UEFI, che si mette dal BIOS: qui si legge solo se c'è. Non si usano password del disco: perderle vuol dire
perdere i file. Si disattiva anche con "Disinstalla Horizon OS".
"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
STATE = "/etc/horizon/softlock"                 # "off" = disattivato; assente o altro = attivo
PLAN = "/.horizon-uninstall/plan"
EVENT = "/run/horizon/softlock-usb"
FLAG = "RequiredPartition"
OS_INDICATIONS = "/sys/firmware/efi/efivars/OsIndications-8be4df61-93ca-11d2-aa0d-00e098032b8c"
BOOT_TO_FW = 1                                  # EFI_OS_INDICATIONS_BOOT_TO_FW_UI
GRUBENV = "/boot/grub/grubenv"                  # letto da /etc/grub.d/31_horizon-bios
FW_ATTRS = "/sys/class/firmware-attributes"
ENV = {**os.environ, "LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}


class Fail(Exception):
    pass


def run(*cmd, check=False):
    p = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    if check and p.returncode != 0:
        raise Fail(f"{cmd[0]}: {(p.stderr or p.stdout).strip()[-200:]}")
    return p.stdout


def enabled():
    try:
        with open(STATE) as f:
            return f.read().strip() != "off"
    except OSError:
        return True


def live():
    return os.path.isdir("/cdrom/casper")


# ------------------------------------------------------------------ impostazioni del BIOS/UEFI
def without_fw(raw):
    """Variabile OsIndications senza la richiesta di aprire il BIOS, o None se non c'era. Gli altri bit restano (aggiornamenti firmware)."""
    if len(raw) != 12:
        return None
    val = int.from_bytes(raw[4:], "little")
    return raw[:4] + (val & ~BOOT_TO_FW).to_bytes(8, "little") if val & BOOT_TO_FW else None


def cancel_fw():
    try:
        with open(OS_INDICATIONS, "rb") as f:
            new = without_fw(f.read())
    except FileNotFoundError:
        return
    if new:
        fd = os.open(OS_INDICATIONS, os.O_WRONLY)      # efivarfs: una sola scrittura, senza troncare
        try:
            os.write(fd, new)
        finally:
            os.close(fd)


def grub_entry(on):
    """Nasconde o rimette la voce del BIOS nel menu di GRUB."""
    if not os.path.isdir(os.path.dirname(GRUBENV)):
        return
    want = "horizon_softlock=" + ("on" if on else "off")
    if want not in run("grub-editenv", GRUBENV, "list").splitlines():
        run("grub-editenv", GRUBENV, "set", want, check=True)


def bios_password():
    """True/False se il PC dice se c'è una password di amministratore del BIOS (alcuni Dell, HP, Lenovo); altrimenti None."""
    found = None
    for p in glob.glob(f"{FW_ATTRS}/*/authentication/*/"):
        try:
            with open(p + "role") as f:
                role = f.read().strip()
            with open(p + "is_enabled") as f:
                on = f.read().strip() == "1"
        except OSError:
            continue
        if role == "bios-admin":
            found = bool(found) or on
    return found


# ------------------------------------------------------------------ ordine di avvio
def boot_order(order, mine, installed):
    """Nuovo ordine, o None se va già bene: i sistemi installati (nell'ordine scelto dall'utente) prima di chiavette, DVD e rete."""
    if not mine:
        return None
    keep = [n for n in order if n in mine or n in installed]
    if not any(n in mine for n in keep):
        keep.insert(0, mine[0])
    new = keep + [n for n in order if n not in keep]
    return None if new == order else new


def fix_boot():
    if not os.path.isdir("/sys/firmware/efi"):
        return
    spec = importlib.util.spec_from_file_location("hz_uninstall", os.path.join(HERE, "..", "uninstall", "engine.py"))
    un = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(un)
    text = run("efibootmgr")
    ids = {x.lower() for x in os.listdir("/dev/disk/by-partuuid")} if os.path.isdir("/dev/disk/by-partuuid") else set()
    mine, others = un.parse_efi(text, ids)
    m = re.search(r"^BootOrder:\s*(\S+)", text, re.M)
    new = boot_order(m.group(1).split(",") if m else [], mine, [o["num"] for o in others])
    if new:
        run("efibootmgr", "-q", "-o", ",".join(new), check=True)


# ------------------------------------------------------------------ partizioni
def parts():
    """(disco, numero) delle partizioni GPT di /, /boot e /home, anche sotto cifratura."""
    found = []
    for mnt in ("/", "/boot", "/home"):
        src = re.sub(r"\[.*\]$", "", run("findmnt", "-nvo", "SOURCE", mnt).strip())
        if not src.startswith("/dev/"):
            continue
        for line in run("lsblk", "-s", "-n", "-r", "-o", "TYPE,PATH,PKNAME,PARTN,PTTYPE", src).splitlines():
            f = line.split(" ")
            if len(f) == 5 and f[0] == "part" and f[4] == "gpt" and f[2] and f[3]:
                item = (f"/dev/{f[2]}", f[3])
                if item not in found:
                    found.append(item)
    return found


def attrs(text, on):
    """Attributi GPT come li scrive sfdisk, con o senza il nostro; gli altri restano."""
    cur = [x for x in re.split(r"[\s,]+", text.strip()) if x]
    rest = [x for x in cur if x != FLAG]
    return ",".join(([FLAG] if on else []) + rest), (FLAG in cur) != on


def mark(on):
    for disk, n in parts():
        new, change = attrs(run("sfdisk", "--part-attrs", disk, n, check=True), on)
        if change:
            run("sfdisk", "-q", "--no-reread", "--no-tell-kernel", "--part-attrs", disk, n, new, check=True)


def apply():
    if live():
        return
    on = enabled() and not os.path.exists(PLAN)      # con la disinstallazione pronta il blocco è già tolto
    problems = []
    for step in (lambda: mark(on), lambda: grub_entry(on)) + ((cancel_fw, fix_boot) if on else ()):
        try:
            step()
        except (Fail, OSError) as e:
            problems.append(str(e))
    if problems:
        raise Fail("; ".join(problems))


def switch(on):
    if live():
        raise Fail("Horizon OS non è installato su questo PC")
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + ".new", "w") as f:
        f.write("on\n" if on else "off\n")
    os.chmod(STATE + ".new", 0o644)                 # lo legge anche la regola polkit
    os.replace(STATE + ".new", STATE)
    apply()


# ------------------------------------------------------------------ chiavette di installazione
def installer_stick(fs, label):
    """Riconosce una chiavetta di installazione da formato e nome, senza montarla. Quelle di Horizon non contano."""
    if re.match(r"(HORIZON|HZ_)", label, re.I):
        return False
    return fs in ("iso9660", "udf") or bool(re.match(r"(ventoy|vtoyefi|ccc?oma_|cpba_|cena_|esd-usb|win(dows)?[ _-]?1[01]|ubuntu|linux ?mint|fedora|debian|arch_)", label, re.I))


def usb_event(env):
    fs, label = env.get("ID_FS_TYPE", ""), env.get("ID_FS_LABEL", "")
    if live() or not enabled() or not installer_stick(fs, label):
        return
    os.makedirs(os.path.dirname(EVENT), exist_ok=True)
    with open(EVENT, "w") as f:
        f.write(label + "\n")
    os.chmod(EVENT, 0o644)


def notify():
    # Con -A notify-send aspetta il clic, anche per sempre: finché aspetta, il servizio è occupato e una seconda
    # chiavetta non darebbe nessun avviso. Quindi l'avviso resta 30 secondi e poi si chiude.
    try:
        out = subprocess.run(["notify-send", "-a", "Horizon SoftLock", "-i", "horizon-softlock", "-t", "30000",
                              "-A", "open=Apri SoftLock", "Horizon SoftLock è attivo",
                              "Hai collegato una chiavetta di installazione. Per mettere un altro sistema disattiva prima SoftLock, "
                              "oppure vai in Impostazioni → Disinstalla Horizon OS."], capture_output=True, text=True, timeout=35).stdout
    except subprocess.TimeoutExpired:
        return
    if out.strip() == "open":
        subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "horizon-softlock-gui"])


def main(argv):
    cmd = argv[0] if argv else "status"
    try:
        if cmd == "status":
            st = {"enabled": enabled(), "live": live(), "uefi": os.path.isdir("/sys/firmware/efi"), "gpt": bool(parts()), "bios_password": bios_password()}
            print(json.dumps(st) if "--json" in argv else ("SoftLock attivo" if st["enabled"] else "SoftLock disattivato"))
        elif cmd == "notify":
            notify()
        elif cmd not in ("on", "off", "apply", "usb"):
            print(__doc__)
            return 2
        elif os.geteuid() != 0:
            raise Fail("servono i privilegi di amministratore")
        elif cmd == "apply":
            apply()
        elif cmd == "usb":
            usb_event(os.environ)
        else:
            switch(cmd == "on")
        return 0
    except Fail as e:
        print("ERROR", e)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
