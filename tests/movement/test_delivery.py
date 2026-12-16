"""Exercise the same file gates used for serial Blender recovery and export."""

import json
from pathlib import Path
import struct
import tempfile
import unittest
import wave
import zlib

from engine.movement import delivery, preview


def chunk(tag, data=b""):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


PNG = (
    b"\x89PNG\r\n\x1a\n"
    + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
    + chunk(b"IDAT", zlib.compress(bytes(14)))
    + chunk(b"IEND")
)


class RehearsalTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.wav = self.folder / "mix.wav"
        self.frame = self.folder / "0001.png"
        (self.folder / "source.json").write_text(json.dumps(dict(width=2, height=2, first=1, last=1)))
        self.frame.write_bytes(PNG)
        with wave.open(str(self.wav), "wb") as sound:
            sound.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            sound.writeframes(bytes(1600 * 4))

    def test_long_rehearsal(self):
        count = 780
        (self.folder / "source.json").write_text(json.dumps(dict(width=2, height=2, first=1, last=count)))
        for i in range(2, count + 1):
            (self.folder / f"{i:04d}.png").write_bytes(PNG)
        with wave.open(str(self.wav), "wb") as audio:
            audio.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            for _ in range(26):
                audio.writeframesraw(bytes(48000 * 4))
        self.assertEqual(delivery.validate(self.folder, self.wav), (780, 2, 2))
        blocks = list(preview.segments(range(1, 781)))
        self.assertEqual([len(s) for s in blocks], [120] * 6 + [60])
        self.assertEqual(list(preview.segments([451, 450, 780, 450])), [[450, 451], [780]])

    def test_complete(self):
        self.assertEqual(delivery.validate(self.folder, self.wav), (1, 2, 2))

    def test_resume_rejects_bad_crc_size_order_and_truncation(self):
        self.assertFalse(preview.valid(self.frame, 2, 3))
        for bad in (
            PNG[:-1],
            PNG + b"x",
            PNG[:47] + b"!" + PNG[48:],
            PNG[:8] + chunk(b"IDAT", b"x") + PNG[8:],
        ):
            self.frame.write_bytes(bad)
            self.assertFalse(preview.valid(self.frame, 2, 2))
            with self.assertRaisesRegex(ValueError, "frame 1"):
                delivery.validate(self.folder, self.wav)

    def test_gap_and_extra_frame(self):
        self.frame.rename(self.folder / "0002.png")
        with self.assertRaises(ValueError):
            delivery.validate(self.folder, self.wav)
        self.frame.write_bytes(PNG)
        with self.assertRaises(ValueError):
            delivery.validate(self.folder, self.wav)

    def test_truncated_wav_with_matching_header(self):
        self.wav.write_bytes(self.wav.read_bytes()[:-4])
        with self.assertRaisesRegex(ValueError, "Truncated"):
            delivery.validate(self.folder, self.wav)

    def test_missing_tick(self):
        with wave.open(str(self.wav), "wb") as sound:
            sound.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            sound.writeframes(bytes(1599 * 4))
        with self.assertRaisesRegex(ValueError, "duration"):
            delivery.validate(self.folder, self.wav)
