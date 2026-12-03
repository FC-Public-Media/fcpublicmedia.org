"""Residency: every label declared whole, every crew line writing only declared labels, no script making up
a place of its own, and a label carried in from where it was."""
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import residency  # noqa: E402

import yaml  # noqa: E402

MADE_UP = re.compile(r"XDG_(STATE|CACHE|DATA|CONFIG)_HOME|home\(\)\s*/\s*[\"'](\.cache|fcpm)[\"']|[\"']\.local[\"']\s*/\s*[\"']state")


def code_files():
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "machines", "site/bin", "brand", "bin"],
                         capture_output=True, text=True, check=True).stdout
    for name in filter(None, out.split("\0")):
        p = ROOT / name
        if p.suffix == ".md" or p.name in ("residency.yml", "test_residency.py") or not p.is_file():
            continue
        try:
            yield name, p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


class Declared(unittest.TestCase):
    def test_every_label_is_whole(self):
        wants = yaml.safe_load((HERE / "residency.yml").read_text())["wants"]
        labels = [w["label"] for w in wants]
        self.assertEqual(len(labels), len(set(labels)), "a label declared twice")
        for w in wants:
            self.assertTrue(w.get("holds"), w["label"])
            self.assertIn(w.get("lifecycle"), ("durable", "transient"), w["label"])
            self.assertIn(w.get("disposition"), ("private", "on-request", "public"), w["label"])

    def test_crew_lines_write_only_declared_labels(self):
        labels = set(residency.places())
        for menu in HERE.glob("*.yml"):
            for svc in (yaml.safe_load(menu.read_text()) or {}).get("serves") or []:
                for w in svc.get("writes") or []:
                    self.assertIn(w, labels, f"{menu.name}: {svc['service']} writes {w}")

    def test_no_script_makes_up_a_place(self):
        old = [str(w).replace("~/", "", 1) for e in residency.places().values() for w in e.get("was") or []]
        found = []
        for name, text in code_files():
            for n, line in enumerate(text.splitlines(), 1):
                if MADE_UP.search(line) or any(o in line for o in old):
                    found.append(f"{name}:{n}: {line.strip()}")
        self.assertEqual(found, [], "ask residency.py for a label instead:\n" + "\n".join(found))


class Carried(unittest.TestCase):
    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp())
        self.env = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        subprocess.run(["rm", "-rf", str(self.home)])

    def test_a_folder_moves_in_and_its_old_path_still_answers(self):
        old = self.home / "fcpm" / "answers" / "program"
        old.mkdir(parents=True)
        (old / "a.json").write_text("{}")
        at = residency.place("answers")
        self.assertEqual(at, self.home / "code" / "residency" / "answers")
        self.assertTrue((at / "program" / "a.json").is_file())
        self.assertTrue((self.home / "fcpm" / "answers").is_symlink())
        self.assertTrue((self.home / "fcpm" / "answers" / "program" / "a.json").is_file())

    def test_files_move_into_their_label(self):
        state = self.home / ".local" / "state" / "fcpm"
        state.mkdir(parents=True)
        (state / "loudspeaker.log").write_text("heard\n")
        at = residency.place("logs")
        self.assertEqual((at / "loudspeaker.log").read_text(), "heard\n")
        self.assertEqual((state / "loudspeaker.log").read_text(), "heard\n")

    def test_private_is_made_private(self):
        self.assertEqual(oct(residency.place("answers").stat().st_mode & 0o777), "0o700")

    def test_two_copies_leave_the_old_one_where_it_is(self):
        (self.home / "fcpm" / "spread").mkdir(parents=True)
        (self.home / "code" / "residency" / "spread").mkdir(parents=True)
        residency.place("spread")
        self.assertFalse((self.home / "fcpm" / "spread").is_symlink())

    def test_an_undeclared_label_is_refused(self):
        with self.assertRaises(residency.NotProvided):
            residency.place("anywhere")


class Crew(unittest.TestCase):
    def test_the_crew_does_not_start_a_line_writing_an_undeclared_label(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"HOME": t}):
            import crew
            (pathlib.Path(t) / "services").write_text("good keep x\nbad keep x\n")
            menu = {"good": {"service": "good", "start": "true", "writes": ["answers"]},
                    "bad": {"service": "bad", "start": "true", "writes": ["somewhere"]}}
            with mock.patch.object(crew, "HERE", pathlib.Path(t).parent), mock.patch.object(crew, "menu", lambda s: menu):
                lines, bad = crew.order(pathlib.Path(t).name)
        self.assertEqual([l["name"] for l in lines], ["good"])
        self.assertIn("somewhere", bad[0])


if __name__ == "__main__":
    unittest.main()
