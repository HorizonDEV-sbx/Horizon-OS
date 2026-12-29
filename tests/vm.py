#!/usr/bin/env python3
"""Pilota una VM QEMU di test di Horizon OS (avviata in background).

  vm.py start NAME --iso out/x.iso [--disk 40G] [--mode uefi|sb|bios] [--autotest] [--diag] [--boot disk]
  vm.py shot  NAME out.png          screenshot
  vm.py click NAME X Y [--double]   clic (coordinate dello schermo 1920x1080)
  vm.py type  NAME "testo"          digita testo (tastiera US)
  vm.py key   NAME ret|tab|esc|...  tasto o combinazione (es. ctrl-alt-f2, shift-tab)
  vm.py sh    NAME "comando"        esegue un comando sulla console seriale (dopo login) e stampa l'output
  vm.py login NAME USER [PASSWORD]  login sulla console seriale
  vm.py wait  NAME REGEX [--timeout S]  attende un testo sulla seriale
  vm.py stop  NAME

Il sistema da testare deve avere la console seriale attiva (voce GRUB "Diagnostica",
o sistema installato in modalità autotest).
"""
import argparse, json, os, re, shutil, socket, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.join(ROOT, "tests", "firmware")
RUNS = os.path.join(ROOT, "tests", "runs")
W, H = 1920, 1080
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()][A-Z0-9]|\r")


def state_path(name):
    return os.path.join(RUNS, f"vm-{name}.json")


def load(name):
    with open(state_path(name)) as f:
        return json.load(f)


# ---------------------------------------------------------------- QMP
class QMP:
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(60)
        self.s.connect(path)
        self.f = self.s.makefile("rwb")
        self._read()
        self.cmd("qmp_capabilities")

    def _read(self):
        while True:
            line = self.f.readline()
            if not line:
                raise EOFError("QMP chiuso")
            msg = json.loads(line)
            if "event" not in msg:
                return msg

    def cmd(self, name, **args):
        self.f.write(json.dumps({"execute": name, "arguments": args}).encode() + b"\n")
        self.f.flush()
        r = self._read()
        if "error" in r:
            raise RuntimeError(r["error"])
        return r.get("return")


def qmp(name):
    return QMP(load(name)["qmp"])


KEYMAP = {" ": "spc", "\n": "ret", "\t": "tab", "-": "minus", "=": "equal", ".": "dot", ",": "comma",
          "/": "slash", ";": "semicolon", "'": "apostrophe", "[": "bracket_left", "]": "bracket_right",
          "\\": "backslash", "`": "grave_accent"}
SHIFTED = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9",
           ")": "0", "_": "minus", "+": "equal", ":": "semicolon", '"': "apostrophe", "<": "comma",
           ">": "dot", "?": "slash", "{": "bracket_left", "}": "bracket_right", "|": "backslash", "~": "grave_accent"}


def send_keys(q, keys):
    # Pressione e rilascio come eventi separati e ravvicinati: con send-key + hold-time,
    # in emulazione (TCG) il compositor può vedere il tasto "tenuto" e attivare l'autorepeat.
    ev = lambda k, d: {"type": "key", "data": {"down": d, "key": {"type": "qcode", "data": k}}}
    q.cmd("input-send-event", events=[ev(k, True) for k in keys])
    q.cmd("input-send-event", events=[ev(k, False) for k in reversed(keys)])
    time.sleep(0.25)


# Layout italiano (sistema installato): tasti diversi dal layout US per alcuni simboli
IT_KEYS = {"-": ["slash"], "_": ["shift", "slash"], "'": ["minus"], "/": ["shift", "7"], ".": ["dot"], ",": ["comma"]}


def type_text(q, text, layout=None):
    layout = layout or os.environ.get("HZ_KEYMAP", "us")
    for ch in text:
        if layout == "it" and ch in IT_KEYS:
            send_keys(q, IT_KEYS[ch]); continue
        if ch.isalpha() and ch.isupper():
            send_keys(q, ["shift", ch.lower()])
        elif ch.isalnum():
            send_keys(q, [ch])
        elif ch in KEYMAP:
            send_keys(q, [KEYMAP[ch]])
        elif ch in SHIFTED:
            send_keys(q, ["shift", SHIFTED[ch]])
        else:
            raise ValueError(f"carattere non supportato: {ch!r}")


def click(q, x, y, double=False):
    ax = int(x * 32767 / (W - 1)); ay = int(y * 32767 / (H - 1))
    q.cmd("input-send-event", events=[{"type": "abs", "data": {"axis": "x", "value": ax}},
                                      {"type": "abs", "data": {"axis": "y", "value": ay}}])
    time.sleep(0.15)
    for _ in range(2 if double else 1):
        q.cmd("input-send-event", events=[{"type": "btn", "data": {"down": True, "button": "left"}}])
        time.sleep(0.08)
        q.cmd("input-send-event", events=[{"type": "btn", "data": {"down": False, "button": "left"}}])
        time.sleep(0.12)


