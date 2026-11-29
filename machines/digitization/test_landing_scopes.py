#!/usr/bin/env python3
"""landing-scopes against a landing and a library made here; nothing is pushed anywhere."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent

try:
    from PIL import Image
except ImportError:
    Image = None


def load(root, lib):
    os.environ["FCPM_POST_ROOT"], os.environ["FCPM_LIBRARY"] = str(root), str(lib)
    path = str(HERE / "landing-scopes")
    spec = importlib.util.spec_from_loader("landing_scopes", importlib.machinery.SourceFileLoader("landing_scopes", path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.library.lan = lambda gd: None
    m.library.transit = lambda wt: None
    return m


class Landing(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.t.name)
        self.root, self.lib = t / "post", t / "library"
        take = self.root / "lamp.0123abcd"
        (take / "1-image").mkdir(parents=True)
        (take / "route.json").write_text("{}")
        (take / "1-image" / "image.scopes").write_text("prompt.a lamp\nshot.01-7.seed.7\n")
        if Image:
            Image.new("RGB", (512, 512), (200, 30, 30)).save(take / "1-image" / "01-7.png")
        rows = [{"at": "2026-11-29T10:00:00-0700", "take": take.name, "item": i, "result": "kept", "bytes": 10,
                 "key": "production"} for i in ("route.json", "0-source", "1-image")]
        (self.root / ".receive.ndjson").write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.take = take
        self.m = load(self.root, self.lib)

    def tearDown(self):
        self.t.cleanup()

    def show(self, path):
        return subprocess.run(["git", "--git-dir", str(self.lib / ".git"), "show", f"retain/landing:{path}"],
                              capture_output=True, text=True).stdout

    def commits(self):
        return subprocess.run(["git", "--git-dir", str(self.lib / ".git"), "rev-list", "--count", "retain/landing"],
                              capture_output=True, text=True).stdout.strip()

    def test_a_take_comes_in_once(self):
        self.m.main([])
        self.assertEqual(self.show("lamp.0123abcd/image.scopes"), "prompt.a lamp\nshot.01-7.seed.7\n")
        self.assertIn("landed.2026-11-29", self.show("lamp.0123abcd/landing.scopes"))
        self.assertIn("landed.from.production", self.show("lamp.0123abcd/landing.scopes"))
        if Image:
            self.assertIn("shot.01-7.red.high", self.show("lamp.0123abcd/measure.scopes"))
        n = self.commits()
        self.m.main([])
        self.assertEqual(self.commits(), n)

    def test_a_makers_lines_are_never_rewritten(self):
        self.m.main([])
        (self.take / "1-image" / "image.scopes").write_text("prompt.something else\n")
        self.m.main([])
        self.assertEqual(self.show("lamp.0123abcd/image.scopes"), "prompt.a lamp\nshot.01-7.seed.7\n")

    def test_a_take_gone_from_the_landing_stays(self):
        self.m.main([])
        import shutil
        shutil.rmtree(self.take)
        self.m.main([])
        self.assertTrue(self.show("lamp.0123abcd/image.scopes"))

    def test_status_changes_nothing(self):
        self.m.main(["status"])
        self.assertFalse((self.lib / "landing").exists())


if __name__ == "__main__":
    unittest.main()
