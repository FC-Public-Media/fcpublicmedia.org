#!/usr/bin/env python3
"""machines/production/image.py without the card: the pins, an order's checks, the file checks, the seal."""
import datetime
import hashlib
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import image  # noqa: E402

NOW = datetime.datetime(2026, 11, 29, 12, 0, 0, tzinfo=datetime.timezone.utc)


class Pins(unittest.TestCase):
    def test_every_model_is_pinned(self):
        models = image.spread()
        self.assertTrue(models)
        for name, m in models.items():
            self.assertEqual(m["model"], name)
            self.assertRegex(m["revision"], r"^[0-9a-f]{40}$")
            self.assertEqual(m["size"], sum(f["size"] for f in m["files"]))
            self.assertIn("model_index.json", [f["path"] for f in m["files"]])
            for f in m["files"]:
                self.assertEqual(len({"sha256", "git"} & set(f)), 1, f["path"])


class Orders(unittest.TestCase):
    models = {"a": {}, "b": {}}

    def order(self, **fields):
        return image.order_from(fields, self.models, ["b"], now=NOW)

    def test_defaults(self):
        o = self.order(prompt=" a lamp ", seed=7)
        self.assertEqual((o["prompt"], o["model"], o["shots"], o["seed"], o["size"]), ("a lamp", "b", 1, 7, "1024x1024"))
        self.assertTrue(o["id"].startswith("20261129-120000-"))
        self.assertEqual(o["id"], self.order(prompt="a lamp", seed=7)["id"])

    def test_a_seed_is_always_kept(self):
        self.assertIsInstance(self.order(prompt="x")["seed"], int)

    def test_refusals(self):
        for fields in ({}, {"prompt": "x", "model": "c"}, {"prompt": "x", "shots": 0},
                       {"prompt": "x", "shots": image.MAX_SHOTS + 1}, {"prompt": "x", "size": "1000x1024"},
                       {"prompt": "x", "size": "256x256"}, {"prompt": "x", "id": "../up"}):
            with self.assertRaises(ValueError, msg=fields):
                self.order(**fields)

    def test_nothing_placed_and_none_named(self):
        with self.assertRaises(ValueError):
            image.order_from({"prompt": "x"}, self.models, [], now=NOW)


class Files(unittest.TestCase):
    def test_check_and_seal(self):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            (d / "w").mkdir()
            (d / "w" / "big.bin").write_bytes(b"weights")
            (d / "small.json").write_bytes(b"{}\n")
            model = {"files": [
                {"path": "w/big.bin", "size": 7, "sha256": hashlib.sha256(b"weights").hexdigest()},
                {"path": "small.json", "size": 3, "git": hashlib.sha1(b"blob 3\0{}\n").hexdigest()}]}
            self.assertEqual(image.check(model, d, deep=True), [])
            (d / "w" / "big.bin").write_bytes(b"weighty")
            self.assertEqual(image.check(model, d, deep=False), [])
            self.assertEqual(len(image.check(model, d, deep=True)), 1)
            (d / "small.json").unlink()
            self.assertIn("small.json: missing", image.check(model, d, deep=False))

            image.seal(d)
            lines = (d / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
            self.assertEqual([re.sub(r"^[0-9a-f]{64}  ", "", x) for x in lines], ["w/big.bin"])


if __name__ == "__main__":
    unittest.main()
