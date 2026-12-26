#!/usr/bin/env python3
"""Horizon Recovery — motore (root).

  engine.py status                 PC, dischi, memoria, rete (JSON)
  engine.py wifi-list              reti Wi-Fi (JSON)
  engine.py wifi-connect SSID      password dallo standard input
  engine.py files                  file ISO trovati su chiavette USB e nella Home (JSON)
  engine.py resolve ID             versione, dimensione e hash del sistema da scaricare (JSON)
  engine.py plan                   richiesta JSON da stdin -> cosa succederà al disco (non cambia niente)
  engine.py prepare                richiesta JSON da stdin -> prepara il disco (PROGRESS/DONE/ERROR)

Come si installa un sistema senza chiavetta USB: il suo supporto di installazione viene scritto in una
partizione in fondo al disco (HZ_INSTALLER) e il PC parte da lì. Con "conserva i file" la partizione di
Horizon OS viene prima ristretta (i file in /home restano); con "cancella il disco" si riparte da zero.
La Recovery gira in RAM, quindi il disco è libero.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

MIB, GIB = 1 << 20, 1 << 30
RUN = "/run/hzrec"
KEY = "/usr/share/horizon/keys/horizon-update.pub"
KEYRING = "/usr/share/keyrings/ubuntu-archive-keyring.gpg"
LABEL = "HZ_INSTALLER"
WORK_LABEL = "HZ_WORK"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) horizon-recovery"}
ENV = {**os.environ, "LC_ALL": "C", "LANG": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}
GPT = {"esp": "C12A7328-F81F-11D2-BA4B-00A0C93EC93B", "linux": "0FC63DAF-8483-4772-8E79-3D69D8477DE4",
       "bios": "21686148-6449-6E6F-744E-656564454649", "data": "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7"}
REPO = "HorizonDEV-sbx/Horizon-OS"

CATALOG = {
    "horizon": {"name": "Horizon OS", "kind": "horizon", "min": 0},
    "ubuntu": {"name": "Ubuntu", "kind": "linux", "min": 25, "base": "https://releases.ubuntu.com/26.04/", "re": r"ubuntu-[\d.]+-desktop-amd64\.iso"},
    "kubuntu": {"name": "Kubuntu", "kind": "linux", "min": 25, "base": "https://cdimage.ubuntu.com/kubuntu/releases/26.04/release/", "re": r"kubuntu-[\d.]+-desktop-amd64\.iso"},
    "xubuntu": {"name": "Xubuntu", "kind": "linux", "min": 20, "base": "https://cdimage.ubuntu.com/xubuntu/releases/26.04/release/", "re": r"xubuntu-[\d.]+-desktop-amd64\.iso"},
    "lubuntu": {"name": "Lubuntu", "kind": "linux", "min": 20, "base": "https://cdimage.ubuntu.com/lubuntu/releases/26.04/release/", "re": r"lubuntu-[\d.]+-desktop-amd64\.iso"},
    "mint": {"name": "Linux Mint", "kind": "linux", "min": 25, "base": "https://mirrors.edge.kernel.org/linuxmint/stable/", "re": r"linuxmint-[\d.]+-cinnamon-64bit\.iso"},
    "windows11": {"name": "Windows 11", "kind": "windows", "min": 64},
    "windows10": {"name": "Windows 10", "kind": "windows", "min": 40},
    "custom": {"name": "Altro sistema", "kind": "linux", "min": 25},
}


class Fail(Exception):
    pass


def say(*p):
    print(*p, flush=True)
    try:
        with open("/var/log/horizon-recovery.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in p) + "\n")
    except OSError:
        pass


def progress(pct, msg):
    say("PROGRESS", int(pct), msg)


def run(*cmd, check=True, inp=None, ok=(0,), timeout=None):
    p = subprocess.run(cmd, input=inp, capture_output=True, text=True, env=ENV, timeout=timeout)
    if check and p.returncode not in ok:
        tail = (p.stderr or p.stdout).strip().splitlines()
        raise Fail(f"{cmd[0]}: {tail[-1] if tail else 'errore ' + str(p.returncode)}")
    return p.stdout


def ram():
    with open("/proc/meminfo") as f:
        return int(f.readline().split()[1]) * 1024


def uefi():
    return os.path.isdir("/sys/firmware/efi")


def up(n, a=MIB):
    return (n + a - 1) // a * a


def down(n, a=MIB):
    return n // a * a


def gb(n):
    return f"{n / GIB:.0f} GB"


# ------------------------------------------------------------------ dischi
class Mounted:
    def __init__(self, dev, opts="ro", fs=None):
        self.dev, self.opts, self.fs, self.dir = dev, opts, fs, None

    def __enter__(self):
        os.makedirs(RUN, exist_ok=True)
        self.dir = f"{RUN}/mnt-{os.path.basename(self.dev)}-{os.getpid()}-{time.monotonic_ns()}"
        os.makedirs(self.dir)
        cmd = ["mount", "-o", self.opts] + (["-t", self.fs] if self.fs else []) + [self.dev, self.dir]
        p = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
        if p.returncode != 0:
            os.rmdir(self.dir)
            self.dir = None
        return self.dir

    def __exit__(self, *a):
        if self.dir:
            subprocess.run(["sync"], check=False)
            if subprocess.run(["umount", self.dir], capture_output=True).returncode != 0:
                time.sleep(1)
                subprocess.run(["umount", "-l", self.dir], capture_output=True)
            try:
                os.rmdir(self.dir)
            except OSError:
                pass


def lsblk():
    cols = "NAME,PATH,TYPE,SIZE,MODEL,RM,RO,TRAN,PTTYPE,FSTYPE,LABEL,UUID,PARTLABEL,PARTTYPE,PARTUUID,PARTN,PARTFLAGS,START,LOG-SEC,MOUNTPOINTS"
    nodes = json.loads(run("lsblk", "-J", "-b", "-o", cols))["blockdevices"]
    for d in nodes:
        for n in [d] + (d.get("children") or []):
            if n.get("fstype") or n["type"] not in ("disk", "part", "loop"):
                continue
            # senza il database di udev lsblk non conosce file system e nomi: li chiede a blkid
            x = dict(ln.split("=", 1) for ln in run("blkid", "-p", "-o", "export", n["path"], check=False).splitlines() if "=" in ln)
            for k, v in (("fstype", "TYPE"), ("label", "LABEL"), ("uuid", "UUID"), ("pttype", "PTTYPE"), ("partlabel", "PART_ENTRY_NAME"),
                         ("parttype", "PART_ENTRY_TYPE"), ("partuuid", "PART_ENTRY_UUID"), ("partn", "PART_ENTRY_NUMBER"), ("partflags", "PART_ENTRY_FLAGS")):
                n[k] = n.get(k) or x.get(v)
    return nodes


def geometry(d):
    """Quello che serve a decide(): dimensioni in byte e partizioni in ordine."""
    sec = int(d.get("log-sec") or 512)
    parts = [{"path": p["path"], "n": int(p.get("partn") or 0), "start": int(p.get("start") or 0) * 512, "size": int(p["size"]),
              "fs": p.get("fstype") or "", "label": p.get("label") or "", "partlabel": p.get("partlabel") or "",
              "type": (p.get("parttype") or "").upper(), "uuid": p.get("uuid") or "", "partuuid": p.get("partuuid") or "", "flags": int(p.get("partflags") or "0", 16),
              "mounted": any(p.get("mountpoints") or [])} for p in d.get("children") or [] if p["type"] == "part"]
    return {"path": d["path"], "size": int(d["size"]), "sector": sec, "table": d.get("pttype") or "", "parts": sorted(parts, key=lambda p: p["start"])}


def is_ours(part):
    return part["partlabel"] in (LABEL, WORK_LABEL)


def softlock_file(m):
    """SoftLock attivo secondo il sistema installato in m (serve sui dischi MBR, che non hanno attributi)."""
    if not os.path.exists(f"{m}/usr/lib/horizon/apps/softlock/engine.py"):
        return False
    try:
        with open(f"{m}/etc/horizon/softlock") as f:
            return f.read().strip() != "off"
    except OSError:
        return True


def locked_parts(geo):
    """Partizioni Linux con l'attributo GPT "RequiredPartition" (bit 0), messo da Horizon SoftLock: si legge anche con il disco cifrato."""
    return [p for p in geo["parts"] if p.get("flags", 0) & 1 and p["fs"] in ("ext4", "btrfs", "xfs", "crypto_LUKS", "LVM2_member")]


