"""Portable QA tests. No scene assets, Blender, video or network required."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import inspection as qa
from engine.production import quality, review


class Inspection(unittest.TestCase):
    def setUp(self):
        self.data = dict(
            first=1,
            last=780,
            scene_sha256="X",
            fps=30,
            shots=[dict(id="A", first=1, last=300), dict(id="B", first=301, last=780)],
            issues=[dict(frame=f) for f in (1, 300, 300, 301, 780)],
        )

    def test_contract(self):
        for cfg in [
            dict(shots=[]),
            dict(shots=[dict(id="x", first=1, last=779)]),
            dict(units_per_meter=float("nan")),
            dict(roots=["x", "x"]),
            dict(visibility=[dict(first=1, last=3, visible=1, object="x")]),
            dict(allowed=[dict(first=1, last=1, meshes=["x", "x"])]),
            dict(contacts=[dict(id="a", probe="p", target="t", first=1, last=2, min_mm=4, max_mm=2)]),
            dict(deformations=[dict(first=10, last=18, vertex=0, object="a", reference=11, min_mm=1)]),
        ]:
            with self.assertRaises(ValueError):
                qa.validate(cfg, 1, 780)

    def test_cut_boundaries(self):
        result = qa.excerpts(self.data, 1)
        self.assertEqual(result["frames"], [1, 2, 299, 300, 301, 302, 779, 780])
        self.assertEqual(result["samples"]["attention"], [[1, 1, 2], [1, 299, 300], [2, 1, 2], [2, 479, 480]])
        self.assertEqual(qa.excerpts(self.data, 6, 2)["missed"], [301, 780])
        self.assertEqual(qa.excerpts(dict(self.data, issues=[]), 1)["frames"], [300, 301, 302])

    def test_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with patch("shutil.disk_usage") as disk:
                disk.return_value.free = 10
                result = qa.plan(self.data, out)
                self.assertFalse(result["space_ok"])
                self.assertFalse(list(out.iterdir()))
            folder = out / "standard"
            folder.mkdir()
            frame = folder / "000001.png"
            frame.write_bytes(b"partial")
            with self.assertRaises(ValueError):
                qa.plan(self.data, out)
            meta = folder / "source.json"
            meta.write_text(json.dumps(dict(source="X", size=[1280, 720], samples=8, fps=30)))
            pack = dict(shots=[dict(id="One", first=1, last=780, frames=780)])
            result = qa.plan(self.data, out, pack=pack)
            self.assertIn(1, result["pending"])
            self.assertEqual(frame.read_bytes(), b"partial")
            self.assertEqual(quality.frames(result["frame_spec"], 1, 780), result["frames"])
            (out / "review.json").write_text(json.dumps(result["samples"]))
            self.assertEqual(review.samples(out, pack)["attention"], result["frames"])
            with self.assertRaises(ValueError):
                qa.plan(dict(self.data, scene_sha256="Y"), out)


if __name__ == "__main__":
    unittest.main()
