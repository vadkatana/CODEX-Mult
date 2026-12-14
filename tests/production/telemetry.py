"""Limits apply only to sensors reporting actual readings."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.production.telemetry import pressure


class Tests(unittest.TestCase):
    def reason(self, ram=None, vram=None, temp=None, budget=8192):
        return pressure(dict(ram_free_mb=ram, adapter_vram_mb=vram, radeon_c=temp), budget)

    def test_available(self):
        self.assertIsNone(self.reason())
        self.assertIsNone(self.reason(1536, 7300, 81.9))
        self.assertIsNone(self.reason(3072, 8150, 62, 0))

    def test_limits(self):
        self.assertEqual(self.reason(1535), "RAM")
        self.assertEqual(self.reason(vram=7400), "VRAM")
        self.assertEqual(self.reason(temp=82), "GPU temperature")


if __name__ == "__main__":
    unittest.main()
