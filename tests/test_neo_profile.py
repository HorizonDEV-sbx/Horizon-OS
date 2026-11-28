#!/usr/bin/env python3
"""Test del rilevamento e dell'applicazione dei profili Neo su sistemi simulati (radice finta).
  python3 tests/test_neo_profile.py
"""
import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["HORIZON_NEO_PROFILES"] = os.path.join(ROOT, "neo", "profiles")
loader = importlib.machinery.SourceFileLoader("neo_profile", os.path.join(ROOT, "neo", "neo-profile"))
spec = importlib.util.spec_from_loader("neo_profile", loader)
neo = importlib.util.module_from_spec(spec)
loader.exec_module(neo)

IGPU = "00:02.0 VGA compatible controller [0300]: Intel Corporation Raptor Lake-S UHD Graphics [8086:a780] (rev 04)"
RTX = "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation GB205 [GeForce RTX 5070] [10de:2f04] (rev a1)"


def fake(cpu, ram_gb, disk, rotational="0", gpus=(IGPU,), dmi=("", "", ""), cores=4):
    d = tempfile.mkdtemp(prefix="neo")
    def w(path, text):
        full = os.path.join(d, path.lstrip("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)
    w("/proc/cpuinfo", f"processor\t: 0\nmodel name\t: {cpu}\n")
    w("/proc/meminfo", f"MemTotal:       {int(ram_gb * 1024 * 1024)} kB\n")
    w("/root-disk.txt", disk)
    w(f"/sys/block/{disk}/queue/rotational", rotational)
    w("/lspci.txt", "\n".join(gpus))
    for k, v in zip(("sys_vendor", "product_name", "board_name"), dmi):
        w(f"/sys/class/dmi/id/{k}", v)
    for c in range(cores):
        w(f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_governor", "powersave")
        w(f"/sys/devices/system/cpu/cpu{c}/cpufreq/energy_performance_preference", "balance_power")
    for k in ("vm/vfs_cache_pressure", "vm/dirty_background_ratio", "vm/dirty_ratio"):
        w(f"/proc/sys/{k}", "100")
    return d


def detect(root):
    s = neo.Sys(root)
    return neo.detect(s, neo.load_profiles())


class T(unittest.TestCase):
    def test_starter(self):
        p, why, _ = detect(fake("13th Gen Intel(R) Core(TM) i3-14100", 15.5, "sda", "0"))
        self.assertEqual(p["id"], "neo-starter", why)

    def test_basic(self):
        p, _, _ = detect(fake("Intel(R) Core(TM) i5-14400F", 15.6, "nvme0n1"))
        self.assertEqual(p["id"], "neo-basic")

    def test_pro(self):
        p, _, _ = detect(fake("Intel(R) Core(TM) i7-14700K", 15.6, "nvme0n1", gpus=(IGPU, RTX)))
        self.assertEqual(p["id"], "neo-pro")

    def test_i5_with_sata_is_not_neo(self):
        p, _, _ = detect(fake("Intel(R) Core(TM) i5-14400", 15.6, "sda"))
        self.assertEqual(p["id"], "generic")

    def test_old_cpu_generic(self):
        p, _, _ = detect(fake("Intel(R) Core(TM) i3-5005U CPU @ 2.00GHz", 7.7, "sda"))
        self.assertEqual(p["id"], "generic")

    def test_ryzen_generic(self):
        p, _, _ = detect(fake("AMD Ryzen 5 3600 6-Core Processor", 15.6, "nvme0n1"))
        self.assertEqual(p["id"], "generic")

    def test_32gb_not_neo(self):
        p, _, _ = detect(fake("Intel(R) Core(TM) i5-14400", 31.3, "nvme0n1"))
        self.assertEqual(p["id"], "generic")

    def test_dmi_overrides_heuristic(self):
        p, why, _ = detect(fake("Intel(R) Core(TM) i5-14400", 31.3, "nvme0n1", dmi=("Horizon", "Neo Pro", "")))
        self.assertEqual(p["id"], "neo-pro")
        self.assertIn("DMI", why)

    def test_apply_pro(self):
        root = fake("Intel(R) Core(TM) i7-14700", 15.6, "nvme0n1", gpus=(IGPU, RTX))
        s = neo.Sys(root)
        p, why, f = neo.detect(s, neo.load_profiles())
        st = neo.apply(s, p, why, f)
        self.assertEqual(s.read("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"), "performance")
        self.assertEqual(s.read("/proc/sys/vm/dirty_ratio"), "10")
        self.assertIn("NVreg_PreserveVideoMemoryAllocations=1", s.read("/etc/modprobe.d/horizon-neo.conf"))
        self.assertIn("nvidia-drm.modeset=1", s.read("/etc/default/grub.d/60-horizon-neo.cfg"))
        self.assertTrue(os.path.exists(os.path.join(root, "run/horizon/neo-pc")))
        self.assertTrue(st["reboot_required"])
        state = json.loads(s.read("/run/horizon/neo-profile.json"))
        self.assertEqual(state["label"], "Neo Pro")
        # seconda applicazione: niente da cambiare, niente riavvio richiesto
        self.assertFalse(neo.apply(s, p, why, f)["reboot_required"])

    def test_apply_generic_leaves_system_alone(self):
        root = fake("AMD Ryzen 7 3700X 8-Core Processor", 15.6, "nvme0n1")
        s = neo.Sys(root)
        p, why, f = neo.detect(s, neo.load_profiles())
        neo.apply(s, p, why, f)
        self.assertEqual(s.read("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference"), "balance_power")
        self.assertFalse(os.path.exists(os.path.join(root, "run/horizon/neo-pc")))
        self.assertEqual(s.read("/etc/modprobe.d/horizon-neo.conf", None), None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
