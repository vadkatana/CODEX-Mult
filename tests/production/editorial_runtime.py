"""Run from setup-studio-v2.ps1 after isolated installation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.production import editorial


class Runtime(unittest.TestCase):
    def test_isolated(self):
        before = sys.path.copy()
        o = editorial.runtime()
        t = o.schema.Timeline(name="Камера")
        t.tracks.append(o.schema.Track())
        t.tracks[0].append(o.schema.Gap(duration=o.opentime.RationalTime(301, 30)))
        restored = o.adapters.read_from_string(o.adapters.write_to_string(t, "otio_json"), "otio_json")
        self.assertEqual(restored.name, t.name)
        self.assertEqual(restored.duration().value, 301)
        self.assertEqual(restored.duration().rate, 30)
        self.assertEqual(before, sys.path)

    def test_missing(self):
        with patch.object(editorial, "WHEELS", Path(__file__)):
            with self.assertRaisesRegex(RuntimeError, "setup-studio-v2"):
                editorial.runtime()


if __name__ == "__main__":
    unittest.main()
