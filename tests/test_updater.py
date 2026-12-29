#!/usr/bin/env python3
"""Test unitari del motore degli aggiornamenti (apps/updater/engine.py).
  python3 tests/test_updater.py
Le prove con ISO vere richiedono xorriso e openssl con Ed25519 (es. nel container di build:
  docker run --rm --platform linux/amd64 --entrypoint python3 -v "$PWD":/src horizon-os-builder /src/tests/test_updater.py)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "updater"))
import engine  # noqa: E402


def have_tools():
    if not (shutil.which("xorriso") and shutil.which("openssl")):
        return False
    p = subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519"], capture_output=True)
    return p.returncode == 0


class Uno(unittest.TestCase):
    def test_un_aggiornamento_alla_volta(self):
        with tempfile.TemporaryDirectory() as d:
            lock = os.path.join(d, "lock")
            with engine.single(lock):
                with self.assertRaisesRegex(engine.Fail, "già in corso"):
                    with engine.single(lock):
                        self.fail("è partito un secondo aggiornamento")
            with engine.single(lock):            # finito il primo, si può
                pass


class AMeta(unittest.TestCase):
    def test_aggiornamento_interrotto_si_puo_rifare(self):
        old = engine.PENDING, engine.HISTORY
        with tempfile.TemporaryDirectory() as d:
            engine.PENDING, engine.HISTORY = os.path.join(d, "p"), os.path.join(d, "h")
            try:
                self.assertFalse(engine.unfinished("1.0.2", "1.0.2"))                      # installazione nuova
                with open(engine.HISTORY, "w") as f:
                    f.write('{"to": "1.0.2", "ok": false}\n')
                self.assertTrue(engine.unfinished("1.0.2", "1.0.2"))
                self.assertFalse(engine.unfinished("1.0.1", "1.0.2"))                      # mai tornare indietro
                with open(engine.HISTORY, "a") as f:
                    f.write('{"to": "1.0.2", "ok": true}\n')
                self.assertFalse(engine.unfinished("1.0.2", "1.0.2"))
                with open(engine.PENDING, "w") as f:                                       # corrente mancata: niente storia
                    f.write("1.0.2\n")
                self.assertTrue(engine.unfinished("1.0.2", "1.0.2"))
            finally:
                engine.PENDING, engine.HISTORY = old


class Versions(unittest.TestCase):
    def test_order(self):
        v = engine.vtuple
        self.assertLess(v("0.1.0"), v("0.2.0"))
        self.assertLess(v("0.2.0"), v("0.2.1-test"))
        self.assertLess(v("0.2.1-test"), v("0.2.1"))
        self.assertLess(v("0.9.0"), v("0.10.0"))
        self.assertEqual(v("1.0"), v("1.0.0"))

    def test_app_id(self):
        self.assertEqual(engine.parse_app_id("HORIZON-OS-UPDATE 0.2.0 FROM 0.1.0"), ("0.2.0", "0.1.0"))
        self.assertIsNone(engine.parse_app_id("HORIZON_OS"))

    def test_sums(self):
        s = engine.parse_sums("a" * 64 + "  repo/x.deb\n" + "b" * 64 + "  ./horizon-update.json\n")
        self.assertEqual(s, {"repo/x.deb": "a" * 64, "horizon-update.json": "b" * 64})


@unittest.skipUnless(have_tools(), "servono xorriso e openssl con Ed25519")
class IsoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.key = os.path.join(self.tmp, "k.key")
        self.pub = os.path.join(self.tmp, "k.pub")
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", self.key], check=True)
        subprocess.run(["openssl", "pkey", "-in", self.key, "-pubout", "-out", self.pub], check=True)
        engine.KEY = self.pub
        engine.current_version = lambda root="/": "0.1.0"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def make_iso(self, version="0.2.0", base="0.1.0", sign_key=None, tamper=False):
        tree = os.path.join(self.tmp, "tree" + version)
        os.makedirs(os.path.join(tree, "repo"), exist_ok=True)
        json.dump({"version": version, "min_version": base, "notes": ["Novità uno", "Novità due"],
                   "date": "2026-11-28", "packages": 1}, open(os.path.join(tree, "horizon-update.json"), "w"))
        open(os.path.join(tree, "repo", "a.deb"), "wb").write(b"x" * 5000)
        out = subprocess.run("find . -type f ! -name 'SHA256SUMS*' | sort | xargs sha256sum | sed 's|  ./|  |'",
                             shell=True, cwd=tree, capture_output=True, text=True, check=True).stdout
        open(os.path.join(tree, "SHA256SUMS"), "w").write(out)
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", sign_key or self.key, "-rawin",
                        "-in", os.path.join(tree, "SHA256SUMS"), "-out", os.path.join(tree, "SHA256SUMS.sig")], check=True)
        if tamper:
            open(os.path.join(tree, "horizon-update.json"), "a").write(" ")
        iso = os.path.join(self.tmp, f"horizon-update-{version}.iso")
        subprocess.run(["xorriso", "-as", "mkisofs", "-r", "-J", "-joliet-long", "-iso-level", "3",
                        "-V", "HZ_UPD", "-A", f"HORIZON-OS-UPDATE {version} FROM {base}", "-o", iso, tree],
                       check=True, capture_output=True)
        return iso

    def test_describe_signed(self):
        i = engine.describe(self.make_iso())
        self.assertEqual((i["version"], i["state"], i["verified"]), ("0.2.0", "available", True))
        self.assertEqual(i["notes"], ["Novità uno", "Novità due"])

    def test_wrong_key_not_verified(self):
        other = os.path.join(self.tmp, "other.key")
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", other], check=True)
        self.assertFalse(engine.describe(self.make_iso(sign_key=other))["verified"])

    def test_tampered_manifest_not_verified(self):
        self.assertFalse(engine.describe(self.make_iso(tamper=True))["verified"])

    def test_states(self):
        self.assertEqual(engine.describe(self.make_iso("0.1.0", "0.0.1"))["state"], "installed")
        self.assertEqual(engine.describe(self.make_iso("0.4.0", "0.3.0"))["state"], "incompatible")

    def test_not_update_iso(self):
        tree = os.path.join(self.tmp, "plain"); os.makedirs(tree)
        open(os.path.join(tree, "f"), "w").write("x")
        iso = os.path.join(self.tmp, "plain.iso")
        subprocess.run(["xorriso", "-as", "mkisofs", "-V", "OTHER", "-o", iso, tree], check=True, capture_output=True)
        self.assertIsNone(engine.describe(iso))
        self.assertIsNone(engine.describe(os.path.join(self.tmp, "k.key")))

    def test_verify_tree(self):
        iso = self.make_iso()
        tree = os.path.join(self.tmp, "tree0.2.0")
        engine.progress = lambda *a: None
        engine.verify_tree(tree, False)                                   # integra
        open(os.path.join(tree, "repo", "a.deb"), "ab").write(b"!")       # file modificato
        with self.assertRaises(engine.Fail):
            engine.verify_tree(tree, False)
        self.assertTrue(os.path.exists(iso))

    def test_unsigned_extra_file_rejected(self):
        self.make_iso()
        tree = os.path.join(self.tmp, "tree0.2.0")
        engine.progress = lambda *a: None
        open(os.path.join(tree, "repo", "evil.deb"), "w").write("x")
        with self.assertRaises(engine.Fail):
            engine.verify_tree(tree, False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
