#!/usr/bin/env python3
"""Prova del motore di Horizon Recovery su dischi finti (file immagine collegati con loop), dentro un container privilegiato:
   docker run --rm --privileged -v /dev:/dev -v horizon-os-work:/work -v "$PWD":/src --entrypoint python3 horizon-os-builder /src/tests/recovery-disk-test.py linux|windows|erase|errore|softlock
Si usa il chroot della Recovery (stessi programmi della versione vera). Non tocca dischi reali: lsblk viene limitato al disco finto."""
import json, os, shutil, subprocess, sys, types
CH, GIB, MIB = "/work/recovery/chroot", 1 << 30, 1 << 20

if not os.path.exists("/.hz-in"):                       # prepara e rientra nel chroot della Recovery
    assert os.path.exists("/.dockerenv"), "solo dentro il container"
    T = "/hztest"
    os.makedirs(T + "/up"); os.makedirs(T + "/wk"); os.makedirs(T + "/r")
    subprocess.run(["mount", "-t", "tmpfs", "-o", "size=3G", "t", T], check=True)
    for d in ("up", "wk", "r"): os.makedirs(f"{T}/{d}", exist_ok=True)
    subprocess.run(["mount", "-t", "overlay", "-o", f"lowerdir={CH},upperdir={T}/up,workdir={T}/wk", "o", T + "/r"], check=True)
    for d in ("dev", "proc", "sys"): subprocess.run(["mount", "--rbind", "/" + d, f"{T}/r/{d}"], check=True)
    subprocess.run(["mount", "-t", "tmpfs", "r", T + "/r/run"], check=True)
    os.makedirs("/hzimg"); os.makedirs(T + "/r/img"); subprocess.run(["mount", "--bind", "/hzimg", T + "/r/img"], check=True)   # immagini su disco, non in RAM
    open(T + "/r/.hz-in", "w").close()
    shutil.copytree("/src/recovery/app", T + "/r/app"); shutil.copy(__file__, T + "/r/t.py"); shutil.copytree("/src/apps/softlock", T + "/r/softlock")
    sys.exit(subprocess.run(["chroot", T + "/r", "/usr/bin/python3", "/t.py"] + sys.argv[1:]).returncode)

sys.path.insert(0, "/app")
import engine as R                                       # noqa: E402
case = sys.argv[1]
sh = lambda c, **k: subprocess.run(c, shell=True, check=True, capture_output=True, text=True, **k).stdout.strip()
size = 110 * GIB
sh(f"truncate -s {size} /img/d.img")
disk = sh("losetup -fP --show /img/d.img")
fails = []
def ok(name, cond):
    print("  ok  " if cond else "  NO  ", name, flush=True)
    if not cond: fails.append(name)

