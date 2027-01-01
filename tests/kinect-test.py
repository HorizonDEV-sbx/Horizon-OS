#!/usr/bin/env python3
"""Prova di Horizon Kinect da capo a capo: PC (VM QEMU con Horizon OS) ↔ tablet (emulatore Android).

  python3 tests/kinect-test.py [--disk tests/runs/disk-upd.qcow2]

Nella VM avvia lo schermo virtuale con krfb-virtualmonitor (come fa l'app Horizon Kinect, codice
123456) e apre l'app per la schermata; la porta 5900 della VM è inoltrata a 15901 del Mac
(HZ_HOSTFWD). L'emulatore Android (già avviato, con Horizon Kinect installata) si collega a
10.0.2.2:15901: il Mac visto dall'emulatore. Risultati e schermate in tests/runs/kinect/.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ["HZ_HOSTFWD"] = "tcp::15901-:5900"
import vm  # noqa: E402

spec = importlib.util.spec_from_file_location("it", os.path.join(ROOT, "tests", "install-test.py"))
it = importlib.util.module_from_spec(spec)
spec.loader.exec_module(it)

ADB = os.path.expanduser("~/Library/Android/sdk/platform-tools/adb")
NAME = "upd"
SESSION = ("export XDG_RUNTIME_DIR=/run/user/$(id -u) WAYLAND_DISPLAY=wayland-0 "
           "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus; ")


def adb(*a, out=None):
    r = subprocess.run([ADB, *a], capture_output=True)
    if out:
        open(out, "wb").write(r.stdout)
    return r.stdout.decode("utf-8", "replace")


def tap_text(text):
    adb("shell", "uiautomator", "dump", "/sdcard/u.xml")
    xml = adb("shell", "cat", "/sdcard/u.xml")
    i = xml.rfind(f'text="{text}"')     # l'ultimo: il pulsante, non il titolo della sezione
    if i < 0:
        return False
    b = xml[xml.find('bounds="', i) + 8:]
    b = b[:b.find('"')].replace("][", ",").strip("[]").split(",")
    x1, y1, x2, y2 = map(int, b)
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--disk", default=os.path.join(vm.RUNS, "disk-upd.qcow2"))
    a = ap.parse_args()
    e = it.env()
    out = os.path.join(vm.RUNS, "kinect")
    os.makedirs(out, exist_ok=True)
    r = it.Run(NAME, out)
    it.start(NAME, boot="disk", keep_vars=True, disk_file=a.disk)
    r.login(e["TEST_USER"], e["TEST_PASSWORD"])
    res = {}
    r.sh("for i in $(seq 1 300); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; echo ok", 400)
    time.sleep(40)
    res["version"] = r.sh("grep PRETTY /etc/os-release")
    res["krfb"] = r.sh("dpkg-query -W -f='${Version}' krfb 2>&1; command -v krfb-virtualmonitor horizon-kinect")
    res["help"] = r.sh("krfb-virtualmonitor --help 2>&1 | head -25")
    # Come il pulsante Avvia dell'app (stessi argomenti di apps/kinect/main.py)
    r.sh(SESSION + "nohup krfb-virtualmonitor --name 'Horizon Kinect' --resolution 1920x1200 "
         "--password 123456 --port 5900 > /tmp/kvm.log 2>&1 & sleep 8; echo ok", 60)
    res["listen"] = r.sh("ss -ltn | grep -c ':5900 '; tail -5 /tmp/kvm.log")
    res["outputs"] = r.sh(SESSION + "kscreen-doctor -o 2>&1 | sed 's/\\x1b\\[[0-9;]*m//g' | grep -E '^Output' ")
    # l'app sul PC, per la schermata
    r.sh(SESSION + "nohup horizon-kinect >/tmp/hk.log 2>&1 & sleep 12; echo ok", 60)
    r.shot("pc-app")

    # tablet: Horizon Kinect nell'emulatore si collega al PC
    adb("shell", "am", "force-stop", "org.horizon.kinect")
    adb("shell", "am", "start", "-n", "org.horizon.kinect/.MainActivity")
    time.sleep(4)
    adb("shell", "pm", "clear", "org.horizon.kinect")
    adb("shell", "am", "start", "-n", "org.horizon.kinect/.MainActivity")
    time.sleep(4)
    adb("shell", "uiautomator", "dump", "/sdcard/u.xml")
    xml = adb("shell", "cat", "/sdcard/u.xml")
    edits = [s for s in xml.split("<node") if 'class="android.widget.EditText"' in s]
    for node, value in zip(edits, ["10.0.2.2:15901", "123456"]):
        b = node[node.find('bounds="') + 8:]
        b = b[:b.find('"')].replace("][", ",").strip("[]").split(",")
        x1, y1, x2, y2 = map(int, b)
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
        adb("shell", "input", "text", value)
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    time.sleep(1)
    tap_text("Collegati")
    time.sleep(15)
    adb("exec-out", "screencap", "-p", out=os.path.join(out, "tablet-schermo-pc.png"))
    res["crash"] = adb("logcat", "-d", "-b", "crash")[-500:]
    res["clients"] = r.sh("tail -5 /tmp/kvm.log; ss -tn | grep -c ':5900 '")
    r.shot("pc-dopo-collegamento")
    print(json.dumps(res, indent=1, ensure_ascii=False), flush=True)
    json.dump(res, open(os.path.join(out, "kinect.json"), "w"), indent=1, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(ROOT, "tests", "vm.py"), "stop", NAME])


if __name__ == "__main__":
    main()
