#!/usr/bin/env python3
"""machines/bay-keys.ps1, run by PowerShell in a scratch ~/.ssh; skipped where there is none."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = REPO / "machines" / "bay-keys.ps1"
SHELL = shutil.which("pwsh") or shutil.which("powershell")


@unittest.skipUnless(SHELL, "no PowerShell here")
class BayKeys(unittest.TestCase):
    def setUp(self):
        self.ssh = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ssh, True)

    def run_ps(self, verb, birth="echo birth-ran"):
        env = dict(os.environ, FCPM_SSH_DIR=str(self.ssh), FCPM_KEYS=birth, COMPUTERNAME="BAY2")
        return subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), verb],
                              env=env, capture_output=True, text=True)

    def test_install_writes_its_block_once_pins_the_origin_and_asks_for_birth(self):
        (self.ssh / "config").write_text("Host other\n  HostName example\n")
        (self.ssh / "known_hosts").write_text("github.com ssh-ed25519 AAAAX\norigin.local ssh-ed25519 OLD\n")
        first = self.run_ps("check")
        self.assertEqual(first.returncode, 1)
        self.assertEqual(first.stdout.count("differs"), 3, first.stdout)
        done = self.run_ps("install")
        self.assertIn("birth-ran", done.stdout)
        self.assertIn("not in the keychain yet", done.stdout)
        pin = (REPO / "machines" / "origin" / "known_hosts").read_text().strip()
        self.assertEqual((self.ssh / "known_hosts").read_text(), "github.com ssh-ed25519 AAAAX\n" + pin + "\n")
        (self.ssh / "fcpm-editing-bay-2.keychain").write_text("there\n")
        again = self.run_ps("install")
        self.assertNotIn("birth-ran", again.stdout)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        config = (self.ssh / "config").read_text()
        self.assertTrue(config.startswith("Host other\n  HostName example\n\n# fcpm-identity >>>"), config)
        self.assertEqual(config.count("# fcpm-identity >>>"), 1)
        self.assertIn("  User keys\n  IdentityFile ~/.ssh/fcpm-editing-bay-2.pub\n", config)
        self.assertEqual(self.run_ps("check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
