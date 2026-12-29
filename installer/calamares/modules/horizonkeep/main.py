#!/usr/bin/env python3
"""Calamares job di Horizon OS: "Installa e conserva tutto" su un Linux già installato (0.3.0.1).

  action: mount    al posto dei moduli partition + mount: monta il vecchio sistema SENZA formattarlo,
                   salva utenti/password/Wi-Fi, cancella i vecchi file di sistema tranne /home e le app
                   Flatpak, e prepara GlobalStorage (partitions, rootMountPoint…) per unpackfs, fstab,
                   grubcfg e bootloader.
  action: restore  dopo unpackfs, al posto del modulo users: ricrea gli utenti con gli stessi UID e le
                   stesse password, il nome del PC, le reti Wi-Fi e le app Flatpak di sistema.

Il sistema scelto è in /run/horizon-installer/chosen.json (pagina "Disco", via run-installer) e systems.json (detect-systems).
"""
import json
import os
import shutil
import subprocess
import tempfile

import libcalamares

RUN = "/run/horizon-installer"
SAVE = os.path.join(RUN, "old-system")
KEEP_TOP = {"home", "lost+found"}
FLATPAK = "var/lib/flatpak"
STASH = ".horizon-conserva"          # nella radice del disco durante l'installazione
NEED_GIB = 14                        # spazio per il nuovo sistema (≈ 9 GB) + margine
DEFAULT_GROUPS = ["adm", "cdrom", "dip", "plugdev", "users", "video", "render", "audio", "input", "lpadmin"]
ADMIN_GROUPS = {"sudo", "admin", "wheel"}


def pretty_name():
    return "Conserva tutto: " + {"mount": "preparazione del disco", "restore": "utenti e impostazioni"}.get(
        libcalamares.job.configuration.get("action"), "")


def log(msg):
    libcalamares.utils.debug("horizonkeep: " + msg)
    with open("/var/log/horizon-installer.log", "a") as f:
        f.write(f"horizonkeep: {msg}\n")


def run_cmd(args, check=True):
    p = subprocess.run(args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}: {(p.stderr or p.stdout).strip()[-300:]}")
    return p.stdout


def chosen():
    with open(os.path.join(RUN, "chosen.json")) as f:     # copia di next.json fatta da run-installer
        nxt = json.load(f)
    with open(os.path.join(RUN, "systems.json")) as f:
        systems = json.load(f)
    s = next((x for x in systems if x["id"] == nxt.get("id") and x["kind"] == "linux"), None)
    if s is None or not s.get("ok"):
        raise RuntimeError("il sistema scelto non è più disponibile: riavvia l'installer")
    return s


def mount(dev, target, fs, subvol="", opts=""):
    os.makedirs(target, exist_ok=True)
    o = [x for x in [opts, f"subvol={subvol}" if subvol else ""] if x]
    fs = "vfat" if fs in ("fat32", "fat16", "vfat") else fs
    run_cmd(["mount", "-t", fs] + (["-o", ",".join(o)] if o else []) + [dev, target])
    return ",".join(o) or "defaults"


def du_bytes(path):
    out = run_cmd(["du", "-sxb", path], check=False).split()
    return int(out[0]) if out and out[0].isdigit() else 0


def remove(path):
    """Cancella file e cartelle; i sottovolumi btrfs annidati (es. Docker, snapshot) si tolgono con btrfs."""
    try:
        if os.path.islink(path) or not os.path.isdir(path):
            os.unlink(path)
        else:
            shutil.rmtree(path)
        return
    except OSError:
        pass
    subs = run_cmd(["btrfs", "subvolume", "list", "-o", path], check=False)
    for line in reversed(subs.splitlines()):
        rel = line.split(" path ")[-1]
        cand = [p for p in (os.path.join(path, rel.split("/", 1)[-1]),) if os.path.isdir(p)]
        for p in cand:
            run_cmd(["btrfs", "subvolume", "delete", p], check=False)
    shutil.rmtree(path, ignore_errors=True)
    if os.path.lexists(path):
        run_cmd(["rm", "-rf", "--one-file-system", path])