def softlock_off(path):
    geo = next((d for d in disks() if d["path"] == path), None)
    if not geo or geo["busy"]:
        raise Fail("il disco non c'è più o è in uso")
    home = geo["home"]
    if home and home["softlock"]:
        for opts in ("rw,subvol=@", "rw"):
            with Mounted(home["path"], opts) as m:
                if m and os.path.isdir(f"{m}/etc"):
                    os.makedirs(f"{m}/etc/horizon", exist_ok=True)
                    with open(f"{m}/etc/horizon/softlock", "w") as f:
                        f.write("off\n")
                    break
        else:
            raise Fail("non riesco a scrivere sul disco di Horizon OS")
    for p in locked_parts(geo):
        keep = [x for x in re.split(r"[\s,]+", run("sfdisk", "--part-attrs", path, str(p["n"])).strip()) if x and x != "RequiredPartition"]
        run("sfdisk", "-q", "--no-reread", "--part-attrs", path, str(p["n"]), ",".join(keep))
    settle(path)


def home_of(geo):
    """La partizione dove stava Horizon OS (con la Recovery o con il sistema ancora installato)."""
    for p in geo["parts"]:
        if p["fs"] not in ("ext4", "btrfs", "xfs") or p["mounted"] or is_ours(p):
            continue
        for opts in ("ro",) if p["fs"] != "btrfs" else ("ro,subvol=@", "ro"):
            with Mounted(p["path"], opts) as m:
                if not m:
                    continue
                rec = os.path.exists(f"{m}/horizon-recovery/filesystem.squashfs")
                try:
                    with open(f"{m}/etc/os-release") as f:
                        ours = re.search(r"^ID=\"?horizon", f.read(), re.M) is not None
                except OSError:
                    ours = False
                if not (rec or ours):
                    continue
                st = os.statvfs(m)
                used = (st.f_blocks - st.f_bfree) * st.f_frsize
                try:
                    users = sorted(u for u in os.listdir(f"{m}/home") if u != "lost+found")
                except OSError:
                    users = []
                return {"path": p["path"], "used": used, "min": up(int(used * 1.1) + 2 * GIB), "recovery": rec, "users": users, "softlock": softlock_file(m),
                        "menu": os.path.exists(f"{m}/boot/grub/grub.cfg") and "HZREC-ENTRIES" in open(f"{m}/boot/grub/grub.cfg").read()}
    return None


