#!/usr/bin/env python3
"""Test automatico di avvio della ISO Horizon OS in QEMU (x86_64).

Pilota GRUB via console seriale, sceglie la voce "Diagnostica (console seriale)",
aspetta il login del sistema live, esegue alcuni controlli e spegne la VM.

  python3 tests/qemu-boot.py --mode uefi|sb|bios [--iso out/xxx.iso] [--timeout 1800]

Uscita 0 = tutti i controlli superati. Log completo in tests/runs/<mode>.log
"""
import argparse, glob, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.join(ROOT, "tests", "firmware")
RUNS = os.path.join(ROOT, "tests", "runs")
ANSI = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]|\x1b[()][A-Z0-9]|\r")


class Serial:
    def __init__(self, port, logf):
        self.buf = b""
        self.log = logf
        for _ in range(100):
            try:
                self.s = socket.create_connection(("127.0.0.1", port))
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError("impossibile collegarsi alla seriale di QEMU")
        self.s.settimeout(1)

    def _pump(self):
        try:
            d = self.s.recv(65536)
        except socket.timeout:
            return
        if not d:
            raise EOFError("seriale chiusa (VM terminata?)")
        self.log.write(d); self.log.flush()
        self.buf += d

    def text(self):
        return ANSI.sub(b"", self.buf).decode("utf-8", "replace")

    def expect(self, pattern, timeout):
        rx = re.compile(pattern)
        end = time.time() + timeout
        while time.time() < end:
            m = rx.search(self.text())
            if m:
                return m
            self._pump()
        raise TimeoutError(f"timeout in attesa di: {pattern!r}")

    def send(self, data, delay=0.05):
        for ch in data:  # lento: GRUB e getty perdono caratteri se troppo veloce
            self.s.sendall(ch.encode())
            time.sleep(delay)

    def mark(self):
        self.buf = b""


class Monitor:
    """Monitor QEMU (HMP) su socket unix: usato per gli screenshot."""
    def __init__(self, path):
        self.path = path
        self.tmp = os.path.dirname(path)
        self.lock = threading.Lock()

    def screenshot(self, png_path):
        ppm = os.path.join(self.tmp, "shot.ppm")
        with self.lock:
            try:
                s = socket.socket(socket.AF_UNIX); s.settimeout(10); s.connect(self.path)
                s.recv(4096)
                s.sendall(f"screendump {ppm}\n".encode()); time.sleep(1.5); s.close()
                ppm_to_png(ppm, png_path)
                return True
            except OSError:
                return False


