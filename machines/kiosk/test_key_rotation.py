#!/usr/bin/env python3
"""A born job's new key is asked for as a merge (replies.ask_rotation, open_prs), never made: a branch on the origin
changes its KEYHOLDERS line, and its pull request opens once that branch is on GitHub."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import replies  # noqa: E402

OLD = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAbnnl8hHoRAgfdZlABmQPfdvuLDbfxQjumNfCupdHkw"
NEW = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFH+qRqGtHSJs4bTDOHkA6z2nu2XC9PFFSYrOhwqbvME"


def git(*args, cwd=None):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Rotation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = pathlib.Path(self.tmp.name)
        self.origin = t / "origin.git"
        git("init", "-q", "--bare", "-b", "main", str(self.origin))
        root = t / "checkout"
        git("init", "-q", "-b", "main", str(root))
        (root / "machines/origin").mkdir(parents=True)
        (root / "machines/origin/KEYHOLDERS").write_text("# office holder key since\nworkstation   production    %s  2026-11-17\n" % OLD)
        git("add", "-A", cwd=root)
        git("commit", "-qm", "keys", cwd=root)
        git("remote", "add", "origin", str(self.origin), cwd=root)
        git("remote", "add", "github", "https://github.com/Owner/repo.git", cwd=root)
        git("push", "-q", "origin", "main", cwd=root)
        git("config", "user.name", "T", cwd=root)
        git("config", "user.email", "t@t", cwd=root)
        self.was = (replies.ROOT, replies.STATE, os.environ.get("PATH"))
        replies.ROOT, replies.STATE = root, t / "state"
        replies.STATE.mkdir()
        # GitHub, as gh answers: a branch is there once named in carried/, and a pull request is made.
        self.carried = t / "carried"
        self.carried.mkdir()
        bin_ = t / "bin"
        bin_.mkdir()
        (bin_ / "gh").write_text('#!/bin/sh\nif [ "$1" = api ]; then b=$(echo "$2" | sed "s|.*/branches/||"); '
                                 'f="%s/$(echo "$b" | tr / _)"; [ -f "$f" ] && cat "$f" && exit 0; exit 1; fi\n'
                                 'echo "https://github.com/Owner/repo/pull/9"\n' % self.carried)
        (bin_ / "gh").chmod(0o755)
        os.environ["PATH"] = "%s%s%s" % (bin_, os.pathsep, os.environ["PATH"])

    def tearDown(self):
        replies.ROOT, replies.STATE, path = self.was
        os.environ["PATH"] = path
        self.tmp.cleanup()

    def test_a_new_key_is_asked_for_and_its_pull_request_opens_once_carried(self):
        branch = replies.ask_rotation("production", NEW + " fcpm production BAY1", "BAY1")
        self.assertTrue(branch.startswith("keys/production-"), branch)
        keys = git("--git-dir", str(self.origin), "show", "%s:machines/origin/KEYHOLDERS" % branch)
        self.assertIn("production    %s" % NEW, keys)
        self.assertNotIn(OLD, keys)
        self.assertIn("# office holder key since", keys)
        self.assertEqual(git("--git-dir", str(self.origin), "rev-parse", "main:machines/origin/KEYHOLDERS"),
                         git("--git-dir", str(self.origin), "rev-parse", "%s~1:machines/origin/KEYHOLDERS" % branch))
        self.assertEqual(replies.ask_rotation("production", NEW, "BAY1"), branch, "asked again, the same branch")
        self.assertEqual(replies.open_prs(), [], "not carried yet: nothing opened")
        commit = json.loads(replies.prs_file().read_text())[branch]["commit"]
        (self.carried / branch.replace("/", "_")).write_text(commit + "\n")
        self.assertEqual(len(replies.open_prs()), 1)
        self.assertEqual(json.loads(replies.prs_file().read_text()), {})

    def test_a_refused_new_birth_becomes_the_request(self):
        asked = []
        was = (replies.keychain_put, replies.ask_rotation, replies.ROOT)
        replies.ROOT = was[2] if (was[2] / "machines/production/names").exists() else HERE.parents[1]
        def refused(*a):
            raise replies.Refused("production was born already with another key; a new one is a change of identity")
        replies.keychain_put = refused
        replies.ask_rotation = lambda job, key, host: asked.append((job, host)) or "keys/production-x"
        try:
            host = next(l.split()[2] for l in (replies.ROOT / "machines/production/names").read_text().splitlines()
                        if l.strip() and not l.startswith("#") and len(l.split()) == 3)
            said = replies.birth_reply({"job": "production", "host": host, "key": NEW}, {})
        finally:
            replies.keychain_put, replies.ask_rotation, replies.ROOT = was
        self.assertIsInstance(said, tuple)
        self.assertIn("waits on its merge", said[1])
        self.assertEqual(asked, [("production", host)])


if __name__ == "__main__":
    unittest.main()
