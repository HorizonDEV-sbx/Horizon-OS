"""Cassaforte di Horizon OS: una cartella cifrata con gocryptfs, protetta da password.

I file cifrati stanno in ~/.local/share/horizon-vault/dati (nomi e contenuti illeggibili). Quando la
Cassaforte è aperta, la versione in chiaro compare in ~/Cassaforte; chiudendola la cartella si svuota.
Gira come utente normale: gocryptfs usa FUSE, non servono permessi di amministratore.

Recupero con Horizon Account (0.3.2, facoltativo): la chiave principale della Cassaforte viene divisa in
due metà che da sole non servono a niente. Il PC tiene la chiave mescolata (XOR) con un segreto casuale
(recupero.json); il server di Horizon Account custodisce solo quel segreto. Se dimentichi la password,
il server lo consegna al PC dopo un codice mandato via email al proprietario dell'account, e il PC
imposta una nuova password con la chiave principale (gocryptfs -passwd -masterkey). Né il server né chi
ruba il disco hanno da soli entrambe le metà.

  vault.py status | create | open [MINUTI] | close | passwd     (la password arriva da stdin, una per riga)
  vault.py recovery-on | recovery-off | recovery-send | recovery-finish CODICE
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys

sys.path.insert(0, "/usr/lib/horizon/python")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common", "python"))
import hzaccount as hza  # noqa: E402

DATA = os.path.expanduser("~/.local/share/horizon-vault")
CIPHER = os.path.join(DATA, "dati")
MOUNT = os.path.expanduser("~/Cassaforte")
RECOVERY = os.path.join(DATA, "recupero.json")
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
    r = recovery_info()
    return {"tools": tools(), "exists": exists(), "open": is_open(), "mount": MOUNT,
            "recovery": bool(r), "recovery_email": r.get("email", ""), "account": hza.session().get("email", "")}


def _run(args, stdin):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stderr + p.stdout)


def _check_new(pw):
    if len(pw) < MIN_LEN:
        raise VaultError(f"la password deve avere almeno {MIN_LEN} caratteri")
    if "\n" in pw:
        raise VaultError("la password non può andare a capo")


def create(pw, recovery=False):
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
    if recovery:
        try:
            recovery_on(pw)
        except VaultError as e:
            raise VaultError(f"Cassaforte creata, ma il recupero con Horizon Account non è attivo: {e}")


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


# ---------------------------------------------------------------- recupero con Horizon Account

def recovery_info():
    try:
        with open(RECOVERY) as f:
            d = json.load(f)
        return d if d.get("vault_id") and d.get("wrapped") else {}
    except (OSError, ValueError):
        return {}


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def _master_key(pw):
    """Chiave principale (32 byte) letta con la password (gocryptfs-xray, la password arriva da stdin)."""
    rc, out = _run(["gocryptfs-xray", "-dumpmasterkey", os.path.join(CIPHER, "gocryptfs.conf")], pw + "\n")
    if rc != 0:
        if "incorrect" in out.lower() or rc in (8, 12):
            raise VaultError("password errata")
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else "chiave non leggibile")
    hexkey = out.strip().splitlines()[-1].strip()
    try:
        mk = bytes.fromhex(hexkey)
    except ValueError:
        raise VaultError("risposta inattesa di gocryptfs-xray")
    if len(mk) != 32:
        raise VaultError("risposta inattesa di gocryptfs-xray")
    return mk


def _account_error(e):
    return VaultError(e.message if isinstance(e, hza.AccountError) else str(e))


def recovery_on(pw):
    """Attiva il recupero: serve la password attuale e l'accesso a Horizon Account."""
    if not exists():
        raise VaultError("la Cassaforte non esiste ancora")
    s = hza.session()
    if not s:
        raise VaultError("accedi prima a Horizon Account (Impostazioni → Horizon Account)")
    mk = _master_key(pw)
    secret = secrets.token_bytes(32)
    vid = recovery_info().get("vault_id") or "v-" + secrets.token_hex(8)
    try:
        hza.vault_escrow(vid, secret, f"Cassaforte di {hza.device_name()}")
    except hza.AccountError as e:
        raise _account_error(e)
    info = {"vault_id": vid, "wrapped": base64.b64encode(_xor(mk, secret)).decode(),
            "check": hmac.new(secret, mk, hashlib.sha256).hexdigest(), "email": s["email"], "server": s["server"]}
    fd = os.open(RECOVERY + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(info, f)
    os.replace(RECOVERY + ".tmp", RECOVERY)


def recovery_off():
    info = recovery_info()
    if info and hza.logged_in():
        try:
            hza.vault_forget(info["vault_id"])
        except hza.AccountError:
            pass
    try:
        os.remove(RECOVERY)
    except FileNotFoundError:
        pass


def _recovery_ready():
    info = recovery_info()
    if not info:
        raise VaultError("per questa Cassaforte il recupero con Horizon Account non è attivo")
    s = hza.session()
    if not s:
        raise VaultError(f"accedi a Horizon Account con {info.get('email', 'lo stesso account')} per recuperarla")
    if info.get("email") and s.get("email") != info["email"]:
        raise VaultError(f"il recupero è legato all'account {info['email']}: accedi con quello")
    return info


def recovery_send():
    """Manda il codice all'email dell'account. Restituisce l'email mascherata."""
    info = _recovery_ready()
    try:
        return hza.vault_recover(info["vault_id"])
    except hza.AccountError as e:
        raise _account_error(e)


def recovery_finish(code, new):
    """Con il codice dell'email: ricompone la chiave principale e imposta la nuova password."""
    _check_new(new)
    info = _recovery_ready()
    try:
        secret = hza.vault_recover_confirm(info["vault_id"], code)
    except hza.AccountError as e:
        raise _account_error(e)
    mk = _xor(base64.b64decode(info["wrapped"]), secret)
    if not hmac.compare_digest(hmac.new(secret, mk, hashlib.sha256).hexdigest(), info.get("check", "")):
        raise VaultError("il segreto del server non corrisponde a questa Cassaforte")
    rc, out = _run(["gocryptfs", "-passwd", "-q", "-masterkey=stdin", CIPHER], mk.hex() + "\n" + new + "\n")
    if rc != 0:
        raise VaultError(out.strip().splitlines()[-1] if out.strip() else "nuova password non impostata")
    try:   # la copia di gocryptfs.conf con la vecchia password non serve più
        os.remove(os.path.join(CIPHER, "gocryptfs.conf.bak"))
    except OSError:
        pass


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    lines = [] if argv[0] in ("status", "close", "recovery-off", "recovery-send") else sys.stdin.read().split("\n")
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
        elif argv[0] == "recovery-on":
            recovery_on(lines[0])
        elif argv[0] == "recovery-off":
            recovery_off()
        elif argv[0] == "recovery-send":
            print(recovery_send())
        elif argv[0] == "recovery-finish" and len(argv) > 1:
            recovery_finish(argv[1], lines[0])
        else:
            print(__doc__)
            return 2
    except (VaultError, OSError, subprocess.SubprocessError) as e:
        print("ERRORE:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
