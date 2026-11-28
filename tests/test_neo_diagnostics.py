#!/usr/bin/env python3
"""Test unitari del motore di Neo Diagnostics con un esecutore di comandi simulato.
  python3 tests/test_neo_diagnostics.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "apps", "neo-diagnostics"))
import engine  # noqa: E402


class FakeRunner:
    """Risponde ai comandi con regole (prefisso -> (rc, output)); registra le chiamate."""
    def __init__(self, rules):
        self.rules, self.calls = rules, []

    def __call__(self, cmd, timeout=600, env=None):
        line = " ".join(cmd)
        self.calls.append(line)
        for prefix, resp in self.rules:
            if line.startswith(prefix):
                return resp() if callable(resp) else resp
        return 0, ""

    def called(self, prefix):
        return any(c.startswith(prefix) for c in self.calls)


class T(unittest.TestCase):
    def test_failed_unit_restarted(self):
        state = {"restarted": False}
        def is_active():
            return (0, "active") if state["restarted"] else (3, "failed")
        def restart():
            state["restarted"] = True
            return 0, ""
        r = FakeRunner([("systemctl --failed", (0, "foo.service loaded failed failed Foo")),
                        ("systemctl restart foo.service", restart),
                        ("systemctl is-active foo.service", is_active)])
        res = engine.diagnose(fix=True, only={"services"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "fixed")
        self.assertTrue(r.called("systemctl restart foo.service"))

    def test_failed_unit_report_only_without_fix(self):
        r = FakeRunner([("systemctl --failed", (0, "foo.service loaded failed failed Foo"))])
        res = engine.diagnose(fix=False, only={"services"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "warn")
        self.assertFalse(r.called("systemctl restart"))

    def test_zram_setup_unit_with_active_zram_only_reset(self):
        r = FakeRunner([("systemctl --failed", (0, "systemd-zram-setup@zram0.service loaded failed failed Z")),
                        ("swapon", (0, "/dev/zram0"))])
        res = engine.diagnose(fix=True, only={"services"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "fixed")
        self.assertFalse(r.called("systemctl restart"))
        self.assertTrue(r.called("systemctl reset-failed systemd-zram-setup@zram0.service"))

    def test_broken_packages_repaired(self):
        state = {"fixed": False}
        r = FakeRunner([("dpkg --audit", lambda: (0, "" if state["fixed"] else "pkg half-configured")),
                        ("apt-get check", (0, "")),
                        ("apt-get -f install", lambda: (state.update(fixed=True), (0, ""))[1])])
        res = engine.diagnose(fix=True, only={"packages"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "fixed")
        self.assertTrue(r.called("dpkg --configure -a"))

    def test_nvidia_without_driver_installs_it(self):
        r = FakeRunner([("lspci -nn", (0, "01:00.0 VGA compatible controller [0300]: NVIDIA Corporation GB205 [GeForce RTX 5070] [10de:2f04]")),
                        ("lsmod", (0, "i915 1 0\n")),
                        ("dpkg-query", (1, "")),
                        ("ubuntu-drivers install", (0, ""))])
        res = engine.diagnose(fix=True, only={"gpu"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "fixed")
        self.assertTrue(r.called("ubuntu-drivers install"))

    def test_nvidia_loaded_is_ok(self):
        r = FakeRunner([("lspci -nn", (0, "01:00.0 VGA compatible controller [0300]: NVIDIA [10de:2f04]")),
                        ("lsmod", (0, "nvidia_drm 1 0\nnvidia 2 1\n")),
                        ("dpkg-query", (0, "nvidia-driver-595-open installed"))])
        res = engine.diagnose(fix=True, only={"gpu"}, run=r)["checks"][0]
        self.assertEqual(res["status"], "ok")
        self.assertFalse(r.called("ubuntu-drivers"))

    def test_broken_check_does_not_stop_others(self):
        class Boom(engine.Check):
            id, title = "boom", "Boom"
            def execute(self):
                raise RuntimeError("x")
        old = engine.CHECKS
        engine.CHECKS = [Boom, engine.Zram]
        try:
            rep = engine.diagnose(fix=False, run=FakeRunner([("swapon", (0, "/dev/zram0"))]))
        finally:
            engine.CHECKS = old
        self.assertEqual([c["status"] for c in rep["checks"]], ["failed", "ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
