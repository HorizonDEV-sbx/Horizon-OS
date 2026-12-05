#!/usr/bin/env python3
"""Prova completa di Horizon Workspace sul Mac o su Linux, senza iPhone.

Avvia il server di Horizon Account (workspace/server) e l'agente del PC in modalità demo (le azioni
vengono solo scritte nel registro), poi fa quello che fanno le app Apple:
  1. abbinamento con il codice (X25519 + prova HMAC) e approvazione sul PC;
  2. catalogo, azione, profili con richieste firmate; rifiuto di firme sbagliate, ripetizioni, azioni non pubblicate;
  3. Horizon Account: accesso del PC e del telefono, approvazione, comandi in rete locale e tramite il server;
  4. accesso di sistema (0.3.2): uscita da Impostazioni, accesso della 0.3.1 spostato nell'accesso di sistema.

  python3 tests/workspace-test.py            # porte 47910 (agente) e 18090 (server)
  python3 tests/workspace-test.py --keep     # lascia acceso tutto (per provare i simulatori)
"""
import argparse
import base64
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "apps", "workspace"))
import hwcrypto as hc  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--agent-port", type=int, default=47910)
ap.add_argument("--server-port", type=int, default=18090)
ap.add_argument("--keep", action="store_true")
args = ap.parse_args()
AG = f"http://127.0.0.1:{args.agent_port}"
SV = f"http://127.0.0.1:{args.server_port}"
tmp = tempfile.mkdtemp(prefix="hzw-test-")
procs = []
failures = 0


def check(cond, what):
    global failures
    print(("  ok   " if cond else "  NO   ") + what)
    if not cond:
        failures += 1


