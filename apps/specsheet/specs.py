"""Specsheet — raccolta delle specifiche del dispositivo (senza privilegi di root)."""
import glob
import json
import os
import platform
import re
import socket

from horizon_common import human_bytes, neo_profile, read, run


def _lscpu():
    try:
        data = json.loads(run(["lscpu", "-J"]) or "{}")
        return {e["field"].rstrip(":"): e["data"] for e in data.get("lscpu", [])}
    except ValueError:
        return {}


def system():
    d = "/sys/class/dmi/id"
    vendor, product = read(f"{d}/sys_vendor"), read(f"{d}/product_name")
    rows = [
        ["Produttore", vendor or "—"],
        ["Modello", product or "—"],
        ["Scheda madre", " ".join(x for x in (read(f"{d}/board_vendor"), read(f"{d}/board_name")) if x) or "—"],
        ["BIOS/UEFI", " ".join(x for x in (read(f"{d}/bios_version"), read(f"{d}/bios_date")) if x) or "—"],
        ["Firmware", "UEFI" if os.path.isdir("/sys/firmware/efi") else "BIOS legacy"],
    ]
    sb = run(["mokutil", "--sb-state"]).strip()
    if sb:
        rows.append(["Secure Boot", "attivo" if "enabled" in sb else "disattivo"])
    neo = neo_profile()
    if neo:
        rows.insert(0, ["Profilo Neo", neo.get("label", neo["profile"])])
    return {"title": "Sistema", "icon": "computer", "rows": rows}


