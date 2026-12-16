"""Synthetic contact cues, consistent camera and frame-accurate sample counts."""

import tempfile
import unittest
import wave
from pathlib import Path
from engine.movement import review
from engine.production import arrange


class PairTest(unittest.TestCase):
    def test_incompatible_pairs(self):
        row = dict(camera="aa", frames=30, shoes={"one": {}})
        review.verify(row, row)
        for change in (dict(camera="bb"), dict(frames=31), dict(shoes={"other": {}})):
            with self.assertRaises(ValueError):
                review.verify(row, dict(row, **change))

    def test_contact_frame(self):
        contact = dict(at=26, hold=2, sound="cloth", intensity=0.6)
        take = dict(frames=[None] * 40, events=[(26, "Parry")], performance=dict(contacts=[contact]))
        config = review.score("exchange", take)
        self.assertEqual(config["cues"][-1][1:3], ["cloth", 26])
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "audio"
            arrange.arrange(config, out)
            with wave.open(str(out / "mix.wav"), "rb") as wav:
                self.assertEqual(wav.getnframes(), 40 * 1600)
                self.assertEqual(wav.getframerate(), 48000)
                self.assertFalse(any(wav.readframes(19 * 1600)))
                self.assertTrue(any(wav.readframes(7 * 1600)))

    def test_steps(self):
        for name, n, count in [("walk", 98, 5), ("brake", 114, 6)]:
            config = review.score(name, dict(frames=[None] * n, performance=dict(contacts=[])))
            steps = [cue[2] for cue in config["cues"] if cue[1] == "shoe"]
            self.assertEqual(len(steps), count)
            self.assertTrue(all(0 < x <= n for x in steps))
