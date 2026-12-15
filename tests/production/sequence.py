"""Optional after installing the extended bank. Synthetic 2-role pack, no render."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root),str(root/"tests/production")]
from contracts import fixture
from engine.cinema import motion_bank as bank
from engine.production import pack, sequence, arrange


class Paired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        keys = {r["metadata"].get("take"):r["key"] for r in bank.inventory()["items"]}
        cls.cast = dict(host=[-.47,0,0,90],other=[.47,0,0,-90])
        cls.block = dict(at=16,hold=4,kind="block",sound="cloth",
                         lead=dict(actor="host",key=keys["135_09"],sample=76,side="R"),
                         reply=dict(actor="other",key=keys["144_07"],sample=354,side="L"))
        cls.dodge = dict(at=48,kind="dodge",lead=cls.block["lead"],
                         reply=dict(actor="other",key=keys["76_03"],sample=37,side="L"))

    def test_windows(self):
        plan = dict(beats=[self.block,self.dodge])
        baked = sequence.prepare(plan,self.cast,72)
        self.assertNotIn("contacts",plan)
        self.assertEqual(len(baked["contacts"]),1)
        for b in baked["beats"]:
            a,z = sequence.window(b)
            for track in (b["lead"],b["reply"]):
                self.assertEqual(sequence.phase(b,b["at"],track),(track["sample"],1))
                self.assertEqual(sequence.phase(b,a,track)[1],0)
                self.assertEqual(sequence.phase(b,z,track)[1],0)
        for x in [dict(at=5),dict(at=30),dict(reply=self.dodge["lead"]),dict(sound="cloth"),
                  dict(lead=self.dodge["lead"]|dict(sample=90000))]:
            with self.assertRaises(ValueError):
                sequence.prepare(dict(beats=[self.block,self.dodge|x]),self.cast,72)
        with self.assertRaises(ValueError):
            sequence.prepare(plan,self.cast|dict(host=[-2,0,0,90]),72)

    def test_blender(self):
        with tempfile.TemporaryDirectory(dir=root / "temp") as temp:
            folder = Path(temp)
            source = folder / "Demo"
            style = fixture(source)
            path = source/"characters.json"
            actors = json.loads(path.read_text(encoding="utf-8"))
            actors["characters"].append(dict(id="other", name="Друг", height_m=1.69, reference="references/style.png"))
            path.write_text(json.dumps(actors), encoding="utf-8")
            style["voices"] = False
            style["shots"]["Open"] = dict(cast=self.cast,eye=[0,-3,1.4],aim=[0,0,1.3],beats=[self.block])
            style["shots"]["Reply"] = dict(beats=[self.dodge],eye=[0,-3,1.4],aim=[0,0,1.3])
            before = copy.deepcopy(style)
            data = pack.compile_pack(source,style)
            self.assertEqual(style,before)
            from studio import production, store
            from engine.production import run
            with (patch.object(pack,"BASE",folder/"jobs"),patch.object(run,"BASE",folder/"jobs"),
                  patch.object(store,"STATE",folder),patch.object(store,"DB",folder/"test.sqlite3"),
                  patch.object(pack,"discover",return_value=[source])):
                old = pack.ingest(source,direction=style)
                edit = production.SequenceEdit(revision=old.name,shot="Open",
                                               beats=[dict(self.block,at=18,spacing_mm=122,arc_mm=52)])
                key = old.parent.name
                preview = production.sequence(key,edit)
                self.assertEqual(preview["contacts"][0]["at"],18)
                self.assertEqual(run.current(key),old)
                edit.save = True
                new = production.sequence(key,edit)
                self.assertNotEqual(new["revision"],old.name)
                self.assertTrue((old/"pack.json").exists())
                job = run.current(key)
                with self.assertRaises(ValueError):
                    run.execute(job,"hands","Reply")
                run.execute(job,"hands","Open")
                self.assertFalse((job/"mix.wav").exists())
                self.assertFalse((job/"stage.blend").exists())
                self.assertFalse((job/"take_Open.blend").exists())
                shots = production.details(key)["shots"]
                measured = shots[0]["handReport"]
                self.assertEqual([x["frame"] for x in measured],list(range(8,34)))
                self.assertAlmostEqual(measured[10]["gap_mm"],122,delta=.01)
                self.assertNotIn("handReport",shots[1])
                import os
                os.utime(job/"probe_Open.blend",(1,1))
                self.assertEqual(production.details(key)["shots"][0]["handReport"],[])
                with self.assertRaises(store.Conflict):
                    production.sequence(key,edit)
            (folder/"pack.json").write_text(json.dumps(data),encoding="utf-8")
            subprocess.run([pack.api.BLENDER, "-b","--factory-startup","--disable-autoexec",
                            "--python-exit-code","1","-P",root/"engine/production/build.py",
                            "--",folder,"--probe"],cwd=root,check=True,timeout=180)
            contacts = json.loads((folder/"probe.contacts.json").read_text())
            print("IK",contacts,flush=True)
            self.assertEqual([r["frame"] for r in contacts],[16,17,18,19])
            self.assertLess(max(max(r["relative_error_mm"],r["target_mm"]) for r in contacts),5)
            report = json.loads((folder/"probe.hands.json").read_text())
            self.assertEqual(report["scene_mtime_ns"], (folder/"probe.blend").stat().st_mtime_ns)
            frames = report["frames"]
            self.assertEqual([x["frame"] for x in frames], list(range(6,32)))
            self.assertTrue(all(x["overlap"] is False and x["axial_mm"] > 0 for x in frames))
            held = [x for x in frames if x["phase"] == "hold"]
            self.assertEqual([x["frame"] for x in held], [16,17,18,19])
            for x in held:
                self.assertAlmostEqual(x["gap_mm"], 111, delta=.01)
                self.assertLess(x["target_mm"], 1)
                self.assertLess(x["surface_mm"], 5)
            for phase in ("approach","release"):
                gaps = [x["surface_mm"] for x in frames if x["phase"] == phase]
                self.assertEqual(gaps, sorted(gaps, reverse=phase=="approach"))
            self.assertEqual(arrange.with_contacts(dict(frames=120,cues=[]),data)["cues"][0][2],16)


if __name__=="__main__":
    unittest.main()
