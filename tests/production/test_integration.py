"""Real, disposable Git repositories. No network or production data."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "setup"))
import integration as api


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "source tree"
        self.root.mkdir()
        self.target = self.root.parent / "integration tree"
        self.git("init", "-b", "local")
        self.git("config", "user.name", "QA")
        self.git("config", "user.email", "qa@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.base = self.commit("shared", "base")
        self.git("switch", "-c", "cloud")
        self.cloud = self.commit("shared", "cloud")
        self.git("switch", "local")
        self.head = self.commit("other", "local")
        pins = patch.multiple(api, BASE=self.base, QA=self.cloud)
        pins.start()
        self.addCleanup(pins.stop)

    def git(self, *args):
        return api.git(self.root, *args)

    def commit(self, name, data):
        (self.root / name).write_text(data)
        self.git("add", name)
        self.git("commit", "-m", "fixture")
        return self.git("rev-parse", "HEAD")

    def prepare(self):
        return api.prepare(self.root, self.cloud, "local", self.head, self.target)

    def test_isolation_and_restore(self):
        self.prepare()
        self.assertEqual((self.target / "shared").read_text(), "cloud")
        self.assertEqual((self.target / "other").read_text(), "local")
        self.assertEqual((self.root / "shared").read_text(), "base")
        api.rollback(self.target)
        self.assertEqual((self.target / "shared").read_text(), "base")
        self.assertEqual(self.git("branch", "--show-current"), "local")
        self.assertFalse(api.changes(self.root))

    def test_conflict(self):
        self.commit("shared", "conflict")
        report = api.check(self.root, self.cloud, "local")
        self.assertEqual(report["conflicts"], ["shared"])
        self.assertFalse(report["ready"])
        self.assertFalse(api.changes(self.root))

    def test_dirty_and_untracked(self):
        (self.root / "shared").write_text("dirty")
        self.git("add", "shared")
        (self.root / "new").write_text("preserve")
        report = api.check(self.root, self.cloud, "local")
        self.assertEqual(report["dirty_cloud_paths"], ["shared"])
        self.assertEqual(len(report["changes"]), 2)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.git("show", ":shared"), "dirty")

    def test_refuse_new_work(self):
        self.prepare()
        (self.target / "shared").write_text("new work")
        with self.assertRaises(ValueError):
            api.rollback(self.target)
        self.assertEqual((self.target / "shared").read_text(), "new work")

    def test_local_moved(self):
        self.commit("other", "new head")
        with self.assertRaisesRegex(ValueError, "moved"):
            self.prepare()
        self.assertFalse(self.target.exists())

    def test_ignored_work_blocks_rollback(self):
        self.prepare()
        (self.root / ".git/info/exclude").write_text("*.blend\n")
        scene = self.target / "new.blend"
        scene.write_bytes(b"fixture")
        with self.assertRaisesRegex(ValueError, "Keep new work"):
            api.rollback(self.target)
        self.assertEqual(scene.read_bytes(), b"fixture")

    def test_untracked_blocks_rollback(self):
        self.prepare()
        (self.target / "new").write_text("new work")
        with self.assertRaises(ValueError):
            api.rollback(self.target)
        self.assertEqual((self.target / "new").read_text(), "new work")


if __name__ == "__main__":
    unittest.main()
