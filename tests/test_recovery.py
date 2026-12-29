#!/usr/bin/env python3
"""Test di "Disinstalla Horizon OS" e del motore di Horizon Recovery (decisioni, menu di avvio, firme). Nessun disco viene toccato."""
import importlib.util
import os
import random
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R = load("rec", "recovery/app/engine.py")
U = load("uni", "apps/uninstall/engine.py")
G, M = R.GIB, R.MIB


def disk(size=500, table="gpt", parts=None):
    parts = parts or [("vfat", 1 * M, 512 * M, R.GPT["esp"], "EFI"), ("ext4", 513 * M, size * G - 514 * M, R.GPT["linux"], "horizon")]
    return {"path": "/dev/sda", "size": size * G, "sector": 512, "table": table,
            "parts": [{"path": f"/dev/sda{i+1}", "n": i + 1, "start": s, "size": z, "fs": f, "label": "", "partlabel": pl, "type": t, "uuid": "", "partuuid": "", "mounted": False}
                      for i, (f, s, z, t, pl) in enumerate(parts)]}


def home(used, path="/dev/sda2"):
    return {"path": path, "used": used, "min": R.up(int(used * 1.1) + 2 * G), "recovery": True, "users": ["mario"], "menu": True}


class Decide(unittest.TestCase):
    def invariants(self, geo, h, plan, iso, kind):
        """Niente sovrapposizioni, niente fuori dal disco, i file ci stanno sempre."""
        s, n = plan["installer"]
        self.assertGreaterEqual(n, iso)
        self.assertLessEqual(s + n, geo["size"] - M)
        self.assertEqual(s % M, 0)
        self.assertEqual(n % M, 0)
        keep = []
        if plan["mode"] == "keep":
            for p in geo["parts"]:
                size = p["size"]
                if plan["shrink"] and plan["shrink"]["path"] == p["path"]:
                    size = plan["shrink"]["to"]
                    self.assertGreaterEqual(size, h["min"])
                    self.assertLess(size, p["size"])
                    self.assertEqual(size % M, 0)
                if not R.is_ours(p):
                    keep.append((p["start"], p["start"] + size))
        for a, b in keep:
            self.assertTrue(b <= s or a >= s + n, "l'installer si sovrappone a una partizione")
            fs, fn = plan["free"]
            self.assertTrue(fn == 0 or b <= fs or a >= fs + fn, "lo spazio libero si sovrappone a una partizione")
        fs, fn = plan["free"]
        self.assertTrue(fn == 0 or fs + fn <= s)

    def test_piano_visibile_agli_utenti(self):
        """La scheda di Impostazioni gira come utente: deve poter vedere che la disinstallazione è pronta."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(U, "WORK", d + "/w"):
            U.work_dir()
            self.assertEqual(os.stat(d + "/w").st_mode & 0o777, 0o711)

    def test_casuali(self):
        rnd, ok = random.Random(1), 0
        for _ in range(4000):
            geo = disk(rnd.randint(30, 2000))
            if rnd.random() < .4:                       # con Windows accanto
                w = rnd.randint(5, geo["size"] // G - 20)
                geo["parts"] = disk(parts=[("vfat", M, 512 * M, R.GPT["esp"], "EFI"), ("ntfs", 513 * M, w * G, R.GPT["data"], ""),
                                           ("ext4", 513 * M + w * G, geo["size"] - w * G - 514 * M, R.GPT["linux"], "")])["parts"]
            hp = geo["parts"][-1]
            h = home(rnd.randint(1, hp["size"]), hp["path"])
            os_id, mode = rnd.choice(list(R.CATALOG)), rnd.choice(["keep", "erase"])
            iso = rnd.randint(2 * G, 9 * G)
            try:
                plan = R.decide(geo, h, os_id, mode, iso, True, rnd.choice([None, rnd.randint(1, 900) * G]))
            except R.Fail:
                continue
            ok += 1
            self.invariants(geo, h, plan, iso, R.CATALOG[os_id]["kind"])
        self.assertGreater(ok, 1500)

    def test_horizon_tiene_quasi_tutto(self):
        geo, h = disk(500), home(100 * G)
        p = R.decide(geo, h, "horizon", "keep", 2 * G, True)
        self.assertGreater(p["shrink"]["to"], 490 * G)

    def test_poco_spazio(self):
        with self.assertRaisesRegex(R.Fail, "mancano"):
            R.decide(disk(120), home(100 * G), "ubuntu", "keep", 6 * G, True)

    def test_windows_solo_uefi_e_gpt(self):
        with self.assertRaisesRegex(R.Fail, "BIOS"):
            R.decide(disk(), home(G), "windows11", "erase", 6 * G, False)
        with self.assertRaisesRegex(R.Fail, "GPT"):
            R.decide(disk(table="dos"), home(G), "windows11", "keep", 6 * G, True)

    def test_btrfs_non_si_restringe(self):
        geo = disk()
        geo["parts"][1]["fs"] = "btrfs"
        with self.assertRaisesRegex(R.Fail, "btrfs"):
            R.decide(geo, home(G), "ubuntu", "keep", 6 * G, True)

    def test_tentativo_precedente(self):
        """Le partizioni di un tentativo interrotto contano come spazio libero."""
        geo = disk(parts=[("vfat", M, 512 * M, R.GPT["esp"], "EFI"), ("ext4", 513 * M, 100 * G, R.GPT["linux"], ""),
                          ("iso9660", 490 * G, 9 * G, R.GPT["linux"], R.LABEL)])
        p = R.decide(geo, home(20 * G), "ubuntu", "keep", 6 * G, True)
        self.assertIsNone(p["shrink"])


class Boot(unittest.TestCase):
    INFO = {"uuid": "abcd-1234", "fs": "ext4", "subvol": ""}

    def test_menu(self):
        c = U.grub_cfg(self.INFO, True, "", "it")
        self.assertIn("boot=horizonrec hzrec.uuid=abcd-1234", c)
        e = R.grub_entries('Ubuntu "26.04" $(x)', "UU", ("/casper/vmlinuz", "quiet ---", "/casper/initrd"), True)
        self.assertNotIn("$(x)", e)
        a = R.inject(c, e)
        self.assertLess(a.index("Installa Ubuntu"), a.index('menuentry "Horizon Recovery"'))
        self.assertEqual(R.inject(a, e), a)             # due volte = una volta
        self.assertIn("toram", a)

    def test_senza_recovery(self):
        self.assertIn("chiavetta USB", U.grub_cfg(self.INFO, False))
        self.assertNotIn("chiavetta USB", U.grub_cfg(self.INFO, False, 'menuentry "Windows" { x }'))
        self.assertIn("hzrec.subvol=@", U.grub_cfg({**self.INFO, "fs": "btrfs", "subvol": "@"}, True))

    def test_voci_efi(self):
        u = "11111111-2222-3333-4444-555555555555"
        t = (f"BootCurrent: 0003\nBoot0000* Windows Boot Manager\tHD(1,GPT,{u},0x800,0x100000)/File(\\EFI\\Microsoft\\Boot\\bootmgfw.efi)57\n"
             f"Boot0003* Horizon OS\tHD(1,GPT,{u},0x800,0x100000)/\\EFI\\ubuntu\\shimx64.efi\n"
             f"Boot0004* UEFI OS\tHD(1,GPT,{u},0x800,0x100000)/\\EFI\\BOOT\\BOOTX64.EFI\n"
             "Boot0005* Vecchio\tHD(1,GPT,99999999-2222-3333-4444-555555555555,0x800,0x1)/\\EFI\\fedora\\shim.efi\n"
             "Boot0006* UEFI PXE\tPciRoot(0x0)/Pci(0x3,0x0)/MAC(525400,1)\n")
        mine, others = U.parse_efi(t, {u})
        self.assertEqual(mine, ["0003"])
        self.assertEqual([o["label"] for o in others], ["Windows Boot Manager"])

    def test_indirizzi_microsoft(self):
        self.assertTrue(R.ms_url("https://software.download.prss.microsoft.com/dbazure/Win11.iso?t=1"))
        for u in ("http://software.microsoft.com/a.iso", "https://microsoft.com.evil.org/a.iso", "https://evilmicrosoft.com/a", "https://a@evil.org/.microsoft.com/", ""):
            self.assertFalse(R.ms_url(u), u)


class Avvio(unittest.TestCase):
    def test_finestra_non_chiede_lo_schermo_intero(self):
        # cage/wlroots si chiude con un errore: schermo nero (Recovery 1.0.0)
        with open(os.path.join(ROOT, "recovery/app/qml/Main.qml")) as f:
            code = [x for x in f if not x.strip().startswith("//")]
        self.assertFalse([x for x in code if "FullScreen" in x])

    def test_reti_wifi_di_netplan(self):
        # NetworkManager su Ubuntu salva le reti in /etc/netplan/90-NM-*.yaml, non in system-connections
        for p in ("recovery/initramfs/horizonrec", "recovery/system/setup", "installer/calamares/modules/horizonkeep/main.py", "apps/uninstall/engine.py"):
            with open(os.path.join(ROOT, p)) as f:
                self.assertIn("netplan", f.read(), p)

    def test_dvd_senza_by_label(self):
        with open(os.path.join(ROOT, "recovery/initramfs/horizonrec")) as f:
            self.assertIn("blkid -L", f.read())


if __name__ == "__main__":
    unittest.main()
