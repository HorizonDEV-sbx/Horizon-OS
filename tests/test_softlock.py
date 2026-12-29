#!/usr/bin/env python3
"""Test di Horizon SoftLock (ordine di avvio, attributi, chiavette) e del rifiuto nella Recovery. Nessun disco viene toccato."""
import os
import tempfile
import unittest
from unittest import mock

from test_recovery import R, disk, home, load

S = load("soft", "apps/softlock/engine.py")


class SoftLock(unittest.TestCase):
    def test_ordine(self):
        self.assertEqual(S.boot_order(["0003", "0001", "0000"], ["0000"], ["0001"]), ["0001", "0000", "0003"])   # Windows resta primo se lo era
        self.assertIsNone(S.boot_order(["0000", "0001", "0003"], ["0000"], ["0001"]))
        self.assertEqual(S.boot_order(["0003"], ["0000"], []), ["0000", "0003"])
        self.assertIsNone(S.boot_order(["0003"], [], []))                                   # senza voce nostra non tocca niente

    def test_attributi(self):
        self.assertEqual(S.attrs("", True), ("RequiredPartition", True))
        self.assertEqual(S.attrs("RequiredPartition GUID:60\n", True)[1], False)
        self.assertEqual(S.attrs("RequiredPartition GUID:60\n", False), ("GUID:60", True))
        self.assertEqual(S.attrs("\n", False), ("", False))

    def test_bios(self):
        raw = lambda v: b"\x07\0\0\0" + v.to_bytes(8, "little")
        self.assertEqual(S.without_fw(raw(1)), raw(0))
        self.assertEqual(S.without_fw(raw(5)), raw(4))          # l'aggiornamento firmware in attesa resta
        self.assertIsNone(S.without_fw(raw(4)))
        self.assertIsNone(S.without_fw(b""))

    def test_richiesta_bios_tolta(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "OS_INDICATIONS", d + "/v"):
            S.cancel_fw()                                       # variabile assente: nessun errore
            with open(d + "/v", "wb") as f:
                f.write(b"\x07\0\0\0\x05" + b"\0" * 7)
            S.cancel_fw()
            with open(d + "/v", "rb") as f:
                self.assertEqual(f.read(), b"\x07\0\0\0\x04" + b"\0" * 7)

    def test_password_bios(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "FW_ATTRS", d):
            self.assertIsNone(S.bios_password())
            for role, on in (("power-on", "1"), ("bios-admin", "0")):
                a = f"{d}/pc/authentication/{role}"
                os.makedirs(a)
                for n, v in (("role", role), ("is_enabled", on)):
                    with open(f"{a}/{n}", "w") as f:
                        f.write(v + "\n")
            self.assertIs(S.bios_password(), False)
            with open(f"{d}/pc/authentication/bios-admin/is_enabled", "w") as f:
                f.write("1\n")
            self.assertIs(S.bios_password(), True)

    def test_blocco_applicato(self):
        """Attivo: toglie la richiesta del BIOS e sistema l'avvio. Disattivato o disinstallazione pronta: no."""
        for on, plan, want in ((True, False, ["mark1", "grub1", "fw", "boot"]), (False, False, ["mark0", "grub0"]), (True, True, ["mark0", "grub0"])):
            did = []
            with mock.patch.multiple(S, live=lambda: False, enabled=lambda: on, mark=lambda o: did.append(f"mark{int(o)}"),
                                     grub_entry=lambda o: did.append(f"grub{int(o)}"), cancel_fw=lambda: did.append("fw"), fix_boot=lambda: did.append("boot")), \
                 mock.patch.object(S.os.path, "exists", return_value=plan):
                S.apply()
            self.assertEqual(did, want)

    def test_chiavette(self):
        for fs, label in (("iso9660", "Ubuntu 26.04 LTS amd64"), ("udf", "CCCOMA_X64FRE_IT-IT_DV9"), ("ntfs", "Ventoy"), ("vfat", "ESD-USB"), ("ntfs", "WIN11_25H2")):
            self.assertTrue(S.installer_stick(fs, label), label)
        for fs, label in (("vfat", "FOTO"), ("exfat", ""), ("ntfs", "Window cleaning"), ("iso9660", "HORIZON_OS"), ("iso9660", "HZ_RECOVERY")):
            self.assertFalse(S.installer_stick(fs, label), label)

    def test_recovery_rifiuta(self):
        geo = {**disk(), "busy": False, "home": home(20 * R.GIB)}
        geo["parts"][1]["flags"] = 1
        self.assertEqual([p["n"] for p in R.locked_parts(geo)], [2])
        req = {"os": "ubuntu", "mode": "keep", "disk": "/dev/sda", "size": 6 * R.GIB, "source": {"type": "url"}}
        with mock.patch.object(R, "uefi", return_value=True), mock.patch.object(R, "find_esp", return_value=(geo, "/dev/sda1")):
            for lock, name, ok in ((True, "ubuntu", False), (True, "windows11", False), (True, "horizon", True), (False, "ubuntu", True)):
                geo["softlock"] = lock
                with mock.patch.object(R, "disks", return_value=[geo]):
                    if ok:
                        R.make_plan({**req, "os": name})
                    else:
                        self.assertRaisesRegex(R.Fail, "SoftLock", R.make_plan, {**req, "os": name})

    def test_avviso_non_resta_appeso(self):
        with mock.patch.object(S.subprocess, "run", side_effect=S.subprocess.TimeoutExpired("notify-send", 35)) as run:
            S.notify()                                   # nessun errore, e il servizio finisce
        self.assertLessEqual(run.call_args.kwargs["timeout"], 60)

    def test_partizione_windows_non_conta(self):
        geo = disk(parts=[("ntfs", R.MIB, 600 * R.MIB, "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC", "Recovery")])
        geo["parts"][0]["flags"] = 1
        self.assertEqual(R.locked_parts(geo), [])


if __name__ == "__main__":
    unittest.main()
