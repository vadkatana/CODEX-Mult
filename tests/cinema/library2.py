"""Audit the entire opt-in bank against public pins and normalized motion content."""
import collections
import json
from pathlib import Path
import sys
import unittest
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
from engine.cinema import motion_bank as bank
from engine.cinema.motion_quality import screen

pool = json.loads((root/"catalog/cmu_library.json").read_text(encoding="utf-8"))


class Library(unittest.TestCase):
    def test_pins(self):
        old = json.loads((root/"catalog/cmu_takes.json").read_text(encoding="utf-8"))
        self.assertFalse(set(old).intersection(pool))
        all_rows = [*old.values(), *pool.values()]
        self.assertEqual(len({m["sha256"] for m in all_rows}),len(all_rows))
        self.assertTrue(len(pool) >= 300)
        for k,r in pool.items():
            self.assertRegex(k,r"^\d{2,3}_\d{2}$")
            self.assertIn(r["category"],bank.CATEGORIES)
            self.assertLessEqual(r["end"]-r["start"],3600)
            if r["category"] in bank.GAITS:
                self.assertTrue(r["start"] < r["middle"] < r["end"])

    def test_installed(self):
        records = bank.inventory()
        self.assertFalse(records["errors"])
        found, unique, poses = set(),set(),set()
        counts = collections.Counter()
        for item in records["items"]:
            m = item["metadata"]
            if m.get("license")!="CMU-BVH-2010" or m.get("take") not in pool:
                continue
            r = bank.load(item["key"])
            self.assertEqual(m["sha256"],pool[m["take"]]["sha256"])
            self.assertNotIn(m["sha256"],unique)
            found.add(m["take"])
            unique.add(m["sha256"])
            counts[m["category"]] += 1
            if m["category"] in bank.GAITS:
                self.assertEqual(len(m["contacts"]),3)
                self.assertTrue(.5 < item["stride"]/item["seconds"] < 6.1)
                # Phase zero is left stance, half a cycle later it is right stance.
                p=np.array(r["preview"]).reshape(-1,len(r["bones"]),3)
                sep=p[:,r["bones"].index("foot.R"),1]-p[:,r["bones"].index("foot.L"),1]
                self.assertGreater(sep[0],.30,m["take"])
                self.assertLess(sep[len(p)//2],-.30,m["take"])
            else:
                q = screen(r["clip"], r["preview"],bank.PARENTS,m)
                self.assertEqual(q.pop("contacts"),m["contacts"])
                self.assertEqual(q,r["quality"])
                self.assertFalse(q["review"],m["take"])
                self.assertNotIn(q["pose_sha256"],poses)
                poses.add(q["pose_sha256"])
        print("Unique installed",len(found),counts)
        self.assertEqual(set(pool),found,"Run scripts/motion_bank.py -- --fetch-cmu --library")


if __name__=="__main__":
    unittest.main()
