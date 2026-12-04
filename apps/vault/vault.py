"""Cassaforte di Horizon OS: una cartella cifrata con gocryptfs, protetta da password.

I file cifrati stanno in ~/.local/share/horizon-vault/dati (nomi e contenuti illeggibili). Quando la
Cassaforte è aperta, la versione in chiaro compare in ~/Cassaforte; chiudendola la cartella si svuota.
Gira come utente normale: gocryptfs usa FUSE, non servono permessi di amministratore.

  vault.py status | create | open [MINUTI] | close | passwd     (la password arriva da stdin, una per riga)
"""
import json
import os
import shutil
import subprocess
import sys

DATA = os.path.expanduser("~/.local/share/horizon-vault")
CIPHER = os.path.join(DATA, "dati")
MOUNT = os.path.expanduser("~/Cassaforte")
MIN_LEN = 8


class VaultError(Exception):
    pass


def exists():
    return os.path.isfile(os.path.join(CIPHER, "gocryptfs.conf"))


def is_open():
    try:
        with open("/proc/self/mountinfo") as f:
            return any(line.split()[4] == MOUNT for line in f)
    except OSError:
        return os.path.ismount(MOUNT)


def tools():
    return bool(shutil.which("gocryptfs") and (shutil.which("fusermount3") or shutil.which("fusermount")))


def status():
    return {"tools": tools(), "exists": exists(), "open": is_open(), "mount": MOUNT}


def _run(args, stdin):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stderr + p.stdout)


def _check_new(pw):
    if len(pw) < MIN_LEN:
        raise VaultError(f"la password deve avere almeno {MIN_LEN} caratteri")
    if "\n" in pw:
        raise VaultError("la password non può andare a capo")


def create(pw):
    if exists():
        raise VaultError("la Cassaforte esiste già")
    _check_new(pw)
    if os.path.isdir(CIPHER) and os.listdir(CIPHER):
        raise VaultError(f"la cartella {CIPHER} non è vuota")
    os.makedirs(CIPHER, mode=0o700, exist_ok=True)
    os.chmod(DATA, 0o700)
    rc, out = _run(["gocryptfs", "-init", "-q", CIPHER], pw + "\n")
    if rc != 0:
        shutil.rmtree(CIPHER, ignore_errors=True)
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else "creazione non riuscita")


def open_(pw, idle_minutes=15):
    if not exists():
        raise VaultError("la Cassaforte non esiste ancora")
    if is_open():
        return
    os.makedirs(MOUNT, mode=0o700, exist_ok=True)
    if os.listdir(MOUNT):
        raise VaultError(f"{MOUNT} contiene già dei file: spostali prima di aprire la Cassaforte")
    args = ["gocryptfs", "-q"]
    if idle_minutes and int(idle_minutes) > 0:
        args += ["-i", f"{int(idle_minutes)}m"]     # si chiude da sola dopo questi minuti senza uso
    rc, out = _run(args + [CIPHER, MOUNT], pw + "\n")
    if rc == 12:
        raise VaultError("password errata")
    if rc != 0:
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else f"apertura non riuscita ({rc})")


def close():
    if not is_open():
        _tidy()
        return
    fm = shutil.which("fusermount3") or "fusermount"
    rc, out = _run([fm, "-u", MOUNT], "")
    if rc != 0:
        if "busy" in out.lower() or "occupat" in out.lower():
            raise VaultError("un'app sta usando un file della Cassaforte: chiudila e riprova")
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else "chiusura non riuscita")
    _tidy()


def _tidy():
    """La cartella vuota ~/Cassaforte sparisce quando la Cassaforte è chiusa."""
    try:
        if os.path.isdir(MOUNT) and not os.listdir(MOUNT) and not is_open():
            os.rmdir(MOUNT)
    except OSError:
        pass


def passwd(old, new):
    _check_new(new)
    rc, out = _run(["gocryptfs", "-passwd", "-q", CIPHER], old + "\n" + new + "\n")
    if rc == 12:
        raise VaultError("la password attuale è errata")
    if rc != 0:
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else "cambio password non riuscito")


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    lines = [] if argv[0] in ("status", "close") else sys.stdin.read().split("\n")
    try:
        if argv[0] == "status":
            print(json.dumps(status()))
        elif argv[0] == "create":
            create(lines[0])
        elif argv[0] == "open":
            open_(lines[0], int(argv[1]) if len(argv) > 1 else 15)
        elif argv[0] == "close":
            close()
        elif argv[0] == "passwd":
            passwd(lines[0], lines[1] if len(lines) > 1 else "")
        else:
            print(__doc__)
            return 2
    except (VaultError, OSError, subprocess.SubprocessError) as e:
        print("ERRORE:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
