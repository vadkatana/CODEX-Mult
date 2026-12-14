"""Exact edit boundaries, including split edits and cross-scene events."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fastapi.testclient import TestClient
from studio import adapter
from studio.api import app
from engine.production import editorial


class Timeline(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app, base_url="http://127.0.0.1", headers={"X-Toon-Studio": "1"})

    def test_api_without_wheels(self):
        raw = adapter.demo("tram_41")
        with patch.object(editorial, "WHEELS", Path(__file__)):
            result = self.c.post("/api/editorial", json={"story": raw}).raise_for_status().json()
            self.assertEqual(result["frames"], 300)
            self.assertNotIn(raw["scenes"][0]["dialogue"][0]["text"], str(result))
            self.assertEqual(self.c.post("/api/editorial?otio=true", json={"story": raw}).status_code, 503)
        self.assertEqual(self.c.post("/api/editorial", json={"story": adapter.demo("tram")}).status_code, 422)

    def test_gap(self):
        with self.assertRaises(ValueError):
            editorial.timeline(adapter.demo("animation_lab"), [{"first": 2, "last": 3, "scene": 2}])

    @unittest.skipUnless(editorial.WHEELS.is_dir(), "install setup-studio-v2.ps1")
    def test_roundtrip(self):
        raw = adapter.demo("animation_lab")
        sc = raw["scenes"][0]
        sc["cameras"] = [dict(at=1, type="wide", actor="max"),
                         dict(at=21, type="close", actor="max", cut="j_cut", frames=4)]
        self.assertGreater(len(raw["scenes"]), 1)
        plan = self.c.post("/api/editorial", json={"story": raw}).raise_for_status().json()
        self.assertEqual(plan["shots"][1]["first"], 25)
        data = self.c.post("/api/editorial?otio=true", json={"story": raw}).raise_for_status().json()
        out = editorial.runtime().adapters.read_from_string(data["content"], "otio_json")
        self.assertEqual(out.duration().value, plan["frames"])
        self.assertEqual(out.duration().rate, 30)
        t = out.tracks[0]
        for clip, shot in zip(t, plan["shots"], strict=True):
            self.assertEqual(clip.range_in_parent().start_time.value, shot["first"] - 1)
            self.assertEqual(clip.source_range.end_time_exclusive().value, shot["last"])
        for m, event in zip(t.markers, plan["events"], strict=True):
            self.assertEqual(m.marked_range.start_time.value, event["first"] - 1)
            self.assertEqual(m.marked_range.end_time_exclusive().value, event["last"])
        first = next(e for e in plan["events"] if e["scene"] == 2 and e["track"] == "actions")
        self.assertEqual(first["first"], sc["length"] + raw["scenes"][1]["actions"][0]["at"])


if __name__ == "__main__":
    unittest.main()
