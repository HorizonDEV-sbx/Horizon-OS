#!/usr/bin/env python3
"""Controlli sull'installer: i tre guasti della 1.0.0 (niente cartella qml, "conserva" rifiutata, Internet sempre assente)."""
import importlib.machinery
import importlib.util
import os
import re
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(p):
    with open(os.path.join(ROOT, p)) as f:
        return f.read()


class Installer(unittest.TestCase):
    def test_ogni_configurazione_ha_qml(self):
        confs = set(re.findall(r"conf=/etc/calamares(\S*?)(?: |;|\n)", read("installer/bin/run-installer")))
        self.assertEqual(confs, {"", "/keep", "/windows"})
        loop = re.search(r'for d in (.*?); do ln -sfn /usr/share/calamares/qml', read("build/stages/50-installer.sh"))
        self.assertEqual(set(x.strip('"') for x in loop.group(1).split()), confs)

    def test_conserva_senza_partition_e_mount(self):
        self.assertIn("for m in bootloader unpackfs; do\n  sed -i '/^requiredModules:/d'", read("build/stages/50-installer.sh"))

    def test_internet_piu_indirizzi(self):
        urls = re.findall(r"^\s+- (http\S+)", read("installer/calamares/modules/welcomeq.conf"), re.M)
        self.assertGreaterEqual(len(urls), 2)
        self.assertFalse([u for u in urls if "archive.ubuntu.com" in u])

    def test_tastiera_scelta_arriva_a_kwin(self):
        self.assertRegex(read("installer/calamares/modules/keyboard.conf"), r"(?m)^configure:\n  kwin: true")
        run = read("installer/bin/run-installer")
        self.assertIn("kwriteconfig6 --notify", run)
        self.assertIn("/root/.config/kxkbrc", run)
        self.assertNotIn("KX=/etc/xdg", run)      # lì KConfig non segnala il cambiamento

    def test_motivo_dell_errore(self):
        path = os.path.join(ROOT, "installer/bin/show-error")
        ld = importlib.machinery.SourceFileLoader("show_error", path)
        m = importlib.util.module_from_spec(importlib.util.spec_from_loader("show_error", ld)); ld.exec_module(m)
        with tempfile.NamedTemporaryFile("w", suffix=".log") as f:
            f.write("ok\n    ERROR: FATAL: manca qml/ \n  \"/etc/calamares/qml\"\naltro\n"); f.flush()
            self.assertEqual(m.reason(f.name), 'ERROR: FATAL: manca qml/\n"/etc/calamares/qml"')
        self.assertIn("Nessun dettaglio", m.reason("/non/esiste"))


if __name__ == "__main__":
    unittest.main()
