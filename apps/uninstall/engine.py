#!/usr/bin/env python3
"""Disinstalla Horizon OS (1.0.0).

  horizon-uninstall check [--json]                      cosa c'è sul PC e cosa si può fare
  sudo horizon-uninstall prepare --recovery online      scarica Horizon Recovery, la verifica e prepara la rimozione
  sudo horizon-uninstall prepare --recovery FILE.iso    come sopra, con una Horizon Recovery già scaricata
  sudo horizon-uninstall prepare --recovery none        prepara la rimozione senza Horizon Recovery
  sudo horizon-uninstall cancel                         ci ripensa: toglie il piano (possibile fino al riavvio)

La rimozione vera la fa l'initramfs al riavvio (initramfs/horizon-uninstall): un sistema acceso non può
cancellare sé stesso. "prepare" non tocca niente del sistema: scrive /.horizon-uninstall (il piano) e
/horizon-recovery (la Recovery), e aggiorna l'initramfs. I file in /home restano sempre.
"""
import argparse
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
WORK = "/.horizon-uninstall"
RECOVERY = "/horizon-recovery"
FILES = ("vmlinuz", "initrd", "filesystem.squashfs")
APP_ID = "HORIZON-RECOVERY"
ASSET_RE = re.compile(r"^horizon-recovery-([0-9][0-9A-Za-z.~+-]*?)-amd64\.iso$")
KEEP_ETC = ("passwd", "shadow", "group", "gshadow", "hostname", "fstab", "machine-id", "locale.conf",
            "default/keyboard", "timezone", "NetworkManager/system-connections", "netplan")
MIN_RAM = 3_600_000_000          # la Recovery sul disco gira tutta in RAM


