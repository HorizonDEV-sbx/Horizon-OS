#!/usr/bin/env python3
"""Prova del recupero della Cassaforte con Horizon Account, con il vero gocryptfs (senza FUSE: crea,
legge la chiave principale e cambia la password, non monta la cartella).

Serve Linux con gocryptfs e gocryptfs-xray. Sul Mac, in un container arm64 (veloce, nativo):

  docker run --rm --platform linux/arm64 -v "$PWD":/src:ro ubuntu:26.04 sh -c \\
    'apt-get update -qq && apt-get install -y -qq gocryptfs python3 >/dev/null && python3 /src/tests/vault-recovery-test.py'
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="vault-rec-")
os.environ.update(HOME=os.path.join(tmp, "home"), XDG_CONFIG_HOME=os.path.join(tmp, "home", ".config"),
                  HORIZON_ACCOUNT_SERVER="http://127.0.0.1:18290")
os.makedirs(os.environ["HOME"])
sys.path.insert(0, os.path.join(ROOT, "apps", "vault"))
sys.path.insert(0, os.path.join(ROOT, "apps", "common", "python"))
import hzaccount as hza  # noqa: E402
import vault  # noqa: E402

OUTBOX = os.path.join(tmp, "outbox")
failures = 0


def check(cond, what):
    global failures
    print(("  ok   " if cond else "  NO   ") + what)
    if not cond:
        failures += 1


def can_unlock(pw):
    p = subprocess.run(["gocryptfs-xray", "-dumpmasterkey", os.path.join(vault.CIPHER, "gocryptfs.conf")],
                       input=pw + "\n", capture_output=True, text=True)
    return p.returncode == 0


def last_code():
    m = json.load(open(sorted(glob.glob(os.path.join(OUTBOX, "*.json")))[-1]))
    return next(w for w in m["text"].split() if w.isdigit() and len(w) == 6)


srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "workspace", "server", "horizon_account.py"),
                        "--port", "18290", "--db", os.path.join(tmp, "a.db")],
                       env=dict(os.environ, HORIZON_ACCOUNT_MAIL_OUTBOX=OUTBOX), stdout=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            urllib.request.urlopen("http://127.0.0.1:18290/v1/health", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    print("1. Cassaforte con recupero")
    try:
        vault.create("password-vecchia", recovery=True)
    except vault.VaultError as e:
        check("non è attivo" in str(e) and vault.exists(), "senza account: Cassaforte creata, recupero spiegato: " + str(e))
    import shutil
    shutil.rmtree(vault.DATA)
    hza.register(hza.default_server(), "cassa@example.org", "password-account")
    hza.login(hza.default_server(), "cassa@example.org", "password-account")
    vault.create("password-vecchia", recovery=True)
    st = vault.status()
    check(st["exists"] and st["recovery"] and st["recovery_email"] == "cassa@example.org", "creata con recupero attivo")
    info = vault.recovery_info()
    check(len(open(vault.RECOVERY).read()) < 400 and "password" not in open(vault.RECOVERY).read(),
          "recupero.json contiene solo la metà mescolata")
    try:
        vault.recovery_on("sbagliata")
        check(False, "password sbagliata rifiutata per attivare il recupero")
    except vault.VaultError as e:
        check("errata" in str(e), "password sbagliata rifiutata per attivare il recupero")

    print("2. password dimenticata")
    masked = vault.recovery_send()
    check(masked.startswith("ca") and "@example.org" in masked, "codice mandato a " + masked)
    try:
        vault.recovery_finish("000000" if last_code() != "000000" else "111111", "password-nuova")
        check(False, "codice sbagliato rifiutato")
    except vault.VaultError as e:
        check("sbagliato" in str(e), "codice sbagliato rifiutato")
    check(can_unlock("password-vecchia"), "la password vecchia vale ancora")
    vault.recovery_finish(last_code(), "password-nuova")
    check(can_unlock("password-nuova"), "nuova password impostata con il codice")
    check(not can_unlock("password-vecchia"), "la password vecchia non vale più")
    check(not os.path.exists(os.path.join(vault.CIPHER, "gocryptfs.conf.bak")), "niente copia con la vecchia password")
    check(vault.recovery_info()["vault_id"] == info["vault_id"], "il recupero resta attivo per la prossima volta")

    print("3. sicurezza")
    try:
        vault.recovery_finish(last_code(), "altra-password")
        check(False, "codice già usato rifiutato")
    except vault.VaultError as e:
        check("scaduto" in str(e), "codice già usato rifiutato")
    hza.logout()
    try:
        vault.recovery_send()
        check(False, "senza accesso all'account niente recupero")
    except vault.VaultError as e:
        check("accedi" in str(e), "senza accesso all'account niente recupero: " + str(e))
    hza.register(hza.default_server(), "altro@example.org", "password-altro")
    hza.login(hza.default_server(), "altro@example.org", "password-altro")
    try:
        vault.recovery_send()
        check(False, "un altro account non può recuperarla")
    except vault.VaultError as e:
        check("cassa@example.org" in str(e), "un altro account non può recuperarla")
    hza.logout()
    hza.login(hza.default_server(), "cassa@example.org", "password-account")
    vault.recovery_off()
    check(not vault.status()["recovery"] and hza.vault_list()["vaults"] == [], "recupero spento: tolto anche dal server")
finally:
    srv.terminate()
print("tutto ok" if not failures else f"{failures} controlli falliti")
sys.exit(1 if failures else 0)
