#!/usr/bin/env python3
"""Test automatico di avvio della ISO Horizon OS in QEMU (x86_64).

Pilota GRUB via console seriale, sceglie la voce "Diagnostica (console seriale)",
aspetta il login del sistema live, esegue alcuni controlli e spegne la VM.

  python3 tests/qemu-boot.py --mode uefi|sb|bios [--iso out/xxx.iso] [--timeout 1800]

Uscita 0 = tutti i controlli superati. Log completo in tests/runs/<mode>.log
"""
import argparse, glob, os, re, shutil, socket, subprocess, sys, time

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


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def qemu_cmd(mode, iso, port, vars_path):
    cmd = ["qemu-system-x86_64", "-m", "4096", "-smp", "4", "-cpu", "max",
           "-accel", "tcg,thread=multi,tb-size=1024",
           "-display", "none", "-monitor", "none", "-nic", "user,model=virtio-net-pci",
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
    a = ap.parse_args()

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
    cmd = qemu_cmd(a.mode, iso, port, vars_path)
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
        time.sleep(0.5)
        ser.send("\x0e\x0e", delay=0.5)  # Ctrl-N due volte -> "Diagnostica (console seriale)"
        time.sleep(0.5)
        ser.send("\r")
        ser.mark()

        ser.expect(r"Linux version", 300)
        print(f"[test] kernel avviato ({el()})")
        ser.expect(r"login:", a.timeout)
        print(f"[test] prompt di login ({el()})")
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
        ser.send("sudo poweroff\r")
        try:
            vm.wait(120)
        except subprocess.TimeoutExpired:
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
    ok = (results.get("kernel_boot") and results.get("snap_absent")
          and results.get("no_try_entry")
          and (a.mode != "sb" or results.get("secure_boot_state") == "enabled"))
    print("ESITO:", "OK" if ok else "FALLITO")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