def http(method, url, body=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def signed_headers(dev, key, method, path, body):
    ts, nonce = str(int(time.time())), secrets.token_hex(12)
    return {"X-HW-Device": dev, "X-HW-Time": ts, "X-HW-Nonce": nonce,
            "X-HW-Sig": hc.sign(key, method, path, ts, nonce, body)}


def signed(dev, key, method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else b""
    return http(method, AG + path, raw=raw if body is not None else None,
                headers=signed_headers(dev, key, method, path, raw))


def wait_up(url):
    for _ in range(50):
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except urllib.error.HTTPError:
            return
        except OSError:
            time.sleep(0.2)
    raise SystemExit(f"non parte: {url}")


env = dict(os.environ, HORIZON_WORKSPACE_DEMO="1", XDG_CONFIG_HOME=os.path.join(tmp, "config"), PYTHONUNBUFFERED="1")
procs.append(subprocess.Popen([sys.executable, os.path.join(ROOT, "workspace", "server", "horizon_account.py"),
                               "--port", str(args.server_port), "--db", os.path.join(tmp, "account.db")],
                              stdout=open(os.path.join(tmp, "server.log"), "w"), stderr=subprocess.STDOUT))
procs.append(subprocess.Popen([sys.executable, os.path.join(ROOT, "apps", "workspace", "agent.py"),
                               "--port", str(args.agent_port)], env=env,
                              stdout=open(os.path.join(tmp, "agent.log"), "w"), stderr=subprocess.STDOUT))
try:
    wait_up(SV + "/v1/health")
    wait_up(AG + "/v1/info")
    admin = {"X-HW-Admin": open(os.path.join(tmp, "config", "horizon-workspace", "admin-token")).read().strip()}

    print("1. abbinamento con il codice")
    st, info = http("GET", AG + "/v1/info")
    check(st == 200 and info["app"] == "horizon-workspace", "info senza firma")
    st, _ = http("GET", AG + "/local/state")
    check(st == 403, "/local senza gettone rifiutato")
    st, c = http("POST", AG + "/local/pairing/start", {}, admin)
    code = c["code"].encode()
    priv, pub = hc.keypair()
    st, r = http("POST", AG + "/v1/pair", {"name": "iPhone di prova", "pub": hc.b64(pub),
                                           "proof": hc.b64(hc.mac(b"000000" if code != b"000000" else b"111111",
                                                                  b"hzw-pair-1" + pub))})
    check(st == 403 and r["error"] == "wrong_code", "codice sbagliato rifiutato")
    st, r = http("POST", AG + "/v1/pair", {"name": "iPhone di prova", "pub": hc.b64(pub),
                                           "proof": hc.b64(hc.mac(code, b"hzw-pair-1" + pub))})
    check(st == 200, "codice giusto accettato")
    pc_pub = hc.unb64(r["pub"])
    check(hc.mac(code, b"hzw-pair-pc-1" + pc_pub + pub) == hc.unb64(r["proof"]), "il PC dimostra di conoscere il codice")
    key = hc.hkdf(hc.shared_secret(priv, pc_pub), code, b"hzw-key-1" + pub + pc_pub)
    st, s = http("GET", AG + "/v1/pair/" + r["request"])
    check(s["status"] == "pending", "in attesa di approvazione")
    st, s = http("GET", AG + "/local/state", headers=admin)
    check(len(s["pending"]) == 1, "il PC vede la richiesta")
    http("POST", AG + "/local/pairing/decide", {"id": r["request"], "allow": True}, admin)
    st, s = http("GET", AG + "/v1/pair/" + r["request"])
    check(s["status"] == "approved", "approvato sul PC")
    dev = s["device"]
    st, r2 = http("POST", AG + "/v1/pair", {"name": "x", "pub": hc.b64(pub), "proof": hc.b64(hc.mac(code, b"hzw-pair-1" + pub))})
    check(st == 409, "il codice vale una volta sola")

    print("2. richieste firmate")
    st, cat = signed(dev, key, "GET", "/v1/catalog")
    check(st == 200 and len(cat["actions"]) >= 10 and cat["profiles"], "catalogo")
    st, r = signed(dev, key, "POST", "/v1/run", {"action": "media.playpause"})
    check(st == 200 and r["ok"], "azione eseguita: " + r.get("message", ""))
    st, r = signed(dev, os.urandom(32), "GET", "/v1/catalog")
    check(st == 401, "chiave sbagliata rifiutata")
    raw = json.dumps({"action": "volume.up"}).encode()
    h = signed_headers(dev, key, "POST", "/v1/run", raw)
    st1, _ = http("POST", AG + "/v1/run", raw=raw, headers=h)
    st2, r = http("POST", AG + "/v1/run", raw=raw, headers=h)
    check(st1 == 200 and st2 == 401 and r["error"] == "replay", "richiesta ripetuta rifiutata")
    st, r = signed(dev, key, "POST", "/v1/run", {"action": "steam:570"})
    check(st == 403, "azione non pubblicata rifiutata")
    st, r = signed(dev, key, "POST", "/v1/run", {"action": "rm -rf /"})
    check(st == 403, "comando arbitrario rifiutato")
    http("PUT", AG + "/local/config", {"published": cat["profiles"] and [a["id"] for a in cat["actions"]] + ["steam:570", "app:firefox.desktop"]}, admin)
    st, r = signed(dev, key, "POST", "/v1/run", {"action": "steam:570"})
    check(st == 200, "gioco Steam pubblicato e avviato: " + r.get("message", ""))
    profiles = cat["profiles"] + [{"id": "serata", "name": "Serata", "symbol": "sparkles",
                                   "items": [{"action": "steam:570", "label": "Dota"}, {"action": "media.playpause"}]}]
    st, r = signed(dev, key, "PUT", "/v1/profiles", {"profiles": profiles, "active_profile": "serata"})
    check(st == 200 and r["active_profile"] == "serata", "profilo creato dall'iPhone e attivato")
    st, r = signed(dev, key, "PUT", "/v1/profiles", {"profiles": [{"id": "x", "name": "x", "items": [{"action": "steam:1"}]}]})
    check(st == 400, "profilo con azione non pubblicata rifiutato")
    st, r = signed(dev, key, "GET", "/v1/status")
    check(st == 200 and r["active_profile"] == "serata", "stato (musica, volume, profilo)")

    print("3. Horizon Account")
    st, r = http("POST", AG + "/local/account/login", {"server": SV, "email": "prova@example.org",
                                                       "password": "password-di-prova", "register": True}, admin)
    check(st == 200, "registrazione e accesso del PC")
    for _ in range(50):
        st, s = http("GET", AG + "/local/state", headers=admin)
        if s["account"]["online"]:
            break
        time.sleep(0.2)
    check(s["account"]["online"], "PC collegato al server")
    st, r = http("POST", SV + "/v1/auth/login", {"email": "prova@example.org", "password": "sbagliata"})
    check(st == 401, "password sbagliata rifiutata")
    st, r = http("POST", SV + "/v1/auth/login", {"email": "prova@example.org", "password": "password-di-prova",
                                                 "device": {"name": "iPhone account", "kind": "phone"}})
    tok = {"Authorization": "Bearer " + r["token"]}
    st, pcs = http("GET", SV + "/v1/pcs", headers=tok)
    pc = pcs["pcs"][0]
    check(pc["online"] and pc["catalog"]["pc"]["id"] == info["id"], "il telefono vede il PC e il suo catalogo")
    akey, adev = base64.b64decode(pc["lan_key"]), "acct:" + pc["device_id"]
    st, r = signed(adev, akey, "GET", "/v1/catalog")
    check(st == 403 and r["error"] == "approval_required", "dispositivo dell'account da approvare sul PC")
    http("POST", AG + "/local/account/decide", {"id": pc["device_id"], "allow": True}, admin)
    st, r = signed(adev, akey, "POST", "/v1/run", {"action": "volume.mute"})
    check(st == 200, "azione in rete locale con la chiave dell'account")
    # tramite il server (fuori casa)
    raw = json.dumps({"action": "media.next"}).encode()
    h = signed_headers(adev, akey, "POST", "/v1/run", raw)
    st, r = http("POST", f"{SV}/v1/pcs/{pc['id']}/commands",
                 {"request": {"method": "POST", "path": "/v1/run", "headers": h, "body": hc.b64(raw)}}, tok)
    check(st == 202, "richiesta consegnata al server")
    st, r = http("GET", f"{SV}/v1/commands/{r['command_id']}?wait=20", headers=tok)
    check(r.get("status") == "done" and r["result"]["status"] == 200, "azione eseguita tramite il server: "
          + str(r.get("result", {}).get("body", {}).get("message")))
    h = signed_headers(adev, os.urandom(32), "POST", "/v1/run", raw)
    st, r = http("POST", f"{SV}/v1/pcs/{pc['id']}/commands",
                 {"request": {"method": "POST", "path": "/v1/run", "headers": h, "body": hc.b64(raw)}}, tok)
    st, r = http("GET", f"{SV}/v1/commands/{r['command_id']}?wait=20", headers=tok)
    check(r["result"]["status"] == 401, "il server non può falsificare richieste (firma sbagliata rifiutata dal PC)")
    st, acc = http("GET", SV + "/v1/account", headers=tok)
    http("DELETE", f"{SV}/v1/devices/{pc['device_id']}", headers=tok)
    time.sleep(1)
    st, r = signed(adev, akey, "GET", "/v1/catalog")
    check(st == 401, "dispositivo tolto dall'account non più accettato")

    print("4. accesso di sistema (Horizon OS 0.3.2)")
    sess = os.path.join(tmp, "config", "horizon-account", "session.json")
    check(json.load(open(sess)).get("email") == "prova@example.org", "l'accesso fatto da Workspace è l'accesso di sistema")
    os.remove(sess)        # uscita da Impostazioni → Horizon Account
    for _ in range(40):
        st, s = http("GET", AG + "/local/state", headers=admin)
        if not s["account"]["logged"]:
            break
        time.sleep(0.25)
    check(not s["account"]["logged"], "uscita di sistema: Workspace se ne accorge")
    procs[1].terminate()
    procs[1].wait()
    st, r = http("POST", SV + "/v1/auth/login", {"email": "prova@example.org", "password": "password-di-prova",
                                                 "device": {"name": "PC 0.3.1", "kind": "pc"}})
    cfgp = os.path.join(tmp, "config", "horizon-workspace", "config.json")
    c = json.load(open(cfgp))
    c["account"] = {"server": SV, "email": "prova@example.org", "token": r["token"], "device_id": r["device_id"], "approved": []}
    json.dump(c, open(cfgp, "w"))
    procs[1] = subprocess.Popen([sys.executable, os.path.join(ROOT, "apps", "workspace", "agent.py"),
                                 "--port", str(args.agent_port)], env=env,
                                stdout=open(os.path.join(tmp, "agent2.log"), "w"), stderr=subprocess.STDOUT)
    wait_up(AG + "/v1/info")
    check(json.load(open(sess)).get("device_id") == r["device_id"] and "token" not in json.load(open(cfgp))["account"],
          "accesso della 0.3.1 spostato nell'accesso di sistema")
    for _ in range(50):
        st, s = http("GET", AG + "/local/state", headers=admin)
        if s["account"]["online"]:
            break
        time.sleep(0.2)
    check(s["account"]["online"], "dopo l'aggiornamento il PC resta collegato all'account")

    print()
    print("tutto ok" if not failures else f"{failures} controlli falliti (registri in {tmp})")
    if args.keep:
        print(f"agente {AG}, server {SV}, registri in {tmp}. Ctrl-C per fermare.")
        while True:
            time.sleep(3600)
finally:
    for p in procs:
        p.terminate()
sys.exit(1 if failures else 0)
