"""Non-vocal stem rendering, timing, silence and repeatability."""
import json
from pathlib import Path
import tempfile
import sys
import unittest
import wave
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production.arrange import arrange, SPF, RATE


class Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp")))
        self.data = {"frames": 901, "seed": 2,
                     "cues": [["music", "bow", 1, 21, 220, .2, 0],
                              ["music", "felt", 4, 37, 440, .2, .3],
                              ["steps", "shoe", 881, 21, 100, .2, -.3]],
                     "silence": {"music": [[16, 20]]}}

    def test_long_form(self):
        out = self.root / "take"
        arrange(self.data, out)
        self.assertEqual(self.data, json.loads((out / "cues.json").read_text()))
        arrays = {}
        for stem in ("steps", "music", "mix"):
            with wave.open(str(out / (stem + ".wav"))) as f:
                self.assertEqual(f.getparams()[:4], (2, 2, RATE, 901 * SPF))
                arrays[stem] = np.frombuffer(f.readframes(901 * SPF), "<i2").astype("i4").reshape(-1, 2)
        self.assertLessEqual(abs(arrays["steps"] + arrays["music"] - arrays["mix"]).max(), 1)
        self.assertFalse(arrays["mix"][15*SPF:20*SPF].any())
        self.assertTrue(arrays["steps"][880*SPF:].any())
        self.assertFalse(arrays["steps"][:880*SPF].any())
        with self.assertRaises(FileExistsError):
            arrange(self.data, out)
        arrange(self.data, self.root / "another")
        self.assertEqual((out / "mix.wav").read_bytes(), (self.root / "another/mix.wav").read_bytes())

    def test_failed_synthesis(self):
        folder = self.root / "interrupted"
        with patch("engine.production.arrange.timbre", side_effect=ValueError("synthesis")):
            with self.assertRaisesRegex(ValueError, "synthesis"):
                arrange(self.data, folder)
        self.assertEqual(list(folder.iterdir()), [])

    def test_invalid(self):
        for cue in [["music", "bow", 880, 23, 100, .3, 0],
                    ["dialogue", "shoe", 3, 7, 100, .2, 0],
                    ["music", "speech", 1, 4, 1, 1, 1]]:
            with self.assertRaises(ValueError):
                arrange(dict(frames=901, cues=[cue]), self.root / cue[1])


if __name__ == "__main__":
    unittest.main()
