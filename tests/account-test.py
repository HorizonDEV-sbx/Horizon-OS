#!/usr/bin/env python3
"""Prova di Horizon Account di sistema (Horizon OS 0.3.2) sul Mac o su Linux, senza Plasma.

Avvia il server (workspace/server, email scritte in una cartella invece di partire) e simula due PC
dello stesso utente (due XDG_CONFIG_HOME, desktop finto in un file JSON):
  1. registrazione, accesso, password sbagliata, recupero della password via email;
  2. profilo (nome e foto) applicato all'utente del PC;
  3. impostazioni sincronizzate tra i due PC (tema, accento, sfondo), anche al primo collegamento;
  4. presenza: un servizio annunciato su un PC (es. Kinect) visto dall'altro;
  5. recupero della Cassaforte: segreto diviso tra PC e server, codice via email (anche codici sbagliati).

  python3 tests/account-test.py
"""
import base64
import glob
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("PORT", "18190"))
SV = f"http://127.0.0.1:{PORT}"
tmp = tempfile.mkdtemp(prefix="hza-test-")
OUTBOX = os.path.join(tmp, "outbox")
failures = 0
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def check(cond, what):
    global failures
    print(("  ok   " if cond else "  NO   ") + what)
    if not cond:
        failures += 1


def pc_env(name):
    d = os.path.join(tmp, name)
    os.makedirs(os.path.join(d, "run"), exist_ok=True)
    return dict(os.environ, XDG_CONFIG_HOME=os.path.join(d, "config"), XDG_DATA_HOME=os.path.join(d, "data"),
                XDG_RUNTIME_DIR=os.path.join(d, "run"), HORIZON_ACCOUNT_FAKE_DESKTOP=os.path.join(d, "desktop.json"),
                HORIZON_ACCOUNT_CONF=os.path.join(tmp, "account.conf"), PYTHONPATH=os.path.join(ROOT, "apps", "common", "python"))


def py(env, code):
    """Esegue codice con la libreria hzaccount nell'ambiente di un PC; restituisce l'ultima riga (JSON)."""
    p = subprocess.run([sys.executable, "-c", "import json, hzaccount as hza\n" + code], env=env,
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return {"_error": (p.stderr.strip().splitlines() or ["?"])[-1]}
    out = p.stdout.strip().splitlines()
    return json.loads(out[-1]) if out else None


def agent(env):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "apps", "account", "agent.py"), "--once"], env=env,
                       capture_output=True, text=True, timeout=60)
    return (p.stdout + p.stderr).strip()


def desktop(env):
    try:
        with open(env["HORIZON_ACCOUNT_FAKE_DESKTOP"]) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def set_desktop(env, **kw):
    d = desktop(env)
    d.update(kw)
    with open(env["HORIZON_ACCOUNT_FAKE_DESKTOP"], "w") as f:
        json.dump(d, f)


def last_code():
    files = sorted(glob.glob(os.path.join(OUTBOX, "*.json")))
    if not files:
        return None, None
    m = json.load(open(files[-1]))
    code = next((w for w in m["text"].split() if w.isdigit() and len(w) == 6), None)
    return m, code