def action_mount():
    s = chosen()
    efi = os.path.isdir("/sys/firmware/efi")
    root = tempfile.mkdtemp(prefix="calamares-root-")
    log(f"sistema da sostituire: {s['name']} su {s['device']} (subvol {s['subvol'] or '-'}), utenti {s['users']}")

    root_opts = mount(s["device"], root, s["fs"], s["subvol"])

    # --- spazio: i file di sistema vecchi lasciano il posto al nuovo sistema ---
    st = os.statvfs(root)
    free = st.f_bavail * st.f_frsize
    removable = sum(du_bytes(os.path.join(root, e)) for e in os.listdir(root)
                    if e not in KEEP_TOP and e != "var")
    removable += max(0, du_bytes(os.path.join(root, "var")) - du_bytes(os.path.join(root, FLATPAK)))
    if free + removable < NEED_GIB * 1024 ** 3:
        run_cmd(["umount", root], check=False)
        raise RuntimeError(f"spazio insufficiente: dopo aver tolto il vecchio sistema restano "
                           f"{(free + removable) / 1024 ** 3:.0f} GB, ne servono {NEED_GIB}. "
                           "Libera spazio nella Home e riprova. Non è stato cambiato niente.")

    # --- salva quello che serve al ripristino ---
    shutil.rmtree(SAVE, ignore_errors=True)
    os.makedirs(SAVE)
    for rel in ("etc/passwd", "etc/shadow", "etc/group", "etc/gshadow", "etc/hostname", "etc/NetworkManager/system-connections", "etc/netplan"):
        src = os.path.join(root, rel)
        if os.path.exists(src):
            dst = os.path.join(SAVE, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst, **({"symlinks": True} if os.path.isdir(src) else {}))
    with open(os.path.join(SAVE, "system.json"), "w") as f:
        json.dump(s, f)

    # --- le app Flatpak di sistema restano sul disco: spostate da parte, rimesse dopo unpackfs ---
    stash = os.path.join(root, STASH)
    os.makedirs(stash, exist_ok=True)
    if os.path.isdir(os.path.join(root, FLATPAK)) and not os.path.ismount(os.path.join(root, FLATPAK)):
        os.rename(os.path.join(root, FLATPAK), os.path.join(stash, "flatpak"))

    # --- via il vecchio sistema (tutto tranne home, lost+found e la cartella da parte) ---
    for e in sorted(os.listdir(root)):
        if e in KEEP_TOP or e == STASH:
            continue
        remove(os.path.join(root, e))
    log("vecchi file di sistema rimossi")

    # --- partizioni del nuovo sistema per fstab/grub/bootloader ---
    parts = [{"device": s["device"], "fs": s["fs"], "fsName": s["fs"], "uuid": s["uuid"], "mountPoint": "/",
              "claimed": True, "partlabel": "", "partuuid": ""}]
    opts_list = [{"mountpoint": "/", "option_string": "defaults"}]
    subvols = []
    if s["fs"] == "btrfs":
        subvols.append({"mountPoint": "/", "subvolume": s["subvol"]})
        libcalamares.globalstorage.insert("btrfsRootSubvolume", s["subvol"])
    h = s.get("home")
    if h and h.get("same") and h.get("subvol"):
        mount(h["device"], root + "/home", h["fs"], h["subvol"])
        subvols.append({"mountPoint": "/home", "subvolume": h["subvol"]})
    elif h and not h.get("same"):
        o = mount(h["device"], root + "/home", h["fs"], h.get("subvol", ""))
        parts.append({"device": h["device"], "fs": h["fs"], "fsName": h["fs"], "uuid": h["uuid"], "mountPoint": "/home",
                      "claimed": True, "subvol": h.get("subvol", "")})
        opts_list.append({"mountpoint": "/home", "option_string": "defaults"})
        del o
    if s.get("boot"):
        b = s["boot"]
        mount(b["device"], root + "/boot", b["fs"])
        for e in os.listdir(root + "/boot"):          # vecchi kernel e GRUB: si rifanno
            if e != "efi" and e != "lost+found":
                remove(os.path.join(root, "boot", e))
        parts.append({"device": b["device"], "fs": b["fs"], "fsName": b["fs"], "uuid": b["uuid"], "mountPoint": "/boot", "claimed": True})
        opts_list.append({"mountpoint": "/boot", "option_string": "defaults"})
    if efi and s.get("efi"):
        e = s["efi"]
        mount(e["device"], root + "/boot/efi", "vfat", opts="umask=0077")
        parts.append({"device": e["device"], "fs": "fat32", "fsName": "fat32", "uuid": e["uuid"], "mountPoint": "/boot/efi", "claimed": True})
        opts_list.append({"mountpoint": "/boot/efi", "option_string": "umask=0077"})
    for x in s.get("extra", []):                      # altri dischi del vecchio sistema (es. /dati): restano montati
        parts.append({"device": x["device"], "fs": x["fs"], "fsName": x["fs"], "uuid": x["uuid"], "mountPoint": x["mountPoint"],
                      "claimed": True})
        opts_list.append({"mountpoint": x["mountPoint"], "option_string": x.get("options") or "defaults"})

    # mount di servizio, come il modulo mount (mount.conf)
    extra = [("proc", "proc", "/proc", ""), ("sys", "sysfs", "/sys", ""), ("/dev", "", "/dev", "bind"),
             ("tmpfs", "tmpfs", "/run", ""), ("/run/udev", "", "/run/udev", "bind")]
    if efi:
        extra.append(("efivarfs", "efivarfs", "/sys/firmware/efi/efivars", ""))
    extra_gs = []
    for dev, fs, mp, opt in extra:
        os.makedirs(root + mp, exist_ok=True)
        args = ["mount"] + (["-t", fs] if fs else []) + (["-o", opt] if opt else []) + [dev, root + mp]
        run_cmd(args, check=False)
        extra_gs.append({"device": dev, "fs": fs, "mountPoint": mp, "options": [opt] if opt else []})

    gs = libcalamares.globalstorage
    gs.insert("partitions", parts)
    gs.insert("rootMountPoint", root)
    gs.insert("mountOptionsList", opts_list)
    gs.insert("extraMounts", extra_gs)
    gs.insert("btrfsSubvolumes", subvols)
    gs.insert("firmwareType", "efi" if efi else "bios")
    gs.insert("efiSystemPartition", "/boot/efi")
    if not efi:
        gs.insert("bootLoader", {"installPath": s["disk"]})
    log(f"montato in {root}: {[p['mountPoint'] for p in parts]}")