def disks():
    out = []
    for d in lsblk():
        if d["type"] != "disk" or d["name"].startswith(("zram", "loop", "sr", "fd", "ram", "nbd")) or d.get("ro"):
            continue
        if d.get("rm") or d.get("tran") == "usb" or int(d["size"]) < 8 * GIB:
            continue                                    # chiavette e dischi esterni non si toccano
        geo = geometry(d)
        busy = any(p["mounted"] for p in geo["parts"]) or any(d.get("mountpoints") or [])
        others = []
        for p in geo["parts"]:
            if p["fs"] in ("ntfs", "BitLocker") and p["size"] > 15 * GIB:
                others.append("Windows")
        geo.update(model=(d.get("model") or "Disco").strip(), busy=busy, home=home_of(geo), others=sorted(set(others)))
        geo["softlock"] = bool(locked_parts(geo) or (geo["home"] and geo["home"]["softlock"]))
        out.append(geo)
    return out


# ------------------------------------------------------------------ decisioni (nessun accesso al disco: vedi tests/test_recovery.py)
def gaps(geo):
    """Spazi liberi (inizio, fine) allineati a 1 MiB, ignorando le partizioni di un tentativo precedente."""
    pos, out = MIB, []
    end = down(geo["size"] - MIB)
    for p in [p for p in geo["parts"] if not is_ours(p)]:
        if down(p["start"]) - pos >= MIB:
            out.append((pos, down(p["start"])))
        pos = max(pos, up(p["start"] + p["size"]))
    if end - pos >= MIB:
        out.append((pos, end))
    return out


def installer_size(kind, iso):
    # Windows: FAT32 con i file estratti e install.wim diviso; Linux/Horizon: la ISO così com'è
    return up(iso + GIB) if kind == "windows" else up(iso + 8 * MIB)