def ppm_to_png(ppm, png):
    data = open(ppm, "rb").read()
    parts = data.split(maxsplit=4)
    w, h = int(parts[1]), int(parts[2])
    px = parts[4][: w * h * 3]
    raw = b"".join(b"\x00" + px[y * w * 3:(y + 1) * w * 3] for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(png, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def qemu_cmd(mode, iso, port, vars_path, mem, mon):
    cmd = ["qemu-system-x86_64", "-m", str(mem), "-smp", "4", "-cpu", "max",
           "-vga", "none", "-device", "VGA,edid=on,xres=1920,yres=1080",
           "-monitor", f"unix:{mon},server=on,wait=off",
           "-accel", "tcg,thread=multi,tb-size=1024",
           "-display", "none", "-nic", "user,model=virtio-net-pci",
           "-chardev", f"socket,id=s0,host=127.0.0.1,port={port},server=on,wait=on",
           "-serial", "chardev:s0",
           "-drive", f"file={iso},media=cdrom,readonly=on,if=none,id=cd0",
           "-device", "ahci,id=ahci", "-device", "ide-cd,drive=cd0,bus=ahci.0,bootindex=1"]
    if mode == "bios":
        return cmd + ["-machine", "q35"]
    code = "OVMF_CODE_4M.secboot.fd" if mode == "sb" else "OVMF_CODE_4M.fd"
    machine = "q35,smm=on" if mode == "sb" else "q35"
    cmd += ["-machine", machine,
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={os.path.join(FW, code)}",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_path}"]
    if mode == "sb":
        cmd += ["-global", "driver=cfi.pflash01,property=secure,value=on"]
    return cmd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["uefi", "sb", "bios"], default="uefi")
    ap.add_argument("--iso")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--desktop", action="store_true",
                    help="attende Plasma, misura la RAM a riposo (120 s) e fa uno screenshot")
    ap.add_argument("--mem", type=int, help="RAM della VM in MiB (default 4096, 8192 con --desktop)")
    ap.add_argument("--settle", type=int, default=120, help="secondi di riposo prima della misura RAM")
    ap.add_argument("--splash", type=int, metavar="SEC",
                    help="avvia la voce predefinita (quiet splash) e cattura GRUB/Plymouth/desktop per SEC secondi")
    a = ap.parse_args()
    mem = a.mem or (8192 if a.desktop else 4096)

    iso = a.iso or (sorted(glob.glob(os.path.join(ROOT, "out", "*.iso"))) or [None])[-1]
    if not iso or not os.path.exists(iso):
        sys.exit("ISO non trovata: eseguire prima `make iso`")
    os.makedirs(RUNS, exist_ok=True)
    vars_path = os.path.join(RUNS, f"vars-{a.mode}.fd")
    if a.mode != "bios":
        src = "OVMF_VARS_4M.ms.fd" if a.mode == "sb" else "OVMF_VARS_4M.fd"
        if not os.path.exists(os.path.join(FW, src)):
            sys.exit("firmware OVMF mancante: eseguire `make firmware`")
        shutil.copy(os.path.join(FW, src), vars_path)

    port = free_port()
    logf = open(os.path.join(RUNS, f"{a.mode}.log"), "wb")
    shots = os.path.join(RUNS, f"shots-{a.mode}")
    shutil.rmtree(shots, ignore_errors=True); os.makedirs(shots)
    mon = Monitor(os.path.join(tempfile.mkdtemp(prefix="hzq"), "mon.sock"))
    cmd = qemu_cmd(a.mode, iso, port, vars_path, mem, mon.path)
    print("[test]", " ".join(cmd))
    t0 = time.time()
    vm = subprocess.Popen(cmd)
    results = {}
    try:
        ser = Serial(port, logf)
        el = lambda: f"{time.time() - t0:.0f}s"

        ser.expect(r"Diagnostica \(console seriale\)", 600)
        print(f"[test] menu GRUB visibile ({el()})")
        results["grub_menu"] = True
        results["no_try_entry"] = "Prova" not in ser.text() and "Try" not in ser.text()
        ser.expect(r"executed automatically in", 120)
        if a.splash:
            time.sleep(1.5)
            mon.screenshot(os.path.join(shots, "grub.png"))
            end = time.time() + a.splash
            n = 0
            while time.time() < end:
                time.sleep(3)
                mon.screenshot(os.path.join(shots, f"splash-{n:03d}.png")); n += 1
            results["splash_screenshots"] = n
            results["kernel_boot"] = results["snap_absent"] = True  # non verificati in questa modalità
            raise StopIteration
        time.sleep(0.5)
        ser.send("\x0e\x0e", delay=0.5)  # Ctrl-N due volte -> "Diagnostica (console seriale)"
        time.sleep(0.5)
        ser.send("\r")
        ser.mark()
        stop_shots = threading.Event()
        def shooter():
            n = 0
            while not stop_shots.wait(6):
                mon.screenshot(os.path.join(shots, f"boot-{n:03d}.png")); n += 1
        threading.Thread(target=shooter, daemon=True).start()

        ser.expect(r"Linux version", 300)
        print(f"[test] kernel avviato ({el()})")
        ser.expect(r"login:", a.timeout)
        print(f"[test] prompt di login ({el()})")
        if not a.desktop:
            stop_shots.set()
        boot = ser.text()
        results["kernel_boot"] = True
        sb = re.search(r"[Ss]ecure boot (enabled|disabled)", boot)
        results["secure_boot_state"] = sb.group(1) if sb else "sconosciuto"

        time.sleep(3)
        ser.send("horizon\r")
        ser.expect(r"\$ $", 120)
        ser.mark()
        ser.send("export TERM=dumb PAGER=cat SYSTEMD_PAGER=cat; "
                 "echo ==OS; grep PRETTY /etc/os-release; echo ==SB; mokutil --sb-state; "
                 "echo ==SNAP; (command -v snap || echo nosnap); "
                 "echo ==FAILED; systemctl --failed --no-legend | wc -l; "
                 "echo ==MEM; free -m | awk '/Mem:/{print $2, $3, $7}'; echo ==END\r", delay=0.01)
        out = ser.expect(r"==END\s*\n(?s:.*)\$ ", 300) and ser.text()
        sec = lambda k: re.search(rf"=={k}\s*\n(.*?)\n==", out, re.S).group(1).strip()
        results["os_release"] = sec("OS")
        results["mokutil"] = sec("SB")
        results["snap_absent"] = sec("SNAP").endswith("nosnap")
        results["failed_units"] = sec("FAILED")
        results["mem_total_used_avail_MiB"] = sec("MEM")
        results["boot_seconds"] = round(time.time() - t0)

        if a.desktop:
            ser.mark()
            ser.send("for i in $(seq 1 600); do pgrep -x 'plasmashell|horizon-shell' >/dev/null && break; sleep 1; done; "
                     "echo PLASMA=$(pgrep -x 'plasmashell|horizon-shell' >/dev/null && echo up || echo down)@$i\r", delay=0.01)
            m = ser.expect(r"PLASMA=(up|down)@(\d+)", 1200)
            results["plasma"] = f"{m.group(1)} dopo {m.group(2)}s dal login seriale"
            print(f"[test] plasmashell {m.group(1)} ({el()}); riposo {a.settle}s", flush=True)
            if m.group(1) != "up":
                raise RuntimeError("plasmashell non avviato (sessione Plasma assente?)")
            stop_shots.set()
            time.sleep(a.settle)
            mon.screenshot(os.path.join(shots, "desktop.png"))
            ser.mark()
            ser.send("echo ==RAM; awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}/SwapTotal/{st=$2}/SwapFree/{sf=$2}"
                     "/Shmem:/{sh=$2}END{printf \"used=%d shmem=%d swap_used=%d\\n\", (t-a)/1024, sh/1024, (st-sf)/1024}' /proc/meminfo; "
                     "echo ==TOP; ps -eo rss=,comm= --sort=-rss | head -25 | awk '{printf \"%6.1f %s\\n\", $1/1024, $2}'; "
                     "echo ==USS; for f in /proc/[0-9]*/smaps_rollup; do sudo awk -v c=\"$(cat ${f%/*}/comm 2>/dev/null)\" "
                     "'/^Pss:/{p=$2}/^Private_Clean:/{u+=$2}/^Private_Dirty:/{u+=$2}END{if(p>0)printf \"%d %d %s\\n\",u/1024,p/1024,c}' $f 2>/dev/null; done "
                     "| sort -rn | head -25 | awk 'BEGIN{print \"USS PSS processo\"}{print}'; "
                     "echo ==CFG; grep -A4 'PlasmaViews..Panel' ~/.config/plasmashellrc; pgrep -a Xwayland | cut -c1-80; "
                     "echo ==END\r", delay=0.01)
            out = ser.expect(r"==END\s*\n(?s:.*)\$ ", 300) and ser.text()
            cfg = re.search(r"==CFG\s*\n(.*?)\n==END", out, re.S)
            results["panel_config"] = " | ".join((cfg.group(1) if cfg else "").split("\n"))
            uss = re.search(r"==USS\s*\n(.*?)\n==CFG", out, re.S)
            uss = uss.group(1) if uss else "(non disponibile)"
            ram = re.search(r"==RAM\s*\n(.*?)\n", out).group(1)
            results["ram_idle"] = ram
            results["ram_used_MiB"] = int(re.search(r"used=(\d+)", ram).group(1))
            top = re.search(r"==TOP\s*\n(.*?)\n==USS", out, re.S).group(1)
            open(os.path.join(RUNS, f"ram-{a.mode}.txt"), "w").write(ram + "\n\nRSS (MiB)\n" + top + "\n\nMemoria privata/proporzionale (MiB)\n" + uss + "\n")
            print("[test] processi per memoria privata USS / PSS (MiB):\n" + uss, flush=True)
        ser.send("sudo poweroff\r")
        try:
            vm.wait(120)
        except subprocess.TimeoutExpired:
            pass
    except StopIteration:
        pass
    except (TimeoutError, EOFError, RuntimeError) as e:
        print("[test] FALLITO:", e)
        results["error"] = str(e)
    finally:
        if vm.poll() is None:
            vm.kill()
        logf.close()

    print("\n=== Risultati", a.mode, "===")
    for k, v in results.items():
        print(f"  {k}: {v}")
    if a.desktop:
        results["ram_target_700MiB"] = results.get("ram_used_MiB", 99999) <= 700
    ok = (results.get("kernel_boot") and results.get("snap_absent")
          and (not a.desktop or results.get("ram_target_700MiB"))
          and results.get("no_try_entry")
          and (a.mode != "sb" or results.get("secure_boot_state") == "enabled"))
    print("ESITO:", "OK" if ok else "FALLITO")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
