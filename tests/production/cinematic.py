"""Integration suite using installed CMU takes and the CC0 city pack, no renders."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import drama, pack, run, sequence
from scripts.cinematic import TEXT, create
from studio import production, store
from studio.cinematic import direct
from studio.screenplay import Intent

CAST = {"max": {"height_m": 1.77}, "nika": {"height_m": 1.69}}


class Duet(unittest.TestCase):
    def test_intervals(self):
        plan = direct(TEXT, CAST, 330)
        rule = plan["rule"]
        self.assertEqual(len(rule["cuts"]), 8)
        self.assertEqual([b["at"] for b in rule["beats"]], [85, 145])
        for cut in rule["cuts"]:
            self.assertEqual(drama.camera(rule["cuts"], cut["at"])["eye"], cut["eye"])
        self.assertEqual(rule["cuts"][-1]["end"], 330)
        self.assertTrue(all(c["eye"][1] < 0 and c["to"][1] < 0 for c in rule["cuts"]))
        with self.assertRaises(ValueError):
            drama.validate(dict(rule, cuts=rule["cuts"][1:]), CAST, 330)

    def test_range_and_provider(self):
        class Provider:
            def parse(self, *args):
                return [Intent("max", "attack"), Intent("nika", "dodge"), Intent("nika", "fear")]

        for tempo in (0.6, 1, 1.6):
            for seconds in (5, 15):
                args = dict(tempo=tempo, reverse=True)
                for rule in (
                    direct("Макс атакует, Ника блокирует.", CAST, seconds * 30, **args)["rule"],
                    direct("проба", CAST, seconds * 30, reader=Provider(), **args)["rule"],
                ):
                    self.assertGreater(rule["cast"]["max"][0], 0)
                    sequence.prepare(rule, rule["cast"], seconds * 30)
        for text in (
            "",
            "Макс атакует",
            "Ника смеётся",
            "Макс атакует, Макс блокирует",
            "Ника замечает Нику",
            "Фонарь падает. Фонарь падает.",
        ):
            with self.assertRaises(ValueError):
                direct(text, CAST, 330)

    def test_local_cast_is_explicit(self):
        names = ["Example.First", "Example.Second"]
        designs = {role: {"approved_model": "a" * 64} for role in CAST}
        with (
            tempfile.TemporaryDirectory(dir=ROOT / "temp") as temp,
            patch.object(pack, "load_designs", return_value=designs) as load,
        ):
            folder = Path(temp)
            data = create(folder / "ok", local=True, identities=names)
            load.assert_called_once_with({"max": names[0], "nika": names[1]})
            self.assertEqual(list(data["identities"].values()), names)
            del designs["nika"]
            with self.assertRaisesRegex(ValueError, "Example.Second"):
                create(folder / "missing", local=True, identities=names)
            with self.assertRaisesRegex(ValueError, "--local"):
                create(folder / "unapproved", identities=names)

    def test_production_revision(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "temp") as temp:
            folder = Path(temp)
            baseline = create(folder)
            self.assertEqual(pack.api.validate_project(baseline["story"]), 330)
            source = folder / "Signal"
            with (
                patch.object(pack, "BASE", folder / "jobs"),
                patch.object(run, "BASE", folder / "jobs"),
                patch.object(store, "STATE", folder),
                patch.object(store, "DB", folder / "test.sqlite3"),
                patch.object(pack, "discover", return_value=[source]),
            ):
                old = pack.ingest(source, direction={})
                key = old.parent.name
                self.assertTrue(production.details(key)["shots"][0]["duet"])
                edit = production.SequenceEdit(
                    revision=old.name, shot="Signal", beats=[], cinematic={"text": TEXT}
                )
                preview = production.sequence(key, edit)
                self.assertEqual(len(preview["contacts"]), 2)
                self.assertEqual(run.current(key), old)
                edit.save = True
                result = production.sequence(key, edit)
                self.assertNotEqual(result["revision"], old.name)
                self.assertEqual(result["direction"]["score"]["frames"], 330)
                self.assertTrue((old / "pack.json").exists())
                with self.assertRaises(store.Conflict):
                    production.sequence(key, edit)


if __name__ == "__main__":
    unittest.main()
