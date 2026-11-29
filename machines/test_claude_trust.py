#!/usr/bin/env python3
"""machines/claude-trust: a folder trusted as accepting its dialog would, the rest of the config kept."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

TRUST = pathlib.Path(__file__).resolve().parent / "claude-trust"


class Trust(unittest.TestCase):
    def test_trusts_and_keeps_everything_else(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = pathlib.Path(t) / ".claude.json"
            cfg.write_text(json.dumps({"oauthAccount": {"x": 1}, "projects": {"/old": {"hasTrustDialogAccepted": True,
                                                                                         "allowedTools": ["a"]}}}))
            env = dict(os.environ, FCPM_CLAUDE_JSON=str(cfg))
            folder = os.path.join(t, "code", "fcpublicmedia.org")
            first = subprocess.run([sys.executable, str(TRUST), folder], env=env, capture_output=True, text=True)
            self.assertTrue(first.stdout.startswith("trusted /"), first.stdout + first.stderr)
            data = json.loads(cfg.read_text())
            self.assertIs(data["projects"][folder]["hasTrustDialogAccepted"], True)
            self.assertEqual(data["projects"]["/old"], {"hasTrustDialogAccepted": True, "allowedTools": ["a"]})
            self.assertEqual(data["oauthAccount"], {"x": 1})
            again = subprocess.run([sys.executable, str(TRUST), folder], env=env, capture_output=True, text=True)
            self.assertTrue(again.stdout.startswith("trusted already"), again.stdout)


if __name__ == "__main__":
    unittest.main()
