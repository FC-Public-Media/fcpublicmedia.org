#!/usr/bin/env python3
"""The keychain's door (machines/keychain/door), end to end against a scratch keychain.

Each call is what sshd does with a holder's forced command: SSH_ORIGINAL_COMMAND set, `door serve OFFICE
HOLDER` run. Needs age and age-keygen (the keychain's box has them); without them it skips.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOOR = ROOT / "machines/keychain/door"
PHRASE = "correct horse battery"


@unittest.skipUnless(shutil.which("age") and shutil.which("age-keygen"), "no age here")
class Door(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        repo = self.tmp / "repo"
        (repo / "machines/production").mkdir(parents=True)
        (repo / "machines/production/keys.yml").write_text("dir: x\n\ngroups:\n  cloudflare:\n    what: y\n")
        (repo / "machines/production/keys.projects.yml").write_text("dir: x\n\ngroups:\n  layers:\n    what: y\n")
        (repo / "machines/production/names").write_text("windows ComputerName BAY1\n")
        for a in (["init", "-q", "-b", "main"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", str(repo), *a], check=True)
        self.env = dict(os.environ, FCPM_KEYCHAIN=str(self.tmp / "store"), FCPM_KEYCHAIN_OPEN=str(self.tmp / "open"),
                        FCPM_LEDGERS=str(repo), FCPM_SCRATCH=str(self.tmp), FCPM_BIRTHS=str(self.tmp / "births"),
                        FCPM_HOLDERS=str(self.tmp / "HOLDERS"), FCPM_AUTHORIZED_KEYS=str(self.tmp / "authorized_keys"))
        (self.tmp / "HOLDERS").write_text("keeper digitization ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDL8JGISv1fAIISOJDQTaV3z/p4ncm1kNuZ/zYecb/fO x\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def door(self, office, holder, command, stdin=""):
        env = dict(self.env, SSH_ORIGINAL_COMMAND=command)
        return subprocess.run([sys.executable, str(DOOR), "serve", office, holder], input=stdin,
                              capture_output=True, text=True, env=env)

    def made(self):
        done = self.door("keeper", "digitization", "init", PHRASE + "\n")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_put_while_locked_get_once_open(self):
        self.made()
        self.door("keeper", "digitization", "lock")
        self.assertIn("locked", self.door("keeper", "digitization", "status").stdout)
        self.assertEqual(self.door("machine", "production", "put cloudflare TOKEN", "abc123").returncode, 0)
        self.assertIn("locked", self.door("machine", "production", "get cloudflare TOKEN").stderr)
        self.assertEqual(self.door("keeper", "digitization", "unlock", "wrong one!\n").returncode, 1)
        self.assertEqual(self.door("keeper", "digitization", "unlock", PHRASE + "\n").returncode, 0)
        self.assertEqual(self.door("machine", "production", "get cloudflare TOKEN").stdout, "abc123")

    def test_a_new_passphrase_without_the_old(self):
        self.made()
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abc123")
        self.assertEqual(self.door("machine", "production", "passphrase", "a new one here\n").returncode, 1)
        self.assertEqual(self.door("keeper", "digitization", "passphrase", "a new one here\n").returncode, 0)
        self.door("keeper", "digitization", "lock")
        self.assertEqual(self.door("keeper", "digitization", "passphrase", "another one!\n").returncode, 1)
        self.assertEqual(self.door("keeper", "digitization", "unlock", PHRASE + "\n").returncode, 1)
        self.assertEqual(self.door("keeper", "digitization", "unlock", "a new one here\n").returncode, 0)
        self.assertEqual(self.door("machine", "production", "get cloudflare TOKEN").stdout, "abc123")

    def test_protected_goes_to_its_ledger_and_keepers_only(self):
        self.made()
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abc123")
        self.assertEqual(self.door("machine", "production", "get cloudflare TOKEN").stdout, "abc123")
        self.assertEqual(self.door("keeper", "Autumn", "get cloudflare TOKEN").stdout, "abc123")
        refused = self.door("machine", "editing-bay-2", "get cloudflare TOKEN")
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(refused.stdout, "")

    def test_secret_goes_to_its_holder_alone(self):
        self.made()
        self.door("keeper", "digitization", "put youtube KEY secret production", "s3cret")
        self.assertEqual(self.door("keeper", "digitization", "get youtube KEY").stdout, "")
        self.assertEqual(self.door("machine", "production", "get youtube KEY").stdout, "s3cret")

    def test_the_same_value_is_no_new_version(self):
        self.made()
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abc")
        self.assertIn("held already", self.door("keeper", "digitization", "put cloudflare TOKEN", "abc").stdout)
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abd")
        self.assertIn("v2", self.door("keeper", "digitization", "list").stdout)

    def test_a_keeper_drops_a_key(self):
        self.made()
        self.door("keeper", "digitization", "put identity-old ssh secret production", "private")
        self.assertEqual(self.door("machine", "production", "drop identity-old ssh").returncode, 1)
        done = self.door("keeper", "digitization", "drop identity-old ssh")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("identity-old", self.door("keeper", "digitization", "list").stdout)
        self.assertNotEqual(self.door("keeper", "digitization", "drop identity-old ssh").returncode, 0)

    def test_an_identity_no_line_vouches_for_is_dropped(self):
        self.made()
        kept = self.door("keeper", "digitization", "mint ssh dj").stdout.split("\n")[0]
        gone = self.door("keeper", "digitization", "mint ssh production").stdout.split("\n")[0]
        self.assertTrue(kept.startswith("ssh-ed25519") and gone.startswith("ssh-ed25519"), (kept, gone))
        with open(self.tmp / "HOLDERS", "a") as f:
            f.write("machine dj %s x\n" % " ".join(kept.split()[:2]))
        subprocess.run([sys.executable, str(DOOR), "keys"], env=self.env, check=True, capture_output=True)
        held = self.door("keeper", "digitization", "list").stdout
        self.assertIn("identity-dj", held)
        self.assertNotIn("identity-production", held)

    def test_mint_lodges_a_secret_identity(self):
        self.made()
        done = self.door("keeper", "digitization", "mint ssh editing-bay-2")
        self.assertTrue(done.stdout.startswith("ssh-ed25519 "), done.stderr)
        self.assertNotIn("PRIVATE", done.stdout)
        self.assertEqual(self.door("keeper", "digitization", "get identity-editing-bay-2 ssh").stdout, "")
        self.assertIn("PRIVATE KEY", self.door("machine", "editing-bay-2", "get identity-editing-bay-2 ssh").stdout)
        self.assertEqual(self.door("machine", "production", "mint ssh x").returncode, 1)

    def test_a_backup_is_the_store_and_a_keepers(self):
        self.made()
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abc123")
        env = dict(self.env, SSH_ORIGINAL_COMMAND="backup")
        tar = subprocess.run([sys.executable, str(DOOR), "serve", "keeper", "digitization"], capture_output=True, env=env)
        names = subprocess.run(["tar", "-tf", "-"], input=tar.stdout, capture_output=True).stdout.decode().split()
        self.assertIn("identity.age", names)
        self.assertIn("held/cloudflare/TOKEN/meta.json", names)
        self.assertNotIn(b"abc123", tar.stdout)
        self.assertEqual(self.door("machine", "production", "backup").returncode, 1)

    def test_a_secondary_hands_out_by_its_own_ledgers(self):
        self.env["FCPM_KEYCHAIN_NAME"] = "projects"
        self.made()
        self.door("keeper", "digitization", "put layers TOKEN", "abc123")
        self.door("keeper", "digitization", "put cloudflare TOKEN", "abc123")
        self.assertEqual(self.door("machine", "production", "get layers TOKEN").stdout, "abc123")
        self.assertEqual(self.door("machine", "production", "get cloudflare TOKEN").returncode, 1)
        holders = self.tmp / "HOLDERS.projects"
        holders.write_text("keeper digitization ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDL8JGISv1fAIISOJDQTaV3z/p4ncm1kNuZ/zYecb/fO x\n")
        env = dict(self.env, FCPM_HOLDERS=str(holders), FCPM_AUTHORIZED_KEYS=str(self.tmp / "ak"))
        subprocess.run([sys.executable, str(DOOR), "keys"], env=env, check=True, capture_output=True)
        self.assertIn('command="FCPM_KEYCHAIN_NAME=projects python3', (self.tmp / "ak").read_text())

    def test_nothing_held_is_plain(self):
        self.made()
        self.door("keeper", "digitization", "put cloudflare TOKEN", "plainly-visible-token")
        for path in (self.tmp / "store").rglob("*"):
            if path.is_file():
                self.assertNotIn(b"plainly-visible-token", path.read_bytes(), path)

    def test_a_job_keyholders_holds_is_born_already(self):
        self.made()
        repo = pathlib.Path(self.env["FCPM_LEDGERS"])
        trusted = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAbnnl8hHoRAgfdZlABmQPfdvuLDbfxQjumNfCupdHkw"
        (repo / "machines/origin").mkdir(parents=True)
        (repo / "machines/origin/KEYHOLDERS").write_text(f"workstation production {trusted} x\nmachine nonesuch {trusted} x\n")
        for a in (["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "y"]):
            subprocess.run(["git", "-C", str(repo), *a], check=True)
        subprocess.run([sys.executable, str(DOOR), "keys"], env=self.env, check=True, capture_output=True)
        self.assertEqual((self.tmp / "births/production.pub").read_text(), trusted + "\n")
        self.assertFalse((self.tmp / "births/nonesuch.pub").exists())
        other = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFH+qRqGtHSJs4bTDOHkA6z2nu2XC9PFFSYrOhwqbvME impostor\n"
        self.assertEqual(self.door("keeper", "digitization", "put birth production", other).returncode, 3)
        self.assertEqual(self.door("keeper", "digitization", "put birth production", trusted + " BAY1\n").returncode, 0)
        # A merge that changes the job's line is how its key changes: the born key follows main on the next pass.
        rotated = " ".join(other.split()[:2])
        (repo / "machines/origin/KEYHOLDERS").write_text(f"workstation production {rotated} x\n")
        for a in (["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "rotated"]):
            subprocess.run(["git", "-C", str(repo), *a], check=True)
        subprocess.run([sys.executable, str(DOOR), "keys"], env=self.env, check=True, capture_output=True)
        self.assertEqual((self.tmp / "births/production.pub").read_text(), rotated + "\n")
        self.assertEqual(oct((self.tmp / "births/production.pub").stat().st_mode & 0o777), "0o644")

    def test_a_birth_for_a_machine_main_expects_comes_in(self):
        self.made()
        key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAbnnl8hHoRAgfdZlABmQPfdvuLDbfxQjumNfCupdHkw fcpm production BAY1\n"
        line = " ".join(key.split()[:2])
        self.assertEqual(self.door("machine", "dj", "put birth production", key).returncode, 1)
        self.assertIn("expects no machine for nonesuch", self.door("keeper", "digitization", "put birth nonesuch", key).stderr)
        self.assertFalse((self.tmp / "births").exists())
        done = self.door("keeper", "digitization", "put birth production", key)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.tmp / "births/production.pub").read_text(), line + "\n")
        self.assertEqual(self.door("keeper", "digitization", "put birth production", key).returncode, 0)
        other = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFH+qRqGtHSJs4bTDOHkA6z2nu2XC9PFFSYrOhwqbvME fcpm production BAY1\n"
        changed = self.door("keeper", "digitization", "put birth production", other)
        self.assertEqual(changed.returncode, 3)
        self.assertIn("change of identity", changed.stderr)
        self.assertEqual((self.tmp / "births/production.pub").read_text(), line + "\n")
        (self.tmp / "births/nonesuch.pub").write_text(key)
        subprocess.run([sys.executable, str(DOOR), "keys"], env=self.env, check=True, capture_output=True)
        lines = (self.tmp / "authorized_keys").read_text()
        self.assertIn('serve machine production",restrict ' + line, lines)
        self.assertIn("serve keeper digitization", lines)
        self.assertNotIn("nonesuch", lines)


if __name__ == "__main__":
    unittest.main()