def cpu():
    l = _lscpu()
    model = l.get("Model name", platform.processor() or "—")
    threads = int(l.get("CPU(s)", os.cpu_count() or 0) or 0)
    tpc = int(l.get("Thread(s) per core", 1) or 1)
    cores = int(l.get("Core(s) per socket", threads // max(tpc, 1)) or 0) * int(l.get("Socket(s)", 1) or 1)
    maxmhz = l.get("CPU max MHz")
    rows = [["Modello", model], ["Core / thread", f"{cores} / {threads}"]]
    if maxmhz:
        rows.append(["Frequenza massima", f"{float(maxmhz) / 1000:.2f} GHz"])
    cache = [f"{k.split()[0]} {l[k].split(' (')[0]}" for k in ("L2 cache", "L3 cache") if k in l]
    if cache:
        rows.append(["Cache", ", ".join(cache)])
    gov = read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    epp = read("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference")
    if gov:
        rows.append(["Governor", gov + (f" (EPP: {epp})" if epp else "")])
    flags = l.get("Flags", "")
    level = "x86-64-v4" if "avx512f" in flags else "x86-64-v3" if "avx2" in flags else "x86-64-v2" if "sse4_2" in flags else "x86-64"
    rows.append(["Architettura", f"{l.get('Architecture', platform.machine())} ({level})"])
    return {"title": "Processore", "icon": "cpu", "rows": rows, "headline": model}


def memory():
    mem = {}
    for line in read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        mem[k] = int(v.split()[0]) * 1024 if v.strip() else 0
    total = mem.get("MemTotal", 0)
    rows = [["Totale", human_bytes(total)],
            ["In uso", f"{human_bytes(total - mem.get('MemAvailable', 0))} ({(total - mem.get('MemAvailable', 0)) * 100 // max(total, 1)}%)"]]
    zram = read("/sys/block/zram0/disksize")
    if zram and zram != "0":
        rows.append(["Swap compresso (zram)", human_bytes(int(zram))])
    return {"title": "Memoria", "icon": "memory", "rows": rows, "headline": human_bytes(total)}


def gpus():
    out = []
    lines = [l for l in run(["lspci", "-nnk"]).splitlines()]
    for i, line in enumerate(lines):
        if not re.search(r"VGA compatible|3D controller|Display controller", line):
            continue
        name = re.sub(r"^\S+ [^:]+: ", "", line)
        name = re.sub(r" \(rev [0-9a-f]+\)$", "", name)
        driver = ""
        for nxt in lines[i + 1:i + 4]:
            if "Kernel driver in use:" in nxt:
                driver = nxt.split(":", 1)[1].strip()
        out.append((name, driver))
    rows = []
    for n, (name, driver) in enumerate(out, 1):
        label = "GPU" if len(out) == 1 else f"GPU {n}"
        clean = re.sub(r" \[[0-9a-f]{4}:[0-9a-f]{4}\]$", "", name)
        if clean.startswith("Device"):
            ids = re.search(r"\[[0-9a-f]{4}:[0-9a-f]{4}\]", name)
            clean = "GPU sconosciuta " + (ids.group(0) if ids else "")
        rows.append([label, clean])
        rows.append(["Driver", driver or "nessuno"])
    vk = run(["vulkaninfo", "--summary"], timeout=15)
    devs = re.findall(r"deviceName\s*=\s*(.+)", vk)
    infos = re.findall(r"driverInfo\s*=\s*(.+)", vk)
    for name, info in zip(devs, infos):
        if "llvmpipe" in name.lower() and len(devs) > 1:
            continue
        rows.append(["Vulkan", f"{name.strip()} — {info.strip()}"])
    head = rows[0][1] if rows else "—"
    return {"title": "Grafica", "icon": "gpu", "rows": rows or [["GPU", "non rilevata"]], "headline": head}


def storage():
    rows = []
    try:
        data = json.loads(run(["lsblk", "-J", "-d", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE"]) or "{}")
    except ValueError:
        data = {}
    for d in data.get("blockdevices", []):
        if d.get("type") != "disk" or d["name"].startswith(("loop", "zram", "sr")):
            continue
        tran = (d.get("tran") or "").upper()
        kind = "NVMe" if d["name"].startswith("nvme") else ("HDD" if d.get("rota") else "SSD")
        if tran and tran not in ("NVME",):
            kind += f" {tran}"
        rows.append([d["name"], f"{(d.get('model') or 'Disco').strip()} — {human_bytes(d['size'])} ({kind})"])
    st = os.statvfs("/")
    rows.append(["Spazio libero /", f"{human_bytes(st.f_bavail * st.f_frsize)} di {human_bytes(st.f_blocks * st.f_frsize)}"])
    return {"title": "Archiviazione", "icon": "drive", "rows": rows}


def displays():
    rows = []
    try:
        data = json.loads(run(["kscreen-doctor", "-j"], timeout=10) or "{}")
        for o in data.get("outputs", []):
            if not o.get("enabled"):
                continue
            mode = next((m for m in o.get("modes", []) if m.get("id") == o.get("currentModeId")), {})
            size = mode.get("size", {})
            rows.append([o.get("name", "Schermo"),
                         f"{size.get('width', '?')}×{size.get('height', '?')} @ {mode.get('refreshRate', 0):.0f} Hz"])
    except ValueError:
        pass
    if not rows:
        for status in glob.glob("/sys/class/drm/card*-*/status"):
            if read(status) == "connected":
                name = status.split("/")[-2].split("-", 1)[1]
                modes = read(os.path.join(os.path.dirname(status), "modes")).splitlines()
                rows.append([name, modes[0] if modes else "connesso"])
    return {"title": "Schermo", "icon": "display", "rows": rows or [["Schermo", "non rilevato"]]}


def network():
    rows = []
    for dev in sorted(os.listdir("/sys/class/net")):
        if dev == "lo":
            continue
        base = f"/sys/class/net/{dev}"
        kind = "Wi-Fi" if os.path.isdir(f"{base}/wireless") else "Ethernet"
        state = read(f"{base}/operstate")
        speed = read(f"{base}/speed")
        extra = f", {speed} Mbit/s" if kind == "Ethernet" and speed and not speed.startswith("-") else ""
        rows.append([dev, f"{kind} — {'connesso' if state == 'up' else 'non connesso'}{extra}"])
    return {"title": "Rete", "icon": "network", "rows": rows or [["Rete", "nessuna interfaccia"]]}


def audio():
    rows = []
    for line in read("/proc/asound/cards").splitlines():
        m = re.match(r"\s*(\d+) \[[^\]]+\]: (.+)", line)
        if m:
            rows.append([f"Scheda {m.group(1)}", m.group(2).split(" - ", 1)[-1].strip()])
    return {"title": "Audio", "icon": "audio", "rows": rows or [["Audio", "nessuna scheda"]]}


def software():
    osr = dict(l.split("=", 1) for l in read("/etc/os-release").splitlines() if "=" in l)
    plasma = run(["plasmashell", "--version"]).strip().replace("plasmashell ", "")
    up = float(read("/proc/uptime", "0").split()[0])
    rows = [["Sistema", osr.get("PRETTY_NAME", "—").strip('"')],
            ["Kernel", platform.release()],
            ["Desktop", f"KDE Plasma {plasma}" if plasma else "—"],
            ["Nome computer", socket.gethostname()],
            ["Acceso da", f"{int(up // 3600)} h {int(up % 3600 // 60)} min"]]
    itype = read("/etc/horizon/install-type")
    if itype:
        rows.append(["Installazione", {"essential": "Essential", "typical": "Tipica", "max": "MAX"}.get(itype, itype)])
    return {"title": "Software", "icon": "os", "rows": rows}


def collect():
    sections = [system(), cpu(), memory(), gpus(), storage(), displays(), network(), audio(), software()]
    d = "/sys/class/dmi/id"
    name = " ".join(x for x in (read(f"{d}/sys_vendor"), read(f"{d}/product_name")) if x and "o be filled" not in x)
    neo = neo_profile()
    return {
        "device": neo["label"] if neo else (name or socket.gethostname()),
        "neo": bool(neo),
        "summary": [s.get("headline", "") for s in sections if s.get("headline")],
        "sections": sections,
    }


def as_text(data):
    out = [f"Specsheet — {data['device']}", ""]
    for s in data["sections"]:
        out.append(f"[{s['title']}]")
        out += [f"  {k}: {v}" for k, v in s["rows"]]
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    print(as_text(collect()))
