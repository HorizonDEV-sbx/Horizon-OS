#!/usr/bin/env python3
"""Crea il pacchetto horizon-os-core con i file di Horizon presi dal chroot.

  mkcore.py CHROOT VERSION OUTDIR LISTFILE [LISTFILE...]

Ogni LISTFILE contiene percorsi o glob relativi alla radice (una riga ciascuno, # = commento,
"!glob" = escludi). I file che appartengono già a un altro pacchetto (es. /etc/gtk-3.0/settings.ini
di libgtk-3-common) non possono stare nel nostro .deb: vanno in /usr/share/horizon/overrides e li
copia il postinst. Così dpkg conosce ogni file di Horizon: gli aggiornamenti li sostituiscono e
cancellano quelli eliminati, e il sistema resta coerente con la ISO.
"""
import fnmatch
import glob
import os
import shutil
import subprocess
import sys

PKG = "horizon-os-core"


def owners(chroot):
    owned = set()
    info = os.path.join(chroot, "var/lib/dpkg/info")
    for lst in glob.glob(os.path.join(info, "*.list")):
        if os.path.basename(lst).split(":")[0] == f"{PKG}.list":
            continue
        with open(lst, encoding="utf-8", errors="replace") as f:
            owned.update(line.rstrip("\n").lstrip("/") for line in f)
    return owned


def expand(chroot, patterns):
    inc, exc = [], []
    for p in patterns:
        (exc if p.startswith("!") else inc).append(p.lstrip("!"))
    files = set()
    for pat in inc:
        for hit in glob.glob(os.path.join(chroot, pat)):
            if os.path.isdir(hit) and not os.path.islink(hit):
                for dp, _dn, fn in os.walk(hit):
                    for n in fn:
                        files.add(os.path.relpath(os.path.join(dp, n), chroot))
            elif os.path.lexists(hit):
                files.add(os.path.relpath(hit, chroot))
    return sorted(f for f in files if "__pycache__" not in f
                  and not any(fnmatch.fnmatch(f, e) for e in exc))


def main():
    chroot, version, outdir, *lists = sys.argv[1:]
    patterns = []
    for lf in lists:
        for line in open(lf, encoding="utf-8"):
            line = line.split("#", 1)[0].strip()
            if line:
                patterns.append(line)
    files = expand(chroot, patterns)
    owned = owners(chroot)
    stage = os.path.join(outdir, "core-stage")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(os.path.join(stage, "DEBIAN"))
    over = 0
    for rel in files:
        dst_rel = rel
        if rel in owned:
            dst_rel = os.path.join("usr/share/horizon/overrides", rel)
            over += 1
        src, dst = os.path.join(chroot, rel), os.path.join(stage, dst_rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        else:
            shutil.copy2(src, dst)
    size = sum(os.path.getsize(os.path.join(dp, n)) for dp, _d, fn in os.walk(stage) for n in fn
               if not os.path.islink(os.path.join(dp, n))) // 1024
    with open(os.path.join(stage, "DEBIAN", "control"), "w") as f:
        f.write(f"""Package: {PKG}
Version: {version}
Architecture: all
Maintainer: Horizon OS <noreply@horizon-os.example>
Installed-Size: {size}
Section: misc
Priority: optional
Description: Horizon OS - componenti del sistema
 Applicazioni (Specsheet, Neo Diagnostics, App Store, Aggiornamenti), profili Neo,
 tema, splash, configurazione di sistema e identità di Horizon OS.
""")
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "core-postinst.sh"),
                os.path.join(stage, "DEBIAN", "postinst"))
    os.chmod(os.path.join(stage, "DEBIAN", "postinst"), 0o755)
    for dp, dn, fn in os.walk(stage):       # permessi puliti (gli asset possono arrivare con 600)
        for n in dn:
            os.chmod(os.path.join(dp, n), 0o755)
        for n in fn:
            p = os.path.join(dp, n)
            if not os.path.islink(p) and "DEBIAN" not in p:
                os.chmod(p, 0o755 if os.stat(p).st_mode & 0o111 else 0o644)
    deb = os.path.join(outdir, f"{PKG}_{version}_all.deb")
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zzstd", "--build", stage, deb],
                   check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(stage)
    print(f"{deb}: {len(files)} file ({over} in overrides), {size} KiB")


if __name__ == "__main__":
    main()
