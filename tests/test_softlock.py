#!/usr/bin/env python3
"""Test di Horizon SoftLock (ordine di avvio, attributi, chiavette) e del rifiuto nella Recovery. Nessun disco viene toccato."""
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

    def test_partizione_windows_non_conta(self):
        geo = disk(parts=[("ntfs", R.MIB, 600 * R.MIB, "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC", "Recovery")])
        geo["parts"][0]["flags"] = 1
        self.assertEqual(R.locked_parts(geo), [])


if __name__ == "__main__":
    unittest.main()
