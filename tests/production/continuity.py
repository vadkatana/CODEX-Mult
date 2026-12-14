from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.production.continuity import sample, audit


def mark(frame, y, shot):
    positions = dict(a=dict(face=[-1,2,1.8]), b=dict(face=[1,2,1.8]))
    return sample(["a","b"], positions, [2,y,2], frame, shot)


class Axis(unittest.TestCase):
    def test_reverse(self):
        issues = audit([mark(12,0,"one"),mark(13,5,"two")])
        self.assertEqual(len(issues),1)
        self.assertEqual(issues[0]["frame"],13)

    def test_motivated_motion(self):
        self.assertFalse(audit([mark(12,0,"one"),mark(13,5,"one")]))
        self.assertFalse(audit([mark(12,0,"one"),mark(13,2,"two")]))
        self.assertFalse(audit([mark(12,0,"one"),mark(14,5,"two")]))
        self.assertFalse(audit([mark(12,0,"one"),mark(13,1,"two")]))


if __name__ == "__main__":
    unittest.main()