def decide(geo, home, os_id, mode, iso, is_uefi, want_os=None):
    """Cosa fare al disco. Tutto in byte. Solleva Fail con un motivo comprensibile."""
    info = CATALOG[os_id]
    kind, name = info["kind"], info["name"]
    if kind == "windows" and not is_uefi:
        raise Fail("questo PC si avvia in modalità BIOS: qui Windows si può installare solo da una chiavetta USB")
    inst = installer_size(kind, iso)
    need = info["min"] * GIB
    if kind == "windows":
        need = max(need, up(iso * 2 + 4 * GIB))          # spazio di lavoro: ISO e, se serve, install.wim riconvertito
    if mode == "erase":
        head = 513 * MIB + MIB
        room = down(geo["size"] - MIB) - head - inst
        floor = max(need, 25 * GIB)
        if room < floor:
            raise Fail(f"il disco è troppo piccolo per {name}: servono almeno {gb(head + inst + floor)}")
        return {"mode": "erase", "shrink": None, "installer": [head + room, inst], "free": [head, room], "os_min": floor, "os_max": room, "os_size": room}

    if geo["table"] not in ("gpt", "dos"):
        raise Fail("il disco non ha partizioni leggibili: usa «Cancella il disco»")
    if kind == "windows" and geo["table"] != "gpt":
        raise Fail("Windows richiede un disco GPT: usa «Cancella il disco»")
    mine = [p for p in geo["parts"] if not is_ours(p)]
    if geo["table"] == "dos":
        if any(p["type"] in ("0X5", "0XF", "0X85") for p in mine):
            raise Fail("il disco ha partizioni di vecchio tipo (estese): usa «Cancella il disco»")
        if len(mine) > (3 if kind == "horizon" else 2):
            raise Fail("il disco ha già troppe partizioni per il suo formato (MBR): usa «Cancella il disco»")
    best = max(gaps(geo), key=lambda g: g[1] - g[0], default=(0, 0))
    if best[1] - best[0] >= need + inst:
        room = best[1] - best[0] - inst
        return {"mode": "keep", "shrink": None, "installer": [best[1] - inst, inst], "free": [best[0], room], "os_min": room, "os_max": room, "os_size": room}

    if not home:
        raise Fail(f"non c'è abbastanza spazio libero sul disco per {name}: servono {gb(need + inst)}")
    p = next(x for x in geo["parts"] if x["path"] == home["path"])
    if p["fs"] != "ext4":
        raise Fail(f"la partizione dei tuoi file è {p['fs']} e non si può restringere da qui")
    after = [x["start"] for x in mine if x["start"] > p["start"]]
    end = down(min(after)) if after else down(geo["size"] - MIB)
    span = end - p["start"]
    room = span - home["min"] - inst                      # quanto può avere al massimo il nuovo sistema
    if room < need:
        miss = need - room
        raise Fail(f"i tuoi file occupano {gb(home['used'])} e non resta posto per {name}: mancano {gb(up(miss, GIB))}. "
                   "Sposta dei file su un disco esterno, oppure usa «Cancella il disco»")
    if kind == "horizon":
        size = 0                                         # Horizon OS torna nella sua partizione, accanto alla Home
    else:
        size = down(min(room, max(need, want_os or max(need, room // 2))))
    new = down(span - inst - size)
    shrink = {"path": p["path"], "n": p["n"], "from": p["size"], "to": min(new, p["size"])}
    if shrink["to"] == p["size"]:
        shrink = None
    return {"mode": "keep", "shrink": shrink, "installer": [end - inst, inst], "free": [p["start"] + new, size],
            "os_min": need if kind != "horizon" else 0, "os_max": room if kind != "horizon" else 0, "os_size": size}


# ------------------------------------------------------------------ rete e download
def get(url, headers=None, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout)


def online():
    for u in ("https://releases.ubuntu.com/", "https://github.com/"):
        try:
            with get(u, timeout=8):
                return True
        except (OSError, ValueError):
            continue
    return False


def head_size(url):
    with get(url) as r:
        return int(r.headers.get("Content-Length") or 0)


def newest(names):
    return max(names, key=lambda n: [int(x) for x in re.findall(r"\d+", n)])


def signed(data, sig, keyring):
    d = f"{RUN}/gpg-{os.getpid()}"
    os.makedirs(d, exist_ok=True)
    try:
        for n, b in (("a", data), ("s", sig)):
            with open(f"{d}/{n}", "wb") as f:
                f.write(b)
        return subprocess.run(["gpgv", "--keyring", keyring, f"{d}/s", f"{d}/a"], capture_output=True, env=ENV).returncode == 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


def ed25519_ok(data, sig):
    d = f"{RUN}/sig-{os.getpid()}"
    os.makedirs(d, exist_ok=True)
    try:
        for n, b in (("a", data), ("s", sig)):
            with open(f"{d}/{n}", "wb") as f:
                f.write(b)
        return subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", KEY, "-rawin", "-in", f"{d}/a", "-sigfile", f"{d}/s"],
                              capture_output=True, env=ENV).returncode == 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


def resolve(os_id):
    info = CATALOG[os_id]
    if info["kind"] == "horizon":
        with get(f"https://api.github.com/repos/{REPO}/releases?per_page=30", {"Accept": "application/vnd.github+json"}) as r:
            rels = json.load(r)
        for rel in rels:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            a = {x["name"]: x for x in rel["assets"]}
            for n, x in a.items():
                m = re.fullmatch(r"horizon-os-([\d.]+)-amd64\.iso", n)
                if m and int(m.group(1).split(".")[0]) >= 1:
                    if n + ".sha256" not in a or n + ".sha256.sig" not in a:
                        raise Fail("la versione online di Horizon OS non è firmata")
                    with get(a[n + ".sha256"]["browser_download_url"]) as r:
                        sums = r.read()
                    with get(a[n + ".sha256.sig"]["browser_download_url"]) as r:
                        sig = r.read()
                    if not ed25519_ok(sums, sig):
                        raise Fail("la firma di Horizon OS non è valida")
                    return {"name": f"Horizon OS {m.group(1)}", "file": n, "url": x["browser_download_url"], "size": x["size"],
                            "sha256": sums.decode().split()[0]}
        raise Fail("Horizon OS 1 non è ancora disponibile online: puoi usare un file ISO")
    if "base" not in info:
        raise Fail("questo sistema non si scarica da qui")
    base = info["base"]
    if os_id == "mint":
        with get(base) as r:
            vers = re.findall(r'href="(\d+(?:\.\d+)?)/"', r.read().decode())
        base += newest(vers) + "/"
        with get(base + "sha256sum.txt") as r:
            sums = r.read()
    else:
        with get(base + "SHA256SUMS") as r:
            sums = r.read()
        with get(base + "SHA256SUMS.gpg") as r:
            sig = r.read()
        if not signed(sums, sig, KEYRING):
            raise Fail(f"la firma di {info['name']} non è valida: riprova più tardi")
    found = {m.group(2): m.group(1) for m in re.finditer(r"^([0-9a-f]{64}) [ *](\S+)$", sums.decode(), re.M) if re.fullmatch(info["re"], m.group(2))}
    if not found:
        raise Fail(f"non trovo {info['name']} sul suo sito")
    f = newest(found)
    ver = re.search(r"-([\d.]+)-", f).group(1)
    return {"name": f"{info['name']} {ver}", "file": f, "url": base + f, "size": head_size(base + f), "sha256": found[f]}


def ms_url(url):
    """Le ISO di Windows si accettano solo da Microsoft, in https."""
    m = re.match(r"^https://([A-Za-z0-9.-]+)(?::443)?/", url or "")
    return bool(m and (m.group(1).lower().endswith(".microsoft.com") or m.group(1).lower() == "microsoft.com"))


def stream(url, size, write, sha256="", label="Download", lo=10, hi=90):
    """Scarica url passando i blocchi a write(); se la rete cade riprende da dove era."""
    h, done, tries, last = hashlib.sha256(), 0, 0, 0
    while done < size:
        try:
            with get(url, {"Range": f"bytes={done}-"} if done else None, timeout=60) as r:
                if done and r.status != 206:
                    raise Fail("il server non permette di riprendere il download: riprova")
                while done < size:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    b = b[:size - done]
                    write(b)
                    h.update(b)
                    done += len(b)
                    tries = 0
                    if time.monotonic() - last > 0.5:
                        last = time.monotonic()
                        progress(lo + (hi - lo) * done / size, f"{label}: {done / 1e9:.1f} di {size / 1e9:.1f} GB")
        except (OSError, urllib.error.URLError) as e:
            tries += 1
            if tries > 20:
                raise Fail(f"download interrotto: {e}") from e
        if done < size:
            progress(lo + (hi - lo) * done / size, "Connessione persa: riprovo…")
            time.sleep(min(15, 1 + tries * 2))
            tries += 1
            if tries > 40:
                raise Fail("download interrotto: controlla la connessione")
    if sha256 and h.hexdigest() != sha256:
        raise Fail("il file scaricato è danneggiato: riprova")


def copy_file(path, size, write, lo, hi):
    done, last = 0, 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(4 << 20), b""):
            write(b)
            done += len(b)
            if time.monotonic() - last > 0.5:
                last = time.monotonic()
                progress(lo + (hi - lo) * done / size, f"Copia: {done / 1e9:.1f} di {size / 1e9:.1f} GB")
    if done != size:
        raise Fail("la copia del file è incompleta")


# ------------------------------------------------------------------ file ISO locali
def files():
    out = []
    for d in lsblk():
        nodes = [d] + (d.get("children") or [])
        for p in nodes:
            fs = p.get("fstype") or ""
            if fs not in ("vfat", "exfat", "ntfs", "ext4", "btrfs", "xfs") or p.get("partlabel") in (LABEL, WORK_LABEL):
                continue
            with Mounted(p["path"], "ro", "ntfs3" if fs == "ntfs" else None) as m:
                if not m:
                    continue
                for pat in ("*.iso", "*/*.iso", "home/*/*.iso", "home/*/*/*.iso", "@home/*/*/*.iso", "Users/*/Downloads/*.iso"):
                    for f in glob.glob(f"{m}/{pat}"):
                        if os.path.isfile(f) and not os.path.islink(f):
                            out.append({"dev": p["path"], "disk": d["path"], "rel": os.path.relpath(f, m), "name": os.path.basename(f),
                                        "size": os.path.getsize(f), "usb": bool(d.get("rm") or d.get("tran") == "usb")})
    seen, uniq = set(), []
    for f in out:
        k = (f["dev"], f["rel"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    return uniq


def iso_kind(path):
    """'windows', 'linux' (Ubuntu e derivate, Mint, Horizon OS) oppure '' se non si può avviare dal disco."""
    with Mounted(path, "ro,loop") as m:
        if not m:
            raise Fail("il file non è un'immagine ISO leggibile")
        if os.path.exists(f"{m}/sources/boot.wim"):
            return "windows"
        if os.path.exists(f"{m}/boot/grub/grub.cfg") and glob.glob(f"{m}/casper/*vmlinuz*") + glob.glob(f"{m}/casper/*/vmlinuz*"):
            return "linux"
    return ""


# ------------------------------------------------------------------ partizioni
def settle(disk):
    subprocess.run(["partx", "-u", disk], capture_output=True, env=ENV)
    subprocess.run(["udevadm", "settle", "-t", "20"], capture_output=True, env=ENV)


def table(disk):
    return json.loads(run("sfdisk", "-J", disk))["partitiontable"]


def add_part(geo, start, size, kind, label):
    """Aggiunge una partizione e restituisce il suo /dev."""
    sec = geo["sector"]
    t = {"esp": "ef", "linux": "83", "bios": "83", "data": "7"}[kind] if geo["table"] == "dos" else GPT[kind]
    line = f"start={start // sec}, size={size // sec}, type={t}" + (f', name="{label}"' if geo["table"] == "gpt" else "")
    run("sfdisk", "--append", "--no-reread", "--wipe-partitions", "always", geo["path"], inp=line + "\n")
    settle(geo["path"])
    for p in table(geo["path"])["partitions"]:
        if p["start"] == start // sec:
            for _ in range(40):
                if os.path.exists(p["node"]):
                    return p["node"]
                time.sleep(0.25)
    raise Fail("non riesco a creare la partizione")


def part_number(disk, node):
    for i, p in enumerate(table(disk)["partitions"]):
        if p["node"] == node:
            return int(re.search(r"(\d+)$", node).group(1)) if re.search(r"(\d+)$", node) else i + 1
    raise Fail("partizione non trovata")


def del_part(disk, node):
    run("sfdisk", "--no-reread", "--delete", disk, str(part_number(disk, node)), check=False)
    settle(disk)


def fsck(dev):
    # 1 = errori corretti
    run("e2fsck", "-f", "-y", dev, ok=(0, 1))


def resize(geo, s, to, grow=False):
    sec = geo["sector"]
    if not grow:
        fsck(s["path"])
        run("resize2fs", s["path"], f"{to // 1024}K")
    run("sfdisk", "--no-reread", "-N", str(s["n"]), geo["path"], inp=f",{to // sec}\n")
    settle(geo["path"])
    if grow:
        run("resize2fs", s["path"], check=False)


# ------------------------------------------------------------------ avvio
def iso_boot(m):
    """Kernel, parametri e initrd della prima voce del menu della ISO."""
    try:
        with open(f"{m}/boot/grub/grub.cfg", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except OSError:
        return None
    k = re.search(r"^\s*linux(?:efi)?\s+(\S+)[ \t]*(.*)$", txt, re.M)
    i = re.search(r"^\s*initrd(?:efi)?\s+(\S+)", txt, re.M)
    if not (k and i):
        return None
    clean = lambda s: re.sub(r"\$\{?\w+\}?", "", s).strip()
    kernel, initrd = clean(k.group(1)), clean(i.group(1))
    if not (os.path.exists(m + kernel) and os.path.exists(m + initrd)):
        return None
    args = re.sub(r"[^\w\s./=:,@+-]", "", clean(k.group(2)))
    return kernel, args, initrd


def grub_entries(name, uuid, boot, toram):
    title = re.sub(r"[^\w .()-]", "", name)
    find = f"  search --no-floppy --fs-uuid --set=root {uuid}\n"
    out = ""
    if boot:
        k, args, ini = boot
        out += (f'menuentry "Installa {title}" {{\n{find}  set gfxpayload=keep\n  linux {k} {"toram " if toram else ""}{args}\n  initrd {ini}\n}}\n')
        if toram:
            out += f'menuentry "Installa {title} (senza copia in memoria)" {{\n{find}  set gfxpayload=keep\n  linux {k} {args}\n  initrd {ini}\n}}\n'
    out += f'menuentry "Menu di {title}" {{\n{find}  set prefix=($root)/boot/grub\n  configfile /boot/grub/grub.cfg\n}}\n'
    return out


BEGIN, END = "# HZREC-INSTALLER-BEGIN", "# HZREC-INSTALLER-END"


def inject(cfg, entries):
    """Mette le voci dell'installer per prime nel menu della Recovery (sostituisce quelle di un tentativo precedente)."""
    cfg = re.sub(rf"{BEGIN}\n.*?{END}\n", "", cfg, flags=re.S)
    return cfg.replace("# HZREC-ENTRIES\n", f"# HZREC-ENTRIES\n{BEGIN}\n{entries}{END}\n", 1)


def find_esp(geo, dks):
    for g in [geo] + [d for d in dks if d["path"] != geo["path"]]:
        for p in g["parts"]:
            if p["fs"] == "vfat" and p["type"] == GPT["esp"]:
                return g, p["path"]
    return None, None


def boot_entry(disk, node, label, loader):
    old = run("efibootmgr", check=False)
    for m in re.finditer(r"^Boot([0-9A-F]{4})\*? " + re.escape(label) + r"(?:\t|HD\(|$)", old, re.M):
        run("efibootmgr", "-q", "-b", m.group(1), "-B", check=False)
    run("efibootmgr", "-q", "-c", "-d", disk, "-p", str(part_number(disk, node)), "-L", label, "-l", loader, check=False)
    m = re.search(r"^Boot([0-9A-F]{4})\*? " + re.escape(label), run("efibootmgr", check=False), re.M)
    if m:
        run("efibootmgr", "-q", "-n", m.group(1), check=False)
    return bool(m)


SHIM, GCD, MM = "/usr/lib/shim/shimx64.efi.signed", "/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed", "/usr/lib/shim/mmx64.efi"


def esp_boot(disk, esp, entries, fallback):
    """UEFI senza il menu della Recovery sul disco: shim + GRUB firmati nella partizione EFI, con il loro menu."""
    with Mounted(esp, "rw") as m:
        if not m:
            raise Fail("non riesco a scrivere nella partizione EFI")
        for d in ["EFI/horizon-recovery"] + (["EFI/BOOT"] if fallback else []):
            os.makedirs(f"{m}/{d}", exist_ok=True)
            shutil.copyfile(SHIM, f"{m}/{d}/{'BOOTX64.EFI' if d.endswith('BOOT') else 'shimx64.efi'}")
            shutil.copyfile(GCD, f"{m}/{d}/grubx64.efi")
            shutil.copyfile(MM, f"{m}/{d}/mmx64.efi")
        os.makedirs(f"{m}/boot/grub", exist_ok=True)          # gcdx64 legge per primo /boot/grub/grub.cfg del disco da cui parte
        with open(f"{m}/boot/grub/grub.cfg", "w", encoding="utf-8") as f:
            f.write("# Horizon Recovery\nset default=0\nset timeout=4\ninsmod all_video\n" + entries + 'menuentry "Impostazioni del PC (UEFI)" { fwsetup }\n')
    if not boot_entry(disk, esp, "Horizon Recovery", "\\EFI\\horizon-recovery\\shimx64.efi") and not fallback:
        raise Fail("il PC non accetta la nuova voce di avvio")


# ------------------------------------------------------------------ preparazione
def source_of(req):
    """(nome, dimensione, funzione(write, lo, hi)) della ISO da usare."""
    src = req["source"]
    name = re.sub(r"[^\w .()-]", "", req.get("name") or CATALOG[req["os"]]["name"])
    if src["type"] == "url":
        if CATALOG[req["os"]]["kind"] == "windows":
            if not ms_url(src["url"]):
                raise Fail("l'indirizzo non è di Microsoft")
            size, sha = head_size(src["url"]), ""
        else:
            r = resolve(req["os"])                        # indirizzo e hash si ricalcolano qui, non arrivano dall'interfaccia
            src = {"url": r["url"]}
            name, size, sha = r["name"], r["size"], r["sha256"]
        if size < 100 * MIB:
            raise Fail("il server non dice quanto è grande il file: riprova")
        return name, size, lambda w, lo, hi: stream(src["url"], size, w, sha, f"Download di {name}", lo, hi)
    known = next((f for f in files() if f["dev"] == src["dev"] and f["rel"] == src["rel"]), None)
    if not known:
        raise Fail("il file ISO non c'è più")

    def copy(w, lo, hi):
        with Mounted(known["dev"], "ro") as m:
            if not m:
                raise Fail("non riesco a leggere il file ISO")
            copy_file(f"{m}/{known['rel']}", known["size"], w, lo, hi)
    return name, known["size"], copy


def check_local(req):
    src = req["source"]
    if src["type"] != "file":
        return
    with Mounted(src["dev"], "ro") as m:
        if not m:
            raise Fail("non riesco a leggere la chiavetta")
        p = os.path.realpath(f"{m}/{src['rel']}")
        if not p.startswith(m + "/"):
            raise Fail("file non valido")
        kind = iso_kind(p)
    want = "windows" if CATALOG[req["os"]]["kind"] == "windows" else "linux"
    if kind != want:
        raise Fail("questa ISO non è di Windows" if want == "windows" else
                   "questa ISO non si può avviare dal disco: vanno bene quelle di Ubuntu e derivate, Linux Mint e Horizon OS")


def make_plan(req):
    if req.get("os") not in CATALOG or req.get("mode") not in ("keep", "erase"):
        raise Fail("richiesta non valida")
    ds = disks()
    geo = next((d for d in ds if d["path"] == req["disk"]), None)
    if not geo:
        raise Fail("il disco non c'è più")
    if geo["busy"]:
        raise Fail("il disco è in uso: avvia Horizon Recovery da una chiavetta USB oppure con più memoria")
    if geo["softlock"] and req["os"] != "horizon":
        raise Fail("Horizon SoftLock è attivo: disattivalo per installare un altro sistema")
    if req["mode"] == "erase" and req["source"].get("type") == "file" and \
            next((f["disk"] for f in files() if f["dev"] == req["source"]["dev"]), "") == geo["path"]:
        raise Fail("il file ISO è sul disco da cancellare: copialo prima su una chiavetta USB")
    if req["mode"] == "keep" and not uefi() and not (geo["home"] and geo["home"]["menu"]):
        raise Fail("su questo PC (BIOS) qui si può solo cancellare il disco")
    if req["mode"] == "keep" and uefi() and CATALOG[req["os"]]["kind"] != "windows" and not find_esp(geo, ds)[1]:
        raise Fail("manca la partizione EFI: usa «Cancella il disco»")
    return ds, geo, decide(geo, geo["home"], req["os"], req["mode"], int(req["size"]), uefi(), req.get("os_size"))


def prepare(req):
    kind = CATALOG[req.get("os", "")]["kind"] if req.get("os") in CATALOG else ""
    if not kind:
        raise Fail("richiesta non valida")
    if req["mode"] == "erase" and req.get("confirm") != "CANCELLA":
        raise Fail("manca la conferma")
    progress(1, "Controllo del file e del disco")
    check_local(req)
    name, size, feed = source_of(req)
    req["size"] = size
    ds, geo, plan = make_plan(req)
    disk = geo["path"]
    made, shrunk = [], None
    try:
        # --- spazio ---
        for p in [p for p in geo["parts"] if is_ours(p)]:       # resti di un tentativo precedente
            del_part(disk, p["path"])
        esp = home_dev = None
        if plan["mode"] == "erase":
            progress(3, "Cancellazione del disco")
            for p in geo["parts"]:
                run("wipefs", "-a", "-f", p["path"], check=False)
            run("wipefs", "-a", "-f", disk)
            run("sfdisk", "--no-reread", "--wipe", "always", disk, inp="label: gpt\n")
            geo.update(table="gpt", parts=[], home=None)
            settle(disk)
            if uefi():
                esp = add_part(geo, MIB, 512 * MIB, "esp", "EFI")
                run("mkfs.vfat", "-F", "32", "-n", "EFI", esp)
            else:
                add_part(geo, MIB, MIB, "bios", "BIOS")
                home_dev = add_part(geo, 2 * MIB, 512 * MIB, "linux", "HZBOOT")
                run("mkfs.ext4", "-q", "-F", "-L", "HZBOOT", home_dev)
        elif plan["shrink"]:
            progress(3, "Faccio spazio: controllo i tuoi file")
            fsck(plan["shrink"]["path"])
            progress(5, "Faccio spazio: restringo la partizione dei tuoi file")
            shrunk = plan["shrink"]
            resize(geo, shrunk, shrunk["to"])

        # --- supporto di installazione ---
        start, length = plan["installer"]
        part = add_part(geo, start, length, "data" if kind == "windows" else "linux", LABEL)
        made.append(part)
        if kind == "windows":
            windows_media(geo, plan, part, feed, made)
        else:
            with open(part, "r+b", buffering=0) as f:
                feed(f.write, 10, 92)
                os.fsync(f.fileno())
            settle(disk)

        # --- avvio ---
        progress(94, "Preparazione dell'avvio")
        menu = geo["home"]["path"] if geo.get("home") and geo["home"]["menu"] else None
        if kind == "windows":
            if not boot_entry(disk, part, "Installa Windows", "\\EFI\\BOOT\\BOOTX64.EFI"):
                raise Fail("il PC non accetta la nuova voce di avvio")
            uuid = run("blkid", "-p", "-o", "value", "-s", "UUID", part).strip()
            entries = (f'menuentry "Installa {name}" {{\n  insmod chain\n  search --no-floppy --fs-uuid --set=root {uuid}\n'
                       "  chainloader /EFI/BOOT/BOOTX64.EFI\n}\n")
            if menu:
                write_menu(menu, entries)
        else:
            uuid = run("blkid", "-p", "-o", "value", "-s", "UUID", part).strip()
            with Mounted(part, "ro") as m:
                if not m or not uuid:
                    raise Fail("il supporto di installazione non è leggibile")
                boot = iso_boot(m)
            entries = grub_entries(name, uuid, boot, ram() > size + 4 * GIB)
            if menu:
                write_menu(menu, entries)
            elif uefi():
                edisk, esp = (disk, esp) if esp else (lambda g, e: (g["path"], e))(*find_esp(geo, ds))
                esp_boot(edisk, esp, entries, plan["mode"] == "erase")
            else:
                with Mounted(home_dev, "rw") as m:
                    run("grub-install", "--target=i386-pc", f"--boot-directory={m}/boot", disk)
                    with open(f"{m}/boot/grub/grub.cfg", "w", encoding="utf-8") as f:
                        f.write("# Horizon Recovery\nset default=0\nset timeout=4\ninsmod all_video\n" + entries)
        subprocess.run(["sync"], check=False)
        progress(100, f"{name} è pronto per l'installazione")
    except BaseException:
        say("annullo: tolgo le partizioni create")
        for p in reversed(made):
            subprocess.run(["umount", "-l", p], capture_output=True)
            del_part(disk, p)
        if shrunk:
            try:
                resize(geo, shrunk, shrunk["from"], grow=True)
            except Fail as e:
                say("la partizione resta più piccola:", e)
        raise


def write_menu(dev, entries):
    with Mounted(dev, "rw") as m:
        if not m:
            raise Fail("non riesco ad aggiornare il menu di avvio")
        p = f"{m}/boot/grub/grub.cfg"
        with open(p, encoding="utf-8") as f:
            cfg = inject(f.read(), entries)
        with open(p + ".new", "w", encoding="utf-8") as f:
            f.write(cfg)
            f.flush()
            os.fsync(f.fileno())
        os.rename(p + ".new", p)


def windows_media(geo, plan, part, feed, made):
    """FAT32 avviabile con i file della ISO; install.wim diviso in pezzi sotto i 4 GB."""
    run("mkfs.vfat", "-F", "32", "-n", "WININSTALL", part)
    start, room = plan["free"]
    work = add_part(geo, up(start), down(room), "linux", WORK_LABEL)
    made.append(work)
    run("mkfs.ext4", "-q", "-F", "-m", "0", "-E", "lazy_itable_init=1", work)
    with Mounted(work, "rw") as w:
        if not w:
            raise Fail("non riesco a usare lo spazio libero")
        iso = f"{w}/windows.iso"
        with open(iso, "wb") as f:
            feed(f.write, 10, 65)
        with Mounted(iso, "ro,loop") as m, Mounted(part, "rw") as t:
            if not m or not os.path.exists(f"{m}/sources/boot.wim"):
                raise Fail("il file scaricato non è un'installazione di Windows")
            if not t:
                raise Fail("non riesco a preparare la partizione di installazione")
            if not os.path.exists(f"{m}/efi/boot/bootx64.efi"):
                raise Fail("questa versione di Windows non è a 64 bit")
            progress(66, "Copia dei file di Windows")
            run("rsync", "-rt", "--modify-window=2", "--exclude=/sources/install.wim", "--exclude=/sources/install.esd", f"{m}/", f"{t}/")
            wim = next((f"{m}/sources/{n}" for n in ("install.wim", "install.esd") if os.path.exists(f"{m}/sources/{n}")), None)
            if not wim:
                raise Fail("nella ISO manca il sistema da installare (install.wim)")
            if os.path.getsize(wim) < 4 * GIB - MIB:
                progress(75, "Copia dei file di Windows")
                shutil.copyfile(wim, f"{t}/sources/{os.path.basename(wim)}")
            else:
                if wim.endswith(".esd"):                     # gli ESD non si possono dividere: prima si riconvertono
                    progress(70, "Conversione dei file di Windows (può durare molti minuti)")
                    run("wimlib-imagex", "export", wim, "all", f"{w}/install.wim", "--compress=LZX")
                    wim = f"{w}/install.wim"
                progress(80, "Copia dei file di Windows")
                run("wimlib-imagex", "split", wim, f"{t}/sources/install.swm", "3800")
    del_part(geo["path"], work)
    made.remove(work)


# ------------------------------------------------------------------ rete
def wifi_list():
    run("nmcli", "device", "wifi", "rescan", check=False)
    seen = {}
    for line in run("nmcli", "-t", "-e", "yes", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", check=False).splitlines():
        f = [x.replace("\\:", ":").replace("\\\\", "\\") for x in re.split(r"(?<!\\):", line, maxsplit=3)]
        if len(f) == 4 and f[3]:
            s = {"ssid": f[3], "signal": int(f[1] or 0), "secure": f[2] not in ("", "--"), "active": f[0] == "*"}
            if s["ssid"] not in seen or s["signal"] > seen[s["ssid"]]["signal"] or s["active"]:
                seen[s["ssid"]] = s
    return sorted(seen.values(), key=lambda s: (not s["active"], -s["signal"]))


def wifi_connect(ssid, password):
    run("nmcli", "connection", "delete", "id", ssid, check=False)
    cmd = ["nmcli", "--wait", "40", "device", "wifi", "connect", ssid]
    p = subprocess.run(cmd + (["password", password] if password else []), capture_output=True, text=True, env=ENV)
    if p.returncode != 0:
        run("nmcli", "connection", "delete", "id", ssid, check=False)
        raise Fail("collegamento non riuscito: controlla la password")


def main():
    cmd, *args = sys.argv[1:] or [""]
    os.makedirs(RUN, exist_ok=True)
    try:
        if cmd == "status":
            res = {"uefi": uefi(), "ram": ram(), "disks": disks(), "online": online(),
                   "wifi": "wifi" in run("nmcli", "-t", "-f", "TYPE", "device", check=False)}
        elif cmd == "wifi-list":
            res = wifi_list()
        elif cmd == "wifi-connect":
            wifi_connect(args[0], sys.stdin.readline().rstrip("\n"))
            res = {"ok": True}
        elif cmd == "files":
            res = files()
        elif cmd == "resolve":
            if args[0] not in CATALOG:
                raise Fail("sistema sconosciuto")
            res = resolve(args[0])
        elif cmd == "head":
            if not ms_url(args[0]):
                raise Fail("l'indirizzo non è di Microsoft")
            res = {"size": head_size(args[0])}
        elif cmd == "softlock-off":
            softlock_off(args[0])
            res = {"ok": True}
        elif cmd == "plan":
            res = make_plan(json.load(sys.stdin))[2]
        elif cmd == "prepare":
            prepare(json.load(sys.stdin))
            say("DONE")
            return 0
        else:
            print(__doc__)
            return 2
        print(json.dumps(res, ensure_ascii=False))
        return 0
    except Fail as e:
        say("ERROR", e)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        say("ERROR", f"operazione non riuscita ({e})")
    return 1


if __name__ == "__main__":
    sys.exit(main())
