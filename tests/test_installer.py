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

    def test_pulsanti_senza_pagina_di_benvenuto(self):
        # "conserva" e "accanto a Windows" non hanno il benvenuto: Avanti/Indietro servono dalla prima pagina
        nav = read("installer/calamares/branding/horizon/calamares-navigation.qml")
        self.assertIn('import "start-page.js" as Start', nav)
        self.assertIn("Start.welcome && ViewManager.currentStepIndex === 0", nav)
        run = read("installer/bin/run-installer")
        self.assertLess(run.index("start-page.js"), run.index("calamares -d -c"))
        for d in ("keep", "windows"):
            self.assertNotRegex(read(f"installer/{d}/settings.conf"), r"- welcomeq\n")   # quella col suo pulsante

    def test_fdisk_resta_dopo_la_pulizia(self):
        # finalize fa "autoremove": quello che serve a SoftLock va chiesto per nome, e l'aggiornamento lo rimette
        for f in ("base", "update-install"):
            self.assertRegex(read(f"config/packages/{f}.list"), r"(?m)^fdisk$")
        self.assertIn("update-install.list", read("build/stages/97-update-iso.sh"))

    def test_disco_visibile_dopo_la_recovery(self):
        # la partizione HZ_INSTALLER non deve far scartare il disco a Calamares; un vero CD sì
        import os, subprocess, tempfile
        self.assertIn('"PATH=$HZ/path:', read("installer/bin/run-installer"))
        self.assertIn('"$I"/path/*', read("build/stages/50-installer.sh"))
        with tempfile.TemporaryDirectory() as d:
            finto = os.path.join(d, "blkid")
            for label, atteso in (("HZ_INSTALLER", False), ("EFI", True)):
                with open(finto, "w") as f:
                    f.write(f"#!/bin/sh\necho '/dev/vda3: LABEL=\"HORIZON\" TYPE=\"iso9660\" PARTLABEL=\"{label}\" PARTUUID=\"x\"'\nexit 0\n")
                os.chmod(finto, 0o755)
                sh = read("installer/path/blkid").replace("/usr/sbin/blkid", finto)
                r = subprocess.run(["bash", "-c", sh, "blkid", "/dev/vda3"], capture_output=True, text=True)
                self.assertEqual((r.returncode, "iso9660" in r.stdout), (0, atteso))
                self.assertIn("PARTUUID", r.stdout)

    def test_accanto_a_windows_ha_lo_spazio_minimo(self):
        # senza requiredStorage Calamares non permette di restringere la partizione di Windows
        num = lambda p: re.search(r"^\s*requiredStorage:\s*([\d.]+)", read(p), re.M).group(1)
        qui = num("installer/windows/partition.conf")
        self.assertIn(".", qui)          # un intero verrebbe ignorato (Calamares::getDouble non accetta LongLong)
        self.assertEqual(float(qui), float(num("installer/calamares/modules/welcomeq.conf")))

    def test_pagina_accanto_a_windows(self):
        # la pagina porta i requisiti del benvenuto: senza, Partizioni nasconde "Installa accanto"
        pulito = lambda p: [l for l in read(p).splitlines() if not l.startswith(("#", "qmlFilename"))]
        self.assertEqual(pulito("installer/windows/welcomeq-windowsinfo.conf"), pulito("installer/calamares/modules/welcomeq.conf"))
        self.assertIn("- show:\n  - welcomeq@windowsinfo\n", read("installer/windows/settings.conf"))
        self.assertIn("welcomeq-windowsinfo.conf", read("build/stages/50-installer.sh"))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "installer/calamares/branding/horizon/windowsinfo.qml")))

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