def inroot(root, *args, check=True):
    return run_cmd(["chroot", root] + list(args), check=check)


def parse(path, n):
    rows = []
    try:
        for line in open(path):
            f = line.rstrip("\n").split(":")
            if len(f) >= n:
                rows.append(f)
    except OSError:
        pass
    return rows


def action_restore():
    root = libcalamares.globalstorage.value("rootMountPoint")
    with open(os.path.join(SAVE, "system.json")) as f:
        s = json.load(f)
    passwd = parse(os.path.join(SAVE, "etc/passwd"), 7)
    shadow = {r[0]: r[1] for r in parse(os.path.join(SAVE, "etc/shadow"), 2)}
    groups = parse(os.path.join(SAVE, "etc/group"), 4)
    old_gid_name = {r[2]: r[0] for r in groups}
    members = {}
    for r in groups:
        for m in filter(None, r[3].split(",")):
            members.setdefault(m, set()).add(r[0])
    new_groups = {r[0]: r[2] for r in parse(root + "/etc/group", 4)}
    new_gids = set(new_groups.values())
    new_users = {r[0] for r in parse(root + "/etc/passwd", 7)}
    new_uids = {r[2] for r in parse(root + "/etc/passwd", 7)}

    restored, admins = [], []
    for name, _pw, uid, gid, gecos, home, shell in passwd:
        if name not in s["users"] or name in new_users:
            continue
        gname = old_gid_name.get(gid, name)
        if gname not in new_groups:
            args = ["groupadd"] + (["-g", gid] if gid not in new_gids else []) + [gname]
            inroot(root, *args)
            new_groups[gname] = inroot(root, "getent", "group", gname).split(":")[2]
            new_gids.add(new_groups[gname])
        if not os.path.exists(root + shell):
            shell = "/bin/bash"
        args = ["useradd", "-M", "-d", home, "-g", gname, "-s", shell, "-c", gecos]
        if uid not in new_uids:
            args += ["-u", uid]
        inroot(root, *(args + [name]))
        new_uids.add(inroot(root, "id", "-u", name).strip())
        h = shadow.get(name, "")
        if h:
            inroot(root, "usermod", "-p", h, name)
        extra = [g for g in DEFAULT_GROUPS if g in new_groups]
        is_admin = bool(members.get(name, set()) & ADMIN_GROUPS)
        if is_admin:
            extra.append("sudo")
            admins.append(name)
        inroot(root, "usermod", "-aG", ",".join(extra), name)
        # UID cambiato (raro: già usato dal nuovo sistema): la Home torna dell'utente
        new_uid = inroot(root, "id", "-u", name).strip()
        if new_uid != uid:
            inroot(root, "chown", "-R", f"{name}:{gname}", home, check=False)
        restored.append(name)
    if not restored:
        return ("Nessun utente ripristinato", "Non ho trovato gli utenti del vecchio sistema: l'installazione non può continuare.")
    if not admins:   # serve almeno un amministratore
        inroot(root, "usermod", "-aG", "sudo", restored[0])
        admins.append(restored[0])
    log(f"utenti ripristinati: {restored} (amministratori: {admins})")

    # nome del PC
    try:
        host = open(os.path.join(SAVE, "etc/hostname")).read().strip()
    except OSError:
        host = ""
    if host:
        with open(root + "/etc/hostname", "w") as f:
            f.write(host + "\n")
        with open(root + "/etc/hosts", "w") as f:
            f.write(f"127.0.0.1 localhost\n127.0.1.1 {host}\n\n::1 localhost ip6-localhost ip6-loopback\n"
                    "ff02::1 ip6-allnodes\nff02::2 ip6-allrouters\n")

    # reti Wi-Fi e cablate salvate
    src = os.path.join(SAVE, "etc/NetworkManager/system-connections")
    if os.path.isdir(src):
        dst = root + "/etc/NetworkManager/system-connections"
        os.makedirs(dst, exist_ok=True)
        for n in os.listdir(src):
            p = os.path.join(dst, n)
            shutil.copy2(os.path.join(src, n), p)
            os.chmod(p, 0o600)
            os.chown(p, 0, 0)

    # su Ubuntu e Horizon OS NetworkManager salva le reti qui, una per file (90-NM-<uuid>.yaml)
    src = os.path.join(SAVE, "etc/netplan")
    if os.path.isdir(src):
        os.makedirs(root + "/etc/netplan", exist_ok=True)
        for n in os.listdir(src):
            if n.startswith("90-NM-") and n.endswith(".yaml"):
                p = os.path.join(root + "/etc/netplan", n)
                shutil.copy2(os.path.join(src, n), p)
                os.chmod(p, 0o600)
                os.chown(p, 0, 0)

    # app Flatpak di sistema
    stash = os.path.join(root, STASH)
    if os.path.isdir(os.path.join(stash, "flatpak")):
        shutil.rmtree(root + "/" + FLATPAK, ignore_errors=True)
        os.makedirs(os.path.dirname(root + "/" + FLATPAK), exist_ok=True)
        os.rename(os.path.join(stash, "flatpak"), root + "/" + FLATPAK)
    shutil.rmtree(stash, ignore_errors=True)

    # per finalize: GRUB mostra anche gli altri sistemi (es. Windows sullo stesso PC)
    open(os.path.join(RUN, "keep-done"), "w").close()
    log("ripristino completato")


def run():
    try:
        act = libcalamares.job.configuration.get("action")
        if act == "mount":
            return action_mount()
        if act == "restore":
            return action_restore()
        return ("Configurazione errata", f"horizonkeep: azione sconosciuta {act!r}")
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        log(f"ERRORE: {e}")
        return ("Installa e conserva tutto non riuscito", str(e))
