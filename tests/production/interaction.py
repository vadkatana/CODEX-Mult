import sys
import tempfile
import unittest
import wave
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from engine.production import interaction as pair, arrange


class Contacts(unittest.TestCase):
    def setUp(self):
        self.event = dict(hands={"b":"R", "a":"L"}, at=16, hold=4, point=[0, -.19, 1.24], sound="cloth")
        self.rule = dict(contacts=[self.event])
        self.pack = dict(shots=[dict(first=61, last=100, frames=40, staging=self.rule)])

    def test_conflicts(self):
        for bad in (dict(at=5), dict(hold=32), dict(point=[0,0,float("nan")]),
                    dict(hands={"b":"L","x":"R"}), dict(hands={"a":"R"}), dict(sound="invalid")):
            with self.assertRaises(ValueError):
                pair.validate(dict(contacts=[dict(self.event, **bad)]), {"a","b"}, 40)
        for override in (dict(performance={"a":{"hand.L":[]}}), dict(pair=["a","b",12]),
                         dict(contacts=[self.event]*2)):
            with self.assertRaises(ValueError):
                pair.validate(dict(self.rule, **override), {"a","b"}, 40)

    def test_both_hands(self):
        pair.validate(self.rule, {"a","b"}, 40)
        for k in ("a","b"):
            weights = [pair.pose(self.event, k, f)[1] for f in range(6,32)]
            self.assertEqual(weights[0], 0)
            self.assertEqual(weights[-1], 0)
            self.assertEqual(weights[10:14], [1]*4)
            self.assertTrue(0 < weights[8] < 1)

    def test_rotated_block(self):
        cast = {"a":[1,2,0,180], "b":[1,3,0,0]}
        event = dict(self.event, point=[1,2.5,1.3], spacing_mm=120, arc_mm=50)
        pair.validate(dict(contacts=[event]), cast, 40)
        for k, y in (("a",2.44), ("b",2.56)):
            for frame in range(16,20):
                target, gain = pair.trajectory(event, cast, k, frame, 1)
                self.assertEqual(target, [1,y,1.3])
                self.assertEqual(gain, 1)
            for frame in (6,31):
                self.assertEqual(pair.trajectory(event, cast, k, frame, 0)[1], 0)
        for patch in (dict(spacing_mm=-1), dict(arc_mm=201), dict(spacing_mm=True),
                      dict(arc_mm=float("nan"))):
            with self.assertRaises(ValueError):
                pair.validate(dict(contacts=[event | patch]), cast, 40)

    def test_sync(self):
        (root / "temp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root / "temp") as temp:
            config = dict(frames=100, cues=[])
            data = arrange.with_contacts(config, self.pack)
            folder = Path(temp)/"mix"
            arrange.arrange(data, folder)
            self.assertFalse(config["cues"])
            with wave.open(str(folder / "impacts.wav")) as audio:
                self.assertFalse(any(audio.readframes(75 * arrange.SPF)))
                self.assertTrue(any(audio.readframes(arrange.SPF)))
            with self.assertRaises(ValueError):
                arrange.with_contacts(dict(config, frames=99), self.pack)


if __name__ == "__main__":
    unittest.main()
