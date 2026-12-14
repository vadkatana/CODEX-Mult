from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.production import drop, arrange


class Impacts(unittest.TestCase):
    def setUp(self):
        self.item = dict(point=[0,0,1.22625], drop=dict(at=5,bounce=.4))

    def test_bounces(self):
        keys, hits = drop.solve(self.item,90)
        self.assertEqual([h["frame"] for h in hits], [20,32,37])
        self.assertTrue(all(z >= 0 for f,z in keys))
        self.assertEqual([f for f,z in keys if not z],[20,32,37])
        self.assertAlmostEqual(keys[10][1],1.22625-9.81*(10/30)**2/2)
        self.assertTrue(all(b[0]==a[0]+1 for a,b in zip(keys,keys[1:])))

    def test_mass_and_sound(self):
        pack = dict(shots=[dict(last=90, staging={})], direction=dict(stage=dict(props={"a":self.item})))
        light = arrange.with_contacts(dict(cues=[],frames=90),pack)["cues"]
        self.item["drop"]["mass"] = 20
        heavy = arrange.with_contacts(dict(cues=[],frames=90),pack)["cues"]
        self.assertEqual([c[2] for c in light],[c[2] for c in heavy])
        self.assertGreater(heavy[0][5], light[0][5])
        self.assertLess(heavy[0][4], light[0][4])
        self.assertGreater(light[0][5], light[1][5])

    def test_reject(self):
        for opts in (dict(at=80),dict(floor=4),dict(bounce=1),dict(mass=-1),dict(at=1.5)):
            with self.assertRaises(ValueError):
                drop.solve(dict(self.item, drop=dict(self.item["drop"], **opts)),90)


if __name__ == "__main__":
    unittest.main()