def screenshot(q, out):
    # Piccolo movimento del puntatore: forza il ridisegno delle superfici QML (in VM a volte restano ferme)
    for dx in (1, 0):
        q.cmd("input-send-event", events=[{"type": "rel", "data": {"axis": "x", "value": 1 if dx else -1}}])
        time.sleep(0.3)
    time.sleep(1.5)
    tmp = os.path.join(os.path.dirname(load_state_for_q.state["qmp"]), "shot.png")
    q.cmd("screendump", filename=tmp, format="png")
    time.sleep(0.5)
    shutil.copy(tmp, out)


class load_state_for_q:  # piccolo contenitore per lo stato corrente
    state = None


# ---------------------------------------------------------------- seriale
def serial_log(st):
    try:
        with open(st["serial_log"], "rb") as f:
            return ANSI.sub("", f.read().decode("utf-8", "replace"))
    except FileNotFoundError:
        return ""


def serial_send(st, text, delay=0.02):
    s = socket.socket(socket.AF_UNIX)
    s.connect(st["serial"])
    for ch in text:
        s.sendall(ch.encode()); time.sleep(delay)
    s.close()


def wait_serial(st, pattern, timeout, start=0):
    rx = re.compile(pattern)
    end = time.time() + timeout
    while time.time() < end:
        m = rx.search(serial_log(st), start)
        if m:
            return m
        time.sleep(1)
    raise TimeoutError(f"timeout in attesa di {pattern!r}")


# ---------------------------------------------------------------- comandi
def cmd_start(a):
    os.makedirs(RUNS, exist_ok=True)
    if os.path.exists(state_path(a.name)):
        try:
            cmd_stop(a)
        except Exception:
            pass
    tmp = tempfile.mkdtemp(prefix="hz")
    st = {"name": a.name, "tmp": tmp, "qmp": f"{tmp}/qmp.sock", "serial": f"{tmp}/serial.sock",
          "serial_log": os.path.join(RUNS, f"vm-{a.name}-serial.log"), "pidfile": f"{tmp}/qemu.pid"}
    load_state_for_q.state = st
    if os.path.exists(st["serial_log"]) and not a.keep_log:
        os.remove(st["serial_log"])
    cmd = ["qemu-system-x86_64", "-m", str(a.mem), "-smp", os.environ.get("HZ_SMP", "4"), "-cpu", os.environ.get("HZ_CPU", "max"),
           "-accel", "tcg,thread=multi,tb-size=1024", "-display", "none",
           "-vga", "none", "-device", "VGA,edid=on,xres=1920,yres=1080",
           "-device", "qemu-xhci", "-device", "usb-tablet",
           "-nic", "user,model=virtio-net-pci" + "".join(f",hostfwd={f}" for f in os.environ.get("HZ_HOSTFWD", "").split() if f),
           "-qmp", f"unix:{st['qmp']},server=on,wait=off",
           "-chardev", f"socket,id=s0,path={st['serial']},server=on,wait=off,logfile={st['serial_log']},logappend=on",
           "-serial", "chardev:s0", "-pidfile", st["pidfile"], "-daemonize", "-no-reboot"]
    if a.autotest:
        cmd += ["-smbios", "type=1,product=horizon-autotest"]
    if os.environ.get("HZ_RTC"):          # es. HZ_RTC=2016-01-01: orologio della "scheda madre" sbagliato
        cmd += ["-rtc", f"base={os.environ['HZ_RTC']}"]
    disk = a.disk_file or os.path.join(RUNS, f"disk-{a.name}.qcow2")
    if a.disk:
        if not os.path.exists(disk) or a.new_disk:
            subprocess.run(["qemu-img", "create", "-f", "qcow2", disk, a.disk], check=True, stdout=subprocess.DEVNULL)
        cmd += ["-drive", f"file={disk},if=none,id=hd0,format=qcow2,cache=unsafe",
                "-device", "virtio-blk-pci,drive=hd0" + (",bootindex=1" if a.boot == "disk" else "")]
    if a.iso and a.boot != "disk":
        cmd += ["-drive", f"file={a.iso},media=cdrom,readonly=on,if=none,id=cd0",
                "-device", "ahci,id=ahci", "-device", "ide-cd,drive=cd0,bus=ahci.0,bootindex=0"]
    if os.environ.get("HZ_USB"):          # es. HZ_USB=chiavetta.img: seconda chiavetta USB (immagine raw, sola lettura)
        cmd += ["-drive", f"file={os.environ['HZ_USB']},if=none,id=usb1,format=raw,readonly=on",
                "-device", "usb-storage,drive=usb1,removable=on"]
    if a.mode == "bios":
        cmd += ["-machine", "q35"]
    else:
        code = "OVMF_CODE_4M.secboot.fd" if a.mode == "sb" else "OVMF_CODE_4M.fd"
        varsrc = "OVMF_VARS_4M.ms.fd" if a.mode == "sb" else "OVMF_VARS_4M.fd"
        vars_path = os.path.join(RUNS, f"vars-{a.name}.fd")
        if not os.path.exists(vars_path) or not a.keep_vars:
            shutil.copy(os.path.join(FW, varsrc), vars_path)
        cmd += ["-machine", "q35,smm=on" if a.mode == "sb" else "q35",
                "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={os.path.join(FW, code)}",
                "-drive", f"if=pflash,format=raw,unit=1,file={vars_path}"]
        if a.mode == "sb":
            cmd += ["-global", "driver=cfi.pflash01,property=secure,value=on"]
    with open(state_path(a.name), "w") as f:
        json.dump(st, f)
    subprocess.run(cmd, check=True)
    print(f"[vm] {a.name} avviata (pid {open(st['pidfile']).read().strip()})")
    if a.diag:
        # Menu GRUB del supporto live: due volte "giù" -> Diagnostica (console seriale)
        wait_serial(st, r"executed automatically in", 300)
        time.sleep(0.5)
        serial_send(st, "\x0e", 0.5); serial_send(st, "\x0e", 0.5); time.sleep(0.5); serial_send(st, "\r")
        print("[vm] scelta la voce Diagnostica")


