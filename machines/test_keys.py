#!/usr/bin/env python3
"""The keychain (machines/keys): each machine holds the ledger of the jobs it wears, and `run` hands a group
to one command with the job's own gear (a bay's Node) first on its PATH. No value is ever printed.

    python3 machines/test_keys.py
"""
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
KEYS = REPO / "machines" / "keys"


def keys(*args, **env):
    return subprocess.run([sys.executable, "-I", str(KEYS), *args], capture_output=True, text=True,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", FCPM_KEYCHAIN_SSH="keychain.invalid", **env))


class Keys(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.ledger = self.tmp / "keys.yml"
        self.ledger.write_text(textwrap.dedent(f"""\
            dir: {self.tmp}/held
            groups:
              cloudflare:
                what: a test group
                form: env
                keys:
                  CLOUDFLARE_API_TOKEN: {{may: deploy, from: a test}}
                  CLOUDFLARE_ACCOUNT_ID: {{shape: hex32, may: names it, from: a test}}
            """))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_each_job_has_its_own_ledger(self):
        out = keys(FCPM_WEARS="production", HOME=str(self.tmp)).stdout
        self.assertIn("WANTED  key cloudflare CLOUDFLARE_API_TOKEN", out)
        self.assertNotIn("stripe", out)                               # digitization's groups are not bay 1's
        self.assertIn("stripe-live", keys(FCPM_WEARS="digitization").stdout)
        self.assertIn("holds no keychain", keys(FCPM_WEARS="kiosk").stdout)

    @unittest.skipIf(os.name == "nt", "the window here is zenity")
    def test_what_is_typed_is_kept_even_when_not_the_kind_expected(self):
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        (bin_ / "zenity").write_text('#!/bin/sh\necho "$@" >> "%s/windows"\ncase "$*" in *--entry*) echo sk-svc-typed-once;; esac\n'
                                     % self.tmp)
        (bin_ / "zenity").chmod(0o755)
        out = keys("take", "cloudflare", "CLOUDFLARE_ACCOUNT_ID", FCPM_KEYS_LEDGER=str(self.ledger),
                   PATH="%s:%s" % (bin_, os.environ["PATH"]))
        self.assertIn("keys: stored cloudflare CLOUDFLARE_ACCOUNT_ID", out.stdout)      # then flushed (here, to no keychain)
        self.assertIn("CLOUDFLARE_ACCOUNT_ID=sk-svc-typed-once", (self.tmp / "held" / "cloudflare.env").read_text())
        windows = (self.tmp / "windows").read_text()
        self.assertEqual(windows.count("--entry"), 1)                 # asked once, never again
        self.assertIn("Nothing needs typing again", windows)
        self.assertNotIn("sk-svc-typed-once", out.stdout + out.stderr)

    def test_wanted_until_held_and_never_a_value(self):
        out = keys("check", FCPM_KEYS_LEDGER=str(self.ledger))
        self.assertEqual(out.returncode, 1)
        (self.tmp / "held").mkdir(mode=0o700)
        (self.tmp / "held" / "cloudflare.env").write_text("CLOUDFLARE_API_TOKEN=s3cret\nCLOUDFLARE_ACCOUNT_ID=" + "a" * 32 + "\n")
        os.chmod(self.tmp / "held" / "cloudflare.env", 0o600)
        out = keys("check", FCPM_KEYS_LEDGER=str(self.ledger))
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertNotIn("s3cret", out.stdout)

    def test_run_hands_the_group_to_one_command(self):
        (self.tmp / "held").mkdir(mode=0o700)
        (self.tmp / "held" / "cloudflare.env").write_text("CLOUDFLARE_API_TOKEN=s3cret\nCLOUDFLARE_ACCOUNT_ID=" + "a" * 32 + "\n")
        out = keys("run", "cloudflare", "--", "sh", "-c", 'echo "$CLOUDFLARE_API_TOKEN"', FCPM_KEYS_LEDGER=str(self.ledger))
        self.assertEqual(out.stdout.strip(), "s3cret")
        self.assertIn("lacks CLOUDFLARE_API_TOKEN", keys("run", "cloudflare", "--", "true",
                                                         FCPM_WEARS="production", HOME=str(self.tmp)).stderr)
        self.assertIn("no nonesuch-command", keys("run", "cloudflare", "--", "nonesuch-command",
                                                  FCPM_KEYS_LEDGER=str(self.ledger)).stderr)

    def test_run_hands_a_raw_value_under_its_env_name_from_the_keychain(self):
        ledger = self.tmp / "keys.raw.yml"
        ledger.write_text(textwrap.dedent(f"""\
            dir: {self.tmp}/held
            groups:
              youtube:
                what: a test group
                form: raw
                file: {self.tmp}/youtube.key
                env: YOUTUBE_KEY
                keys:
                  key: {{may: publish, from: a test}}
              cablecast:
                what: a raw group with no env name
                form: raw
                file: {self.tmp}/cablecast.token
                keys:
                  token: {{may: change, from: a test}}
            """))
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        (bin_ / "ssh").write_text('#!/bin/sh\necho "$@" >> "%s/asked"\nprintf from-the-keychain\n' % self.tmp)
        (bin_ / "ssh").chmod(0o755)
        env = dict(FCPM_KEYS_LEDGER=str(ledger), PATH="%s:%s" % (bin_, os.environ["PATH"]))
        out = keys("run", "youtube", "--", "sh", "-c", 'echo "$YOUTUBE_KEY"', **env)
        self.assertEqual(out.stdout.strip(), "from-the-keychain")
        self.assertFalse((self.tmp / "youtube.key").exists())            # never written here
        (self.tmp / "youtube.key").write_text("held-here\n")
        self.assertEqual(keys("run", "youtube", "--", "sh", "-c", 'echo "$YOUTUBE_KEY"', **env).stdout.strip(), "held-here")
        self.assertIn("one raw value", keys("run", "cablecast", "--", "true", **env).stderr)

    def test_a_secondary_ledgers_groups_go_to_their_own_keychain(self):
        projects = self.tmp / "keys.projects.yml"
        projects.write_text(textwrap.dedent(f"""\
            dir: {self.tmp}/projects
            groups:
              layers:
                what: a test group
                form: env
                keys:
                  CLOUDFLARE_API_TOKEN: {{may: deploy, from: a test}}
            """))
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        (bin_ / "ssh").write_text('#!/bin/sh\necho "$@" >> "%s/asked"\nprintf from-the-keychain\n' % self.tmp)
        (bin_ / "ssh").chmod(0o755)
        env = dict(FCPM_KEYS_LEDGER=os.pathsep.join([str(self.ledger), str(projects)]), PATH="%s:%s" % (bin_, os.environ["PATH"]))
        keys("run", "layers", "--", "true", **env)
        keys("run", "cloudflare", "--", "true", **env)
        asked = (self.tmp / "asked").read_text().splitlines()
        self.assertTrue(asked and all(l.split()[-3:-1] == ["get", "layers"] for l in asked if "fcpm-projects" in l), asked)
        self.assertTrue(all("fcpm-projects" in l for l in asked if " layers " in l), asked)
        self.assertTrue(all("keychain.invalid" in l for l in asked if " cloudflare " in l), asked)

    def test_an_account_comes_from_its_token_never_from_a_person(self):
        self.ledger.write_text(self.ledger.read_text().replace(
            "{shape: hex32, may: names it, from: a test}", "{shape: hex32, may: names it, from: a test, from token: CLOUDFLARE_API_TOKEN}"))
        seen = []

        class Cloudflare(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append((self.path, self.headers["Authorization"]))
                body = json.dumps({"success": True, "result": [{"id": "b" * 32, "name": "one"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        api = http.server.HTTPServer(("127.0.0.1", 0), Cloudflare)
        threading.Thread(target=api.serve_forever, daemon=True).start()
        self.addCleanup(api.shutdown)
        env = dict(FCPM_KEYS_LEDGER=str(self.ledger), FCPM_CLOUDFLARE_API="http://127.0.0.1:%d" % api.server_port)
        self.assertIn("comes from CLOUDFLARE_API_TOKEN by itself", keys("check", **env).stdout)
        (self.tmp / "held").mkdir(mode=0o700)
        (self.tmp / "held" / "cloudflare.env").write_text("CLOUDFLARE_API_TOKEN=s3cret\n")
        out = keys("run", "cloudflare", "--", "sh", "-c", 'echo "$CLOUDFLARE_ACCOUNT_ID"', **env)
        self.assertEqual(out.stdout.strip(), "b" * 32, out.stderr)
        self.assertEqual(seen, [("/accounts", "Bearer s3cret")])
        self.assertIn("CLOUDFLARE_ACCOUNT_ID=" + "b" * 32, (self.tmp / "held" / "cloudflare.env").read_text())
        keys("run", "cloudflare", "--", "true", **env)
        self.assertEqual(len(seen), 1)                                # kept: Cloudflare is asked once

    def test_birth_makes_one_key_and_shows_only_its_public_half(self):
        home = dict(HOME=str(self.tmp), USERPROFILE=str(self.tmp), FCPM_BIRTH_FILE="1",
                    FCPM_BIRTH_HELM="http://127.0.0.1:9")                # nothing answers: never this machine's helm
        self.assertIn("wears no job", keys("birth", FCPM_WEARS="", **home).stderr)
        first = keys("birth", FCPM_WEARS="editing-bay-2", **home)
        pub = (self.tmp / ".ssh" / "fcpm-editing-bay-2.pub").read_text().strip()
        self.assertTrue(pub.startswith("ssh-ed25519 ") and " fcpm editing-bay-2 " in pub, pub)
        self.assertIn(pub, first.stdout)
        self.assertNotIn("PRIVATE KEY", first.stdout)
        self.assertEqual(first.returncode, 1)
        self.assertIn("NOT in the keychain: this machine's helm", first.stdout)
        again = keys("birth", FCPM_WEARS="editing-bay-2", **home)
        self.assertNotIn("keys: made", again.stdout)                      # once: a second run shows the same key
        self.assertIn(pub, again.stdout)
        (self.tmp / ".ssh" / "fcpm-editing-bay-2").unlink()
        self.assertIn("private half is not", keys("birth", FCPM_WEARS="editing-bay-2", **home).stderr)

    def helm(self, answers):
        """A helm that keeps every POST /drop as `n<count>` and answers GET /drop/<name> from answers[name]."""
        kept = []

        class Helm(http.server.BaseHTTPRequestHandler):
            def send(self, said):
                body = json.dumps(said).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                kept.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send({"kept": "n%d" % len(kept)})

            def do_GET(self):
                said = answers.get(self.path.rsplit("/", 1)[-1], [{"state": None}])
                self.send(said.pop(0) if len(said) > 1 else said[0])

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Helm)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return "http://127.0.0.1:%d" % server.server_port, kept

    def test_birth_ends_with_its_key_in_the_keychain(self):
        keystore, _ = self.helm({"far1": [{"state": "inbox", "why": ""},
                                          {"state": "applied", "why": "in the keychain: editing-bay-2's key from BAY2 (birth editing-bay-2 sealed)"}],
                                 "far2": [{"state": "held", "why": "job: 'editing-bay-2' is no profile in machines/"}]})
        own, kept = self.helm({"n1": [{"state": "routed", "why": "to digitization's helm, kept there as far1"}],
                               "n2": [{"state": "routed", "why": "to digitization's helm, kept there as far2"}]})
        home = dict(HOME=str(self.tmp), USERPROFILE=str(self.tmp), FCPM_BIRTH_FILE="1", FCPM_WEARS="editing-bay-2",
                    FCPM_BIRTH_HELM=own, FCPM_BIRTH_WAIT="0.2",
                    FCPM_BIRTH_HELMS=json.dumps({"digitization": {"at": keystore, "holds": ["wizard:keys+birth"]}}))
        first = keys("birth", **home)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertIn("In the keychain: editing-bay-2's key from BAY2", first.stdout)
        pub = (self.tmp / ".ssh" / "fcpm-editing-bay-2.pub").read_text().strip()
        [sent] = kept
        self.assertEqual((sent["schema"], sent["wizard"], sent["job"], sent["key"]),
                         ("fcpm.reply/v0", "wizard:keys+birth", "editing-bay-2", pub))
        self.assertIn("In the keychain already", keys("birth", **home).stdout)
        self.assertEqual(len(kept), 1)                                # once it is there, nothing is sent again
        (self.tmp / ".ssh" / "fcpm-editing-bay-2.keychain").unlink()
        turned = keys("birth", **home)
        self.assertEqual(turned.returncode, 1)
        self.assertIn("NOT in the keychain: the keystore's helm turned it away: job:", turned.stdout)


if __name__ == "__main__":
    unittest.main()
