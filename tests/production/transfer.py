"""Private hand-off tests. No production pack, Blender, network or speech required."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from contracts import fixture
from scripts.production_transfer import handoff as h


class Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp"))).resolve()
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.spec = dict(pack="Demo_EP02_SC03", parts=[[1, 45], [1, 120]])
        folder = self.root / "production" / self.spec["pack"]
        folder.parent.mkdir()
        style = fixture(folder)
        self.put("production/direction/demo_ep02_sc03.json", json.dumps(style).encode())
        self.model = self.put("projects/.production/art/Demo_v2/Actor_v2.blend")
        self.scene = self.put("projects/.production/art/Demo_ultra/Opening.ULTRA.16.blend")

    def put(self, name, data=b"fixture"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_inventory(self):
        for name in ("Actor_v1.blend", "Actor_v2.blend1", "cache/file.png", "old/shot.json",
                     "clips.mp4", "credentials.json", "render/file.blend", "backup/scene.blend",
                     "draft.blend", "not-a-model.exe"):
            self.put("projects/.production/art/Demo_v2/" + name)
        for i in range(5):
            self.put(f"production/Demo_EP02_SC03/Output_{i:06}.png")
        self.put("projects/.production/art/Demo_ultra/Opening.ULTRA.32.blend")
        folder = "production/library/Demo.Host/"
        key = hashlib.sha256(b"fixture").hexdigest()
        self.put(folder + "design.json", json.dumps(dict(approved_model=key)).encode())
        approved = self.put(folder + "models/" + key + ".blend")
        self.put(folder + "models/" + "a"*64 + ".blend")
        with patch.object(h, "executable", return_value=None):
            data = h.Collection(self.root, self.spec, self.root)
            data.discover()
        self.assertEqual(data.missing, ["Blender недоступен. Проверка связей не выполнена."])
        self.assertEqual(data.timeline, [["Open", 1, 45], ["Reply", 46, 120]])
        self.assertEqual(set(data.pending), {self.scene, self.model, approved})
        self.assertEqual(len(data.files), 9)
        self.assertFalse(data.add(self.root / "../missing.png", "test", dependency=True))
        self.assertFalse(data.add(self.put("tools/temp.png"), "test", dependency=True))

    def test_link(self):
        alias = self.root / "assets"
        try:
            alias.symlink_to(self.model.parent, target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertFalse(h.safe(self.root, alias / self.model.name))

    def test_partial(self):
        with patch.object(h, "executable", return_value=None), patch.object(os, "startfile", create=True):
            out, status = h.collect(self.root, dict(self.spec, parts=[[2, 119]]))
        self.assertEqual(status, "INCOMPLETE")
        self.assertIn("119", (out / "REPORT.txt").read_text(encoding="utf-8-sig"))
        self.assertTrue((out / "PARTS_INCOMPLETE").is_dir())

    def test_roundtrip(self):
        # Exceed the actual limit, including ZIP header bytes.
        source = self.root / "private.zip"
        data = os.urandom(h.LIMIT)
        manifest = {"files": {"file": {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}}}
        with zipfile.ZipFile(source, "x") as z:
            z.writestr("HANDOFF.json", json.dumps(manifest))
            z.writestr("file", data)
        dest = self.root / "parts"
        expected = h.split(source, dest)
        parts = sorted(dest.iterdir())
        self.assertEqual(len(parts), 2)
        self.assertLessEqual(max(part.stat().st_size for part in parts), h.LIMIT)
        target = self.root / "joined.zip"
        self.assertEqual(h.join(dest, target), expected)
        self.assertEqual(h.sha(target), h.sha(source))
        with self.assertRaises(FileExistsError):
            h.join(dest, target)
        moved = parts[0].rename(self.root / "outside")
        with self.assertRaises(ValueError):
            h.join(dest)
        moved.rename(parts[0])
        with self.assertRaises(ValueError):
            h.join(dest, expected="wrong")
        with parts[1].open("r+b") as f:
            f.seek(0)
            f.write(b"BAD!")
        with self.assertRaises(zipfile.BadZipFile):
            h.join(dest)


if __name__ == "__main__":
    unittest.main()