def cmd_stop(a):
    st = load(a.name)
    try:
        pid = int(open(st["pidfile"]).read())
        os.kill(pid, 15)
        print(f"[vm] {a.name} fermata")
    except (FileNotFoundError, ProcessLookupError, ValueError):
        print("[vm] già ferma")


def cmd_running(a):
    st = load(a.name)
    try:
        os.kill(int(open(st["pidfile"]).read()), 0); print("running"); return 0
    except Exception:
        print("stopped"); return 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start"); p.add_argument("name"); p.add_argument("--iso")
    p.add_argument("--disk"); p.add_argument("--disk-file"); p.add_argument("--new-disk", action="store_true")
    p.add_argument("--mode", default="uefi", choices=["uefi", "sb", "bios"])
    p.add_argument("--mem", type=int, default=8192); p.add_argument("--autotest", action="store_true")
    p.add_argument("--diag", action="store_true"); p.add_argument("--boot", default="cdrom", choices=["cdrom", "disk"])
    p.add_argument("--keep-vars", action="store_true"); p.add_argument("--keep-log", action="store_true")
    for c in ("shot",):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("out")
    p = sub.add_parser("click"); p.add_argument("name"); p.add_argument("x", type=int); p.add_argument("y", type=int)
    p.add_argument("--double", action="store_true")
    p = sub.add_parser("type"); p.add_argument("name"); p.add_argument("text")
    p.add_argument("--layout", choices=["us", "it"], help="layout della tastiera del sistema (default us, o HZ_KEYMAP)")
    p = sub.add_parser("key"); p.add_argument("name"); p.add_argument("keys", nargs="+")
    p = sub.add_parser("sh"); p.add_argument("name"); p.add_argument("command"); p.add_argument("--timeout", type=int, default=600)
    p = sub.add_parser("login"); p.add_argument("name"); p.add_argument("user"); p.add_argument("password", nargs="?", default="")
    p = sub.add_parser("wait"); p.add_argument("name"); p.add_argument("pattern"); p.add_argument("--timeout", type=int, default=1800)
    p = sub.add_parser("stop"); p.add_argument("name")
    p = sub.add_parser("running"); p.add_argument("name")
    a = ap.parse_args()

    if a.cmd == "start":
        return cmd_start(a)
    if a.cmd == "stop":
        return cmd_stop(a)
    if a.cmd == "running":
        return cmd_running(a)
    st = load(a.name); load_state_for_q.state = st
    if a.cmd == "shot":
        screenshot(qmp(a.name), a.out); print(a.out)
    elif a.cmd == "click":
        click(qmp(a.name), a.x, a.y, a.double)
    elif a.cmd == "type":
        type_text(qmp(a.name), a.text, a.layout)
    elif a.cmd == "key":
        q = qmp(a.name)
        for k in a.keys:
            send_keys(q, k.split("-"))
    elif a.cmd == "wait":
        m = wait_serial(st, a.pattern, a.timeout); print(m.group(0))
    elif a.cmd == "login":
        n = len(serial_log(st))
        serial_send(st, "\r"); wait_serial(st, r"login: *$", 120, max(0, n - 200))
        serial_send(st, a.user + "\r"); time.sleep(2)
        if "assword" in serial_log(st)[-200:]:
            serial_send(st, a.password + "\r")
        wait_serial(st, r"\$ *$", 120, n); print("[vm] login ok")
    elif a.cmd == "sh":
        tag = f"HZ{int(time.time() * 1000) % 10**8}"
        n = len(serial_log(st))
        serial_send(st, f"echo {tag}B; {a.command}; echo {tag}E\r", 0.005)
        m = wait_serial(st, rf"(?s)\n{tag}B\n(.*?){tag}E", a.timeout, n)
        print(m.group(1))


if __name__ == "__main__":
    sys.exit(main())
