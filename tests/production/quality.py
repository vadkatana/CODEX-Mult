"""Synthetic tests only. No project assets, network, GPU or TTS provider required."""

from pathlib import Path
import copy
import json
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine.production import captions, quality, pack, run  # noqa: E402
from contracts import fixture  # noqa: E402


def png(raw=b"\x00abc"):
    def part(tag, content):
        return (
            struct.pack(">I", len(content)) + tag + content + struct.pack(">I", zlib.crc32(tag + content))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + part(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + part(b"IDAT", zlib.compress(raw))
        + part(b"IEND", b"")
    )


class Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp")))
        self.src = self.work / "Demo"
        style = fixture(self.src)
        style["voices"] = False
        self.data = pack.compile_pack(self.src, style)

    def test_intervals(self):
        self.assertEqual(quality.frames("3,5-8,6", 3, 10), [3, 5, 6, 7, 8])
        for bad in ["0", "3-2", "1-901", "5,5001"]:
            with self.assertRaises(ValueError):
                quality.frames(bad, 1, 5000)

    def test_integrity(self):
        p = self.work / "a.png"
        p.write_bytes(png())
        self.assertTrue(quality.valid(p, (1, 1)))
        self.assertFalse(quality.valid(p))
        for bad in [
            png()[:-1],
            png() + b"junk",
            png(b"\x06abc"),
            png(b"\0"),
            png()[:45] + b"FAIL" + png()[49:],
        ]:
            p.write_bytes(bad)
            self.assertFalse(quality.valid(p, (1, 1)))

    def test_no_cache_mixing(self):
        out = self.work / "cache"
        for _ in range(2):
            quality.prepare(out, {"source": "A", "samples": 16})
        for key in [{"source": "B", "samples": 16}, {"source": "A", "samples": 8}]:
            with self.assertRaises(ValueError):
                quality.prepare(out, key)

    def test_reserve(self):
        with patch.object(quality.shutil, "disk_usage") as disk:
            disk.return_value.free = 2**30
            with self.assertRaises(OSError):
                quality.guard(self.work)

    def test_caption_remap(self):
        spans = list(captions.spans(self.data, [46, 47, 48, 85, 86, 87, 46]))
        self.assertEqual([(a, b) for a, b, _ in spans], [(1, 3), (4, 6)])
        self.assertIn("за кадром", spans[1][2][0][0])
        base = self.work / "clip"
        self.assertTrue(captions.write(self.data, [48, 49], base))
        self.assertIn("00:00:00,067", base.with_suffix(".srt").read_text(encoding="utf8"))
        self.assertNotIn("{", captions.escaped(r"{\pos(1,2)}"))
        self.assertEqual(captions.stamp(26, 100), "0:00:00.86")

    def test_instrumental(self):
        before = copy.deepcopy(self.data)
        silent = captions.music_only(self.data["story"])
        self.assertEqual(self.data, before)
        self.assertEqual(pack.api.contract.lines(silent), [])
        self.assertEqual(pack.api.validate(silent), 120)
        silent["scenes"][0]["audio"].append({"type": "wav"})
        with self.assertRaises(ValueError):
            captions.music_only(silent)

    def test_no_speaker(self):
        for row in self.data["shots"]:
            row["staging"] = {"test": True}
        pack.api.save(self.work / "pack.json", self.data)
        with (
            patch.object(pack.api, "validate_project") as validate,
            patch.object(pack.api, "child") as child,
            patch.object(run, "make"),
        ):
            run.execute(self.work, "fullhd")
        self.assertFalse(pack.api.contract.lines(validate.call_args.args[0]))
        self.assertEqual(child.call_count, 1)
        self.assertEqual(child.call_args.args[0][2].name, "mix.py")
        self.assertEqual(json.loads((self.work / "speech.json").read_text()), [])

    def test_reject_bad_voice_option(self):
        with self.assertRaises(ValueError):
            pack.compile_pack(self.src, {"voices": "false"})


if __name__ == "__main__":
    unittest.main()
