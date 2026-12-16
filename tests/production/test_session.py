"""Private state and recovery contracts. Does not launch Blender."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import session as qa


class Session(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.job = root / "private"
        self.src = root / "input.blend"
        self.src.write_bytes(b"test hash only")
        self.contract = root / "contract.json"
        qa.write(self.contract, {})
        qa.initialize(self.job, self.src, self.contract, "standard", 5, 0)

    def test_hash_and_history(self):
        first = qa.checkpoint(self.job, "old", "check", [self.src])
        second = qa.checkpoint(self.job, "new", "review", [self.src])
        self.assertEqual(len(list((self.job / "snapshots").iterdir())), 1)
        self.assertEqual(qa.status(self.job)["checkpoint"], second)
        self.assertEqual(qa.read(self.job / "events/00000002.json"), first)
        self.src.write_bytes(b"modified")
        self.assertEqual(qa.status(self.job)["changed"], ["scene"])
        with self.assertRaisesRegex(ValueError, "changed"):
            qa.run(self.job, "unavailable")
        self.assertEqual(qa.status(self.job)["last"]["stage"], "blocked")
        self.assertEqual(qa.status(self.job)["checkpoint"], second)

    def test_snapshot_corruption(self):
        qa.checkpoint(self.job, "old", "check", [self.src])
        next((self.job / "snapshots").iterdir()).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            qa.status(self.job)
        self.assertEqual(self.src.read_bytes(), b"test hash only")

    def test_contract_change(self):
        qa.write(self.contract, {"roots": ["other"]})
        with self.assertRaisesRegex(ValueError, "changed"):
            qa.run(self.job, "unavailable")

    def test_driver_change(self):
        with patch.object(qa, "HERE", self.job):
            self.assertIn("quality.py", qa.status(self.job)["changed"])
            with self.assertRaisesRegex(ValueError, "drivers changed"):
                qa.run(self.job, "unavailable")

    def test_stop(self):
        (self.job / "STOP").touch()
        with self.assertRaises(InterruptedError):
            qa.run(self.job, "unavailable")
        self.assertEqual(qa.status(self.job)["last"]["stage"], "blocked")

    def test_low_space(self):
        with patch("shutil.disk_usage") as disk:
            disk.return_value.free = 10
            with self.assertRaises(OSError):
                qa.checkpoint(self.job, "paused", "space", [self.src])
            self.assertFalse(list((self.job / "snapshots").iterdir()))

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            qa.initialize(self.job, self.src, self.contract, "standard", 5, 0)


if __name__ == "__main__":
    unittest.main()