srv = subprocess.Popen([sys.executable, os.path.join(ROOT, "workspace", "server", "horizon_account.py"),
                        "--port", str(PORT), "--db", os.path.join(tmp, "account.db")],
                       env=dict(os.environ, HORIZON_ACCOUNT_MAIL_OUTBOX=OUTBOX),
                       stdout=open(os.path.join(tmp, "server.log"), "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(50):
        try:
            urllib.request.urlopen(SV + "/v1/health", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    with open(os.path.join(tmp, "account.conf"), "w") as f:
        f.write(f"# server predefinito\nserver={SV}\n")
    A, B = pc_env("pc-a"), pc_env("pc-b")
    EMAIL, PW = "prova@example.org", "password-di-prova"

    print("1. accesso e recupero della password")
    r = py(A, "print(json.dumps(hza.default_server()))")
    check(r == SV, "server predefinito da /etc/horizon/account.conf")
    r = py(A, "hza.check_server('http://example.org')")
    check("https" in str(r.get("_error", "")), "http:// rifiutato per un server in Internet")
    r = py(A, f"hza.register(hza.default_server(), '{EMAIL}', '{PW}'); r = hza.login(hza.default_server(), '{EMAIL}', '{PW}', 'PC A'); print(json.dumps(hza.session()))")
    check(r.get("email") == EMAIL and r.get("token"), "registrazione e accesso del PC A")
    r = py(B, f"hza.login(hza.default_server(), '{EMAIL}', 'sbagliata')")
    check("sbagliate" in r.get("_error", ""), "password sbagliata rifiutata")
    r = py(B, f"hza.reset_request(hza.default_server(), 'nessuno@example.org'); print(1)")
    check(r == 1 and last_code()[0] is None, "email sconosciuta: stessa risposta, nessuna email")
    py(B, f"hza.reset_request(hza.default_server(), '{EMAIL}'); print(1)")
    mail, code = last_code()
    check(mail and mail["to"] == EMAIL and code, "codice per la nuova password arrivato via email")
    r = py(B, f"hza.reset_confirm(hza.default_server(), '{EMAIL}', '000000' if '{code}' != '000000' else '111111', 'nuova-password-1')")
    check("sbagliato" in r.get("_error", ""), "codice sbagliato rifiutato")
    r = py(B, f"hza.reset_confirm(hza.default_server(), '{EMAIL}', '{code}', 'nuova-password-1'); print(1)")
    check(r == 1, "nuova password impostata con il codice")
    r = py(B, f"hza.reset_confirm(hza.default_server(), '{EMAIL}', '{code}', 'altra-password')")
    check("_error" in r, "il codice vale una volta sola")
    PW = "nuova-password-1"
    r = py(A, "print(json.dumps(hza.account()['email']))")
    check(r == EMAIL, "il PC A resta collegato dopo il cambio di password")

    print("2. profilo")
    r = py(A, f"import base64; print(json.dumps(hza.set_profile('Simone Prova', base64.b64decode('{base64.b64encode(PNG).decode()}'))['name']))")
    check(r == "Simone Prova", "nome e foto salvati nell'account")
    r = py(A, "hza.set_profile(photo=b'non una foto')")
    check("PNG" in r.get("_error", ""), "foto non PNG/JPEG rifiutata")
    wp = os.path.join(tmp, "sfondo-a.png")
    open(wp, "wb").write(PNG + b"sfondo")
    set_desktop(A, plasma={"colorscheme": "HorizonDark", "accent": "204,77,240", "icons": "breeze-dark",
                           "cursor": "breeze_cursors"}, wallpaper=wp)
    out = agent(A)
    check("plasma inviato" in out and "wallpaper inviato" in out, "PC A manda tema e sfondo: " + out.replace("\n", " | "))
    set_desktop(B, plasma={"colorscheme": "BreezeLight", "accent": "", "icons": "breeze", "cursor": "breeze_cursors"})
    py(B, f"hza.login(hza.default_server(), '{EMAIL}', '{PW}', 'PC B'); print(1)")
    out = agent(B)
    d = desktop(B)
    check(d.get("realname") == "Simone Prova" and d.get("icon") and open(d["icon"], "rb").read() == PNG,
          "nome e foto applicati all'utente del PC B")

    print("3. impostazioni sincronizzate")
    check(d["plasma"]["colorscheme"] == "HorizonDark" and "plasma ricevuto" in out and "inviato" not in out,
          "PC B appena collegato riceve il tema dell'account (non manda il suo)")
    check(d.get("wallpaper") and open(d["wallpaper"], "rb").read() == PNG + b"sfondo", "PC B riceve lo sfondo")
    out = agent(B)
    check("inviato" not in out and "ricevuto" not in out, "nessun rimbalzo al giro dopo: " + out)
    time.sleep(0.05)
    set_desktop(B, plasma=dict(desktop(B)["plasma"], colorscheme="BreezeLight"))
    out = agent(B)
    check("plasma inviato" in out, "cambio sul PC B inviato")
    out = agent(A)
    check(desktop(A)["plasma"]["colorscheme"] == "BreezeLight", "il PC A riceve il cambio: " + out)
    py(A, "hza.save_settings(sync=False); print(1)")
    set_desktop(A, plasma=dict(desktop(A)["plasma"], colorscheme="BreezeClassic"))
    out = agent(A)
    check("inviato" not in out, "sincronizzazione spenta: niente inviato")
    py(A, "hza.save_settings(sync=True); print(1)")

    print("4. presenza")
    py(A, "hza.announce('kinect', {'port': 5900, 'addresses': ['192.168.1.20'], 'name': 'PC A'}); print(1)")
    agent(A)
    r = py(B, "print(json.dumps([d for d in hza.presence() if d['services'].get('kinect')]))")
    check(len(r) == 1 and r[0]["name"] == "PC A" and r[0]["services"]["kinect"]["port"] == 5900,
          "il PC B vede Kinect acceso sul PC A")
    py(A, "hza.announce('kinect', None); print(1)")
    agent(A)
    r = py(B, "print(json.dumps([d for d in hza.presence() if d['services'].get('kinect')]))")
    check(r == [], "Kinect spento: sparisce")

    print("5. recupero della Cassaforte")
    r = py(A, "import os; hza.vault_escrow('v-prova', b'R' * 32, 'Cassaforte di PC A'); print(json.dumps(hza.vault_list()['vaults']))")
    check(len(r) == 1 and "secret" not in r[0], "metà del segreto custodita dal server (l'elenco non la mostra)")
    r = py(A, "print(json.dumps(hza.vault_recover('v-prova')))")
    mail, code = last_code()
    check(r.startswith("pr") and "•" in r and mail and "Cassaforte" in mail["subject"], "codice via email: " + str(r))
    for i in range(5):
        py(A, "hza.vault_recover_confirm('v-prova', '999999' if '%s' != '999999' else '888888')" % code)
    r = py(A, f"hza.vault_recover_confirm('v-prova', '{code}')")
    check("scaduto" in r.get("_error", ""), "dopo 5 codici sbagliati il codice non vale più")
    py(A, "hza.vault_recover('v-prova'); print(1)")
    mail, code = last_code()
    r = py(B, f"print(json.dumps(hza.vault_recover_confirm('v-prova', '{code}').decode()))")
    check(r == "R" * 32, "il codice funziona da qualsiasi PC dello stesso account")
    py(A, "hza.vault_recover('v-prova'); print(1)")
    mail, code = last_code()
    r = py(A, f"print(json.dumps(hza.vault_recover_confirm('v-prova', '{code}').decode()))")
    check(r == "R" * 32, "codice giusto: il PC riceve la sua metà del segreto")
    st = subprocess.run(["curl", "-s", SV + "/v1/vault"], capture_output=True, text=True).stdout
    check("unauthorized" in st, "senza accesso niente Cassaforte")

    print("6. uscita")
    py(B, "hza.logout(); print(1)")
    r = py(A, "print(json.dumps([d['name'] for d in hza.account()['devices']]))")
    check(r == ["PC A"], "il PC B uscito sparisce dai dispositivi dell'account")
    out = agent(B)
    check(out.endswith("fuori"), "agente del PC B fermo dopo l'uscita")
finally:
    srv.terminate()

print()
print("tutto ok" if not failures else f"{failures} controlli falliti (registri in {tmp})")
sys.exit(1 if failures else 0)