def _updater():
    """Riusa firma, lettura delle ISO e accesso alle release dell'app Aggiornamenti."""
    p = os.path.join(HERE, "..", "updater", "engine.py")
    spec = importlib.util.spec_from_file_location("hz_updater", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


upd = _updater()
Fail = upd.Fail
upd.LOG = "/var/log/horizon/uninstall.log"
progress, say = upd.progress, upd.say


def out(*cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, "LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


# ------------------------------------------------------------------ che PC è
def parse_efi(text, partuuids, own=("\\efi\\ubuntu\\",), fallback="\\efi\\boot\\"):
    """Voci di avvio UEFI -> (nostre, altre). Contano solo quelle con un file .efi su una partizione presente."""
    mine, others = [], []
    for line in text.splitlines():
        m = re.match(r"^Boot([0-9A-Fa-f]{4})\*?\s+(.*)$", line)
        if not m:
            continue
        num, rest = m.group(1), m.group(2)
        d = re.search(r"HD\(\d+,GPT,([0-9A-Fa-f-]{36}),[^)]*\)/?(?:File\()?(\\[^)\t]*?\.efi)", rest, re.I)
        if not d or d.group(1).lower() not in partuuids:
            continue
        label = re.split(r"\t|HD\(", rest)[0].strip()
        path = d.group(2).lower()
        if any(path.startswith(o) for o in own):
            mine.append(num)
        elif not path.startswith(fallback):
            others.append({"num": num, "label": label})
    return mine, others


def findmnt(path):
    try:
        return json.loads(out("findmnt", "-J", "-o", "SOURCE,FSTYPE,UUID,FSROOT", path))["filesystems"][0]
    except (ValueError, KeyError, IndexError):
        return {}


def check():
    root, boot, esp = findmnt("/"), findmnt("/boot"), findmnt("/boot/efi")
    dev = re.sub(r"\[.*\]$", "", root.get("source") or "")
    chain = out("lsblk", "-s", "-n", "-r", "-o", "TYPE", dev).split()
    uefi = os.path.isdir("/sys/firmware/efi")
    partuuids = {os.path.basename(p).lower() for p in glob.glob("/dev/disk/by-partuuid/*")}
    mine, others = parse_efi(out("efibootmgr"), partuuids) if uefi else ([], [])
    ntfs = [x for x in out("lsblk", "-rno", "FSTYPE,PARTTYPENAME").splitlines() if x.startswith("ntfs") and "ecovery" not in x]
    st = os.statvfs("/")
    mem = 0
    for line in open("/proc/meminfo"):
        if line.startswith("MemTotal:"):
            mem = int(line.split()[1]) * 1024
    info = {"root": dev, "fs": root.get("fstype") or "", "uuid": root.get("uuid") or "", "subvol": (root.get("fsroot") or "/").lstrip("/"),
            "encrypted": "crypt" in chain, "uefi": uefi, "boot_uuid": boot.get("uuid") or "", "esp_uuid": esp.get("uuid") or "",
            "efi_mine": mine, "others": [o["label"] for o in others] or (["Windows"] if not uefi and ntfs else []),
            "free": st.f_bavail * st.f_frsize, "ram": mem, "armed": os.path.exists(f"{WORK}/plan"),
            "live": os.path.isdir("/cdrom/casper"), "recovery_problem": "", "problem": ""}
    if info["live"]:
        info["problem"] = "Horizon OS non è installato su questo PC: stai usando il supporto di installazione."
    elif info["fs"] not in ("ext4", "btrfs", "xfs"):
        info["problem"] = f"Il disco usa un formato non previsto ({info['fs'] or 'sconosciuto'})."
    if info["encrypted"]:
        info["recovery_problem"] = ("Il disco è cifrato: Horizon Recovery non può stare al suo interno. "
                                    "Puoi disinstallare senza, e usare Horizon Recovery da una chiavetta USB.")
    elif mem < MIN_RAM:
        info["recovery_problem"] = "Horizon Recovery sul disco ha bisogno di almeno 4 GB di RAM. Puoi usarla da una chiavetta USB."
    return info


# ------------------------------------------------------------------ Horizon Recovery
def recovery_online():
    """La Horizon Recovery più recente fra le release (non bozze né pre-release)."""
    cfg = upd.online_config()
    with upd._get(f"https://api.github.com/repos/{cfg['repo']}/releases?per_page=30") as r:
        rels = json.load(r)
    found = []
    for rel in rels:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        for a in rel.get("assets", []):
            m = ASSET_RE.match(a["name"])
            if m:
                found.append({"version": m.group(1), "name": a["name"], "size": a["size"], "url": a["browser_download_url"]})
    found.sort(key=lambda i: upd.vtuple(i["version"]), reverse=True)
    if not found:
        raise Fail("Horizon Recovery non è ancora disponibile online: scegli un file già scaricato oppure continua senza")
    return found[0]


def download(item, dest):
    need = item["size"] * 2 + 500_000_000
    st = os.statvfs(os.path.dirname(dest))
    if st.f_bavail * st.f_frsize < need:
        raise Fail(f"spazio insufficiente: servono {need / 1e9:.1f} GB liberi")
    done = 0
    with upd._get(item["url"], timeout=60) as r, open(dest, "wb") as f:
        for chunk in iter(lambda: r.read(1 << 18), b""):
            f.write(chunk)
            done += len(chunk)
            progress(2 + 58 * done / max(1, item["size"]), f"Download di Horizon Recovery ({done / 1e6:.0f} di {item['size'] / 1e6:.0f} MB)")
    if done != item["size"]:
        raise Fail("download incompleto: controlla la connessione e riprova")


def is_recovery_iso(path):
    hdr = upd.iso_header(path)
    return bool(hdr and hdr[1].startswith(APP_ID))


def install_recovery(iso, dest=RECOVERY):
    """Copia vmlinuz, initrd e filesystem.squashfs in dest e poi verifica LE COPIE con la firma di Horizon."""
    if not is_recovery_iso(iso):
        raise Fail("il file scelto non è Horizon Recovery (si chiama horizon-recovery-VERSIONE-amd64.iso)")
    mnt = "/run/horizon-uninstall-iso"
    os.makedirs(mnt, exist_ok=True)
    upd.sh(["mount", "-o", "loop,ro,nodev,nosuid,noexec", iso, mnt])
    tmp = dest + ".new"
    try:
        with open(f"{mnt}/SHA256SUMS", "rb") as f:
            sums_raw = f.read()
        with open(f"{mnt}/SHA256SUMS.sig", "rb") as f:
            sig = f.read()
        if not upd.verify_signature(sums_raw, sig):
            raise Fail("la firma di Horizon Recovery non è valida: il file è danneggiato o non viene da Horizon")
        sums = upd.parse_sums(sums_raw.decode())
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, mode=0o755)
        total = sum(os.path.getsize(f"{mnt}/horizon-recovery/{f}") for f in FILES)
        done = 0
        for name in FILES:
            h = hashlib.sha256()
            with open(f"{mnt}/horizon-recovery/{name}", "rb") as a, open(f"{tmp}/{name}", "wb") as b:
                for chunk in iter(lambda: a.read(1 << 20), b""):
                    b.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    progress(62 + 18 * done / total, "Copia e verifica di Horizon Recovery")
                b.flush()
                os.fsync(b.fileno())
            if h.hexdigest() != sums.get(f"horizon-recovery/{name}"):
                raise Fail(f"Horizon Recovery è danneggiata ({name}): scaricala di nuovo")
        shutil.rmtree(dest, ignore_errors=True)
        os.rename(tmp, dest)
    except OSError as e:
        raise Fail(f"copia di Horizon Recovery non riuscita ({e.strerror or e})") from e
    finally:
        subprocess.run(["umount", "-l", mnt], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ menu di avvio dopo la rimozione
def keyboard():
    try:
        with open("/etc/default/keyboard") as f:
            m = re.search(r'^XKBLAYOUT="?([a-z]+)', f.read(), re.M)
        return m.group(1) if m else "it"
    except OSError:
        return "it"


THEME = """insmod all_video
insmod gfxterm
insmod png
insmod jpeg
insmod gfxmenu
set gfxmode=auto
if loadfont $prefix/themes/horizon/dejavu_regular_16.pf2; then
  loadfont $prefix/themes/horizon/dejavu_regular_20.pf2
  loadfont $prefix/themes/horizon/dejavu_bold_20.pf2
  loadfont $prefix/themes/horizon/dejavu_bold_24.pf2
  terminal_output gfxterm
  set theme=$prefix/themes/horizon/theme.txt
  export theme
fi"""


def grub_cfg(info, recovery, others_cfg="", kbd="it", relpath=RECOVERY):
    c = ["# Horizon Recovery: menu di avvio dopo la disinstallazione di Horizon OS", "insmod part_gpt", "insmod part_msdos",
         f"insmod {'ext2' if info['fs'] == 'ext4' else info['fs']}", THEME, "set default=0"]
    if recovery:
        args = f"boot=horizonrec hzrec.uuid={info['uuid']} hzrec.kbd={kbd}"
        if info.get("subvol"):
            args += f" hzrec.subvol={info['subvol']}"

        def entry(title, extra):
            return (f"menuentry \"{title}\" {{\n  search --no-floppy --fs-uuid --set=root {info['uuid']}\n  set gfxpayload=keep\n"
                    f"  linux {relpath}/vmlinuz {args} {extra}\n  initrd {relpath}/initrd\n}}")
        c += ["set timeout=4", "# HZREC-ENTRIES",
              entry("Horizon Recovery", "quiet nomodeset"),
              entry("Horizon Recovery (grafica alternativa)", "quiet"),
              entry("Horizon Recovery (diagnostica)", "nomodeset hzrec.debug console=tty0 console=ttyS0,115200n8")]
    else:
        c += ["set timeout=-1" if not others_cfg.strip() else "set timeout=8"]
    if others_cfg.strip():
        c.append(others_cfg.strip())
    if not recovery and not others_cfg.strip():
        c.append('menuentry "Horizon OS è stato disinstallato: inserisci una chiavetta USB e riavvia" {\n  reboot\n}')
    c += ['if [ "$grub_platform" = "efi" ]; then\n  menuentry "Impostazioni del PC (UEFI)" { fwsetup }\nfi',
          'menuentry "Riavvia" { reboot }', 'menuentry "Spegni" { halt }', ""]
    return "\n".join(c)


# ------------------------------------------------------------------ preparazione (root)
def prepare(source):
    info = check()
    want = source != "none"
    if info["problem"]:
        raise Fail(info["problem"])
    if want and info["recovery_problem"]:
        raise Fail(info["recovery_problem"])
    if not info["uuid"]:
        raise Fail("non riesco a riconoscere il disco del sistema")
    drop_plan()
    progress(1, "Controllo del sistema")
    try:
        if want:
            get_recovery(source)
        write_plan(info, want)
    except BaseException:
        drop_plan()
        raise


def get_recovery(source):
    if source != "online":
        return install_recovery(source)
    tmp = "/var/lib/horizon/horizon-recovery.iso"
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    try:
        try:
            download(recovery_online(), tmp)
        except OSError as e:
            raise Fail(f"nessuna connessione con il server ({e})") from e
        install_recovery(tmp)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def work_dir():
    """Cartella del piano: non si può elencare, ma chiunque può vedere se il piano c'è. Con 0700 la scheda di Impostazioni,
    che gira come utente, non sapeva che la disinstallazione era pronta (fino alla 1.0.1)."""
    os.makedirs(WORK)
    os.chmod(WORK, 0o711)


def write_plan(info, want):
    progress(82, "Preparazione della rimozione")
    work_dir()
    for rel in KEEP_ETC:
        src = os.path.join("/etc", rel)
        if os.path.exists(src):
            dst = os.path.join(WORK, "etc", rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            upd.sh(["cp", "-aL", src, dst])
    os.chmod(f"{WORK}/etc", 0o755)
    with open("/etc/os-release", encoding="utf-8") as f:
        osr = re.sub(r"^PRETTY_NAME=.*$", 'PRETTY_NAME="Horizon OS (disinstallato)"', f.read(), flags=re.M)
    with open(f"{WORK}/etc/os-release", "w", encoding="utf-8") as f:
        f.write(osr)

    others_cfg = ""
    if not info["uefi"] or want or not info["others"]:   # voci per gli altri sistemi (Windows, altri Linux) nel menu
        p = subprocess.run(["bash", "-c", "set -a; . /etc/default/grub; GRUB_DISABLE_OS_PROBER=false; "
                            "pkgdatadir=/usr/share/grub; /etc/grub.d/30_os-prober"], capture_output=True, text=True, env=upd.ENV)
        others_cfg = p.stdout if p.returncode == 0 else ""
    theme = "/usr/share/grub/themes/horizon"
    if os.path.isdir(theme):
        shutil.copytree(theme, "/boot/grub/themes/horizon", dirs_exist_ok=True)
    rel = (out("grub-mkrelpath", RECOVERY).strip() if want else "") or RECOVERY
    with open(f"{WORK}/grub.cfg", "w", encoding="utf-8") as f:
        f.write(grub_cfg(info, want, others_cfg, keyboard(), rel))
    chk = subprocess.run(["grub-script-check", f"{WORK}/grub.cfg"], capture_output=True, text=True, env=upd.ENV)
    if chk.returncode != 0:
        raise Fail("menu di avvio non valido: " + chk.stderr.strip())

    progress(86, "Preparazione dell'avvio (può servire qualche minuto)")
    upd.sh(["update-initramfs", "-u", "-k", "all"])
    for img in glob.glob("/boot/initrd.img-*"):
        if "local-bottom/horizon-uninstall" not in out("lsinitramfs", img, timeout=600):
            raise Fail(f"l'avvio non è pronto ({os.path.basename(img)})")

    drop = info["efi_mine"] if info["uefi"] and info["others"] and not want else []
    with open("/etc/machine-id") as f:
        machine = f.read().strip()
    plan = {"RECOVERY": "yes" if want else "no", "MACHINE": machine, "ROOT_UUID": info["uuid"],
            "BOOT_UUID": info["boot_uuid"], "ESP_UUID": info["esp_uuid"] if drop else "",
            "EFI_DROP": " ".join(drop), "REMOVE_GRUB": "yes" if drop else "no"}
    for k, v in plan.items():
        if not re.fullmatch(r"[0-9A-Za-z .-]*", v):
            raise Fail(f"valore inatteso nel piano ({k})")
    subprocess.run(["sync"], check=False)
    # il piano per ultimo: finché non c'è, al riavvio non succede niente
    with open(f"{WORK}/plan.new", "w") as f:
        f.write("".join(f"{k}='{v}'\n" for k, v in plan.items()))
        f.flush()
        os.fsync(f.fileno())
    os.rename(f"{WORK}/plan.new", f"{WORK}/plan")
    softlock()                       # con il piano pronto SoftLock si toglie
    subprocess.run(["sync"], check=False)


def softlock():
    """Horizon SoftLock guarda da solo se c'è un piano: toglie o rimette le protezioni."""
    p = os.path.join(HERE, "..", "softlock", "engine.py")
    if os.path.exists(p):
        subprocess.run([sys.executable, p, "apply"], capture_output=True)


def drop_plan():
    """Toglie piano e Recovery scritti da prepare (cartelle fisse, create solo da questo programma)."""
    if os.path.exists(f"{WORK}/plan"):
        os.remove(f"{WORK}/plan")
    shutil.rmtree(WORK, ignore_errors=True)
    shutil.rmtree(RECOVERY, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="horizon-uninstall", description="Disinstalla Horizon OS conservando i file personali")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("prepare")
    p.add_argument("--recovery", required=True, metavar="online|none|FILE.iso")
    sub.add_parser("cancel")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            print(json.dumps(check(), ensure_ascii=False, indent=None if a.json else 1))
            return 0
        if os.geteuid() != 0:
            raise Fail("servono i privilegi di amministratore")
        os.makedirs(os.path.dirname(upd.LOG), exist_ok=True)
        if a.cmd == "prepare":
            prepare(a.recovery if a.recovery in ("online", "none") else os.path.abspath(a.recovery))
            progress(100, "Pronto")
        else:
            drop_plan()
            softlock()
        say("DONE")
        return 0
    except Fail as e:
        say("ERROR", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