try:
    sh(f"printf 'label: gpt\\nstart=2048,size=1048576,type={R.GPT['esp']}\\ntype={R.GPT['linux']}\\n' | sfdisk {disk}; partx -u {disk}; sleep 1")
    sh(f"mkfs.vfat -F32 {disk}p1; mkfs.ext4 -q -F {disk}p2; mkdir -p /m; mount {disk}p2 /m")
    os.makedirs("/m/home/mario/Documenti"); os.makedirs("/m/horizon-recovery"); os.makedirs("/m/boot/grub"); os.makedirs("/m/etc")
    open("/m/etc/os-release", "w").write("ID=horizon\n"); open("/m/horizon-recovery/filesystem.squashfs", "w").write("x")
    open("/m/boot/grub/grub.cfg", "w").write("set default=0\n# HZREC-ENTRIES\nmenuentry \"Horizon Recovery\" { true }\n")
    for i in range(40): open(f"/m/home/mario/Documenti/{i}.bin", "wb").write(os.urandom(2 * MIB))
    before = sh("cd /m/home && find . -type f -exec sha256sum {} + | sort -k2"); sh("umount /m")

    # ISO finte
    os.makedirs("/iso")
    if case == "windows":
        os.makedirs("/iso/sources"); os.makedirs("/iso/efi/boot"); open("/iso/efi/boot/bootx64.efi", "w").write("efi"); open("/iso/sources/boot.wim", "w").write("b")
        os.makedirs("/w"); [open(f"/w/{i}", "wb").write(os.urandom(60 * MIB)) for i in range(4)]
        sh("wimlib-imagex capture /w /iso/sources/install.wim Prova --compress=none")
    else:
        os.makedirs("/iso/casper"); os.makedirs("/iso/boot/grub"); os.makedirs("/iso/.disk")
        open("/iso/casper/vmlinuz", "w").write("k"); open("/iso/casper/initrd", "w").write("i"); open("/iso/casper/big", "wb").write(os.urandom(150 * MIB))
        open("/iso/boot/grub/grub.cfg", "w").write('menuentry "Try" {\n\tset gfxpayload=keep\n\tlinux\t/casper/vmlinuz $cmdline --- quiet splash\n\tinitrd\t/casper/initrd\n}\n')
    # la ISO si legge da un finto disco USB
    sh("truncate -s 900M /img/usb.img; mkfs.ext4 -q -F /img/usb.img"); usb = sh("losetup -f --show /img/usb.img"); sh(f"mkdir -p /u; mount {usb} /u")
    mk = shutil.which("xorriso") or shutil.which("genisoimage")
    if not mk:                                            # nella Recovery non c'è: immagine ext4 con gli stessi file
        sh("truncate -s 700M /u/prova.iso; mkfs.ext4 -q -F -d /iso /u/prova.iso")
    isosize = os.path.getsize("/u/prova.iso"); sh("umount /u")

    raw = R.lsblk
    def only():
        out = []
        for d in raw():
            if d["path"] == disk: d.update(type="disk", name="sdz", rm=False, tran="sata", model="Finto"); out.append(d)
            if d["path"] == usb: d.update(type="disk", name="sdy", rm=True, tran="usb", model="USB"); out.append(d)
        return out
    R.lsblk = only
    R.uefi = lambda: True
    entries = []
    R.boot_entry = lambda *a: entries.append(a) or True
    if case == "windows":                                 # soglie piccole: si prova anche la divisione di install.wim
        big = os.path.getsize; R.os.path.getsize = lambda p: 5 * GIB if p.endswith("install.wim") else big(p)
        run0 = R.run; R.run = lambda *c, **k: run0(*[("100" if x == "3800" else x) for x in c], **k)
    req = {"os": "windows11" if case == "windows" else "custom", "name": "Prova 1.0", "disk": disk, "mode": "erase" if case == "erase" else "keep", "size": isosize,
           "source": {"type": "file", "dev": usb, "rel": "prova.iso"}, "confirm": "CANCELLA"}
    if case == "errore":
        R.copy_file = lambda *a: (_ for _ in ()).throw(R.Fail("guasto simulato"))
    if case == "softlock":                                # attributo vero, messo con la partizione montata come sul PC
        import importlib.util
        sp = importlib.util.spec_from_file_location("soft", "/softlock/engine.py"); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
        sh(f"sfdisk --part-attrs {disk} 2 GUID:60; mount {disk}p2 /m; mkdir -p /m/usr/lib/horizon/apps/softlock; touch /m/usr/lib/horizon/apps/softlock/engine.py")
        L.parts = lambda: [(disk, "2")]
        flags = lambda: sh(f"sfdisk --part-attrs {disk} 2")
        L.mark(True); ok("protezione messa, altri attributi tenuti", "RequiredPartition" in flags() and "60" in flags())
        L.mark(True); sh("umount /m")
        geo = lambda: next(d for d in R.disks() if d["path"] == disk)
        ok("la Recovery vede SoftLock", geo()["softlock"] and geo()["home"]["softlock"])
        try: R.prepare(dict(req)); refused = ""
        except R.Fail as e: refused = str(e)
        ok("altro sistema rifiutato", "SoftLock" in refused); ok("disco non toccato", len(geo()["parts"]) == 2)
        R.softlock_off(disk)
        ok("tolto dalla Recovery", not geo()["softlock"] and "RequiredPartition" not in flags() and "60" in flags())
        sh(f"mount {disk}p2 /m"); ok("resta tolto anche in Horizon OS", open("/m/etc/horizon/softlock").read() == "off\n"); sh("umount /m")
    psize = lambda: int(sh(f"blockdev --getsize64 {disk}p2"))
    p0 = psize()
    try:
        R.prepare(req); err = ""
    except R.Fail as e:
        err = str(e)
    print(sh(f"sfdisk -l {disk}"), flush=True)
    labels = sh(f"sfdisk -J {disk}")
    if case == "errore":
        ok("errore riportato", "guasto simulato" in err); ok("partizione installer tolta", R.LABEL not in labels); ok("partizione riallargata", psize() == p0)
    else:
        ok(f"nessun errore {err}", not err); ok("partizione installer presente", R.LABEL in labels); ok("spazio di lavoro tolto", R.WORK_LABEL not in labels)
    if case != "erase":
        ok("file system sano", subprocess.run(["e2fsck", "-fn", f"{disk}p2"], capture_output=True).returncode == 0)
        sh(f"mount {disk}p2 /m"); ok("file dell'utente identici", sh("cd /m/home && find . -type f -exec sha256sum {} + | sort -k2") == before)
        cfg = open("/m/boot/grub/grub.cfg").read(); sh("umount /m")
        if case != "errore":
            ok("partizione ristretta", psize() < p0); ok("voce nel menu", "Installa Prova 1.0" in cfg)
        if case == "linux": ok("parametri della ISO", "linux /casper/vmlinuz" in cfg and "--- quiet splash" in cfg and "$cmdline" not in cfg)
    node = next((p["node"] for p in json.loads(labels)["partitiontable"]["partitions"] if p.get("name") == R.LABEL), None)
    if case == "windows" and node:
        sh(f"mount {node} /m"); n = os.listdir("/m/sources"); print("  ", n); sh("umount /m")
        ok("install.wim diviso", "install.swm" in n and "install2.swm" in n and "install.wim" not in n); ok("voce UEFI", entries and entries[0][2] == "Installa Windows")
    if case == "erase" and node:
        sh(f"mount {disk}p1 /m"); f = sh("cd /m && find . -type f"); cfg = open("/m/boot/grub/grub.cfg").read(); sh("umount /m"); print(f)
        ok("shim e GRUB nella EFI", "shimx64.efi" in f and "BOOTX64.EFI" in f.upper()); ok("menu nella EFI", "Installa Prova" in cfg)
finally:
    subprocess.run("umount -l /m /u; losetup -j /img/d.img | cut -d: -f1 | xargs -r losetup -d; losetup -j /img/usb.img | cut -d: -f1 | xargs -r losetup -d", shell=True, capture_output=True)
print("ESITO:", "FALLITO " + str(fails) if fails else "OK"); sys.exit(bool(fails))
