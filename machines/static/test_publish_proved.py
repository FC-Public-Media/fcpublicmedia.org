"""A `proved: true` site is published at the newest commit on main whose tree has a good, passed proof."""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import proof  # noqa: E402
import publish  # noqa: E402

REPO = "FC-Public-Media/example"
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
           GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def sh(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


class Proved(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        os.environ.update({k: ENV[k] for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")})
        self.root = self.t / "root"
        (self.root / "machines/origin").mkdir(parents=True)
        (self.root / "machines/dj").mkdir(parents=True)
        sh("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "dj", "-f", str(self.t / "dj"))
        key = (self.t / "dj.pub").read_text().split()[:2]
        (self.root / "machines/origin/KEYHOLDERS").write_text("machine dj %s %s 2026-11-30\n" % tuple(key))
        (self.root / "machines/dj/proves").write_text("%s .checks\n" % REPO)
        origin = self.t / "origin" / (REPO + ".git")
        sh("git", "init", "-q", "--bare", "-b", "main", str(origin))
        self.work = self.t / "work"
        sh("git", "init", "-q", "-b", "main", str(self.work))
        sh("git", "remote", "add", "origin", str(origin), cwd=self.work)
        self.mirror = self.t / "mirror.git"
        publish.ORIGIN_URL = str(self.t / "origin")
        publish.CACHE = self.t / "cache"
        proof.KEY = self.t / "dj"

    def commit(self, words):
        (self.work / "board.yml").write_text(words)
        sh("git", "add", "-A", cwd=self.work)
        sh("git", "commit", "-qm", words, cwd=self.work)
        sh("git", "push", "-q", "origin", "main", cwd=self.work)
        if not self.mirror.exists():
            sh("git", "clone", "-q", "--bare", str(self.t / "origin" / (REPO + ".git")), str(self.mirror))
        return sh("git", "rev-parse", "--short", "HEAD", cwd=self.work), sh("git", "rev-parse", "HEAD^{tree}", cwd=self.work)

    def prove(self, tree, result="passed 1 of 1", when="2026-11-30T00:00:00Z"):
        s = "\n".join([proof.FORMAT, "repo " + REPO, "tree " + tree, "by dj, here",
                       "step 1 passed 1.0s exit 0 sha256 0 0B one", "result " + result]) + "\n"
        proof.keep(REPO, self.mirror, tree, s + proof.sign(s), {}, when)

    def rev(self):
        publish.export_rev(REPO)
        return publish.proved_rev(REPO, self.root)

    def test_nothing_proved_publishes_nothing(self):
        self.commit("a")
        self.assertIsNone(self.rev())

    def test_the_newest_passed_commit_not_the_newest_commit(self):
        a, ta = self.commit("a")
        b, tb = self.commit("b")
        self.prove(ta)
        self.assertEqual(self.rev(), a)
        self.prove(tb, when="2026-11-30T00:05:00Z")
        self.assertEqual(self.rev(), b)

    def test_a_failed_proof_keeps_the_one_before(self):
        a, ta = self.commit("a")
        self.prove(ta)
        b, tb = self.commit("b")
        self.prove(tb, "failed at step 1, 0 of 1 passed", "2026-11-30T00:05:00Z")
        self.assertEqual(self.rev(), a)


if __name__ == "__main__":
    unittest.main()
