"""Production pack contract checks. Only synthetic data in a temporary directory."""

import base64
import copy
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import pack, review, run
from studio import store


def fixture(folder):
    folder.mkdir()
    refs = folder / "references"
    refs.mkdir()
    (refs / "style.png").write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
    )
    dump = lambda name, data: (folder / (name + ".json")).write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf8"
    )
    dump(
        "characters",
        dict(characters=[dict(id="host", name="Ведущий", height_m=1.77, reference="references/style.png")]),
    )
    dump("environment", dict(zones=dict(room=dict(bounds_xy=[0, 0, 6, 6])), anchors=dict(entry=[0, 0, 0])))
    rows = [
        dict(
            id=k,
            zone="room",
            action_ru="Ожидание",
            camera_ru="Средний",
            audio_ru="Тишина",
            dialogue_ru=[],
            frame_start=a,
            frame_end_exclusive=b,
            start_s=a / 24,
            end_s=b / 24,
        )
        for k, a, b in [("Open", 0, 36), ("Reply", 36, 96)]
    ]
    rows[1]["dialogue_ru"] = ["Ведущий: Добрый день!", "Ведущий (за кадром): Продолжаем."]
    dump(
        "scene",
        dict(
            schema_version="1.0-draft",
            project="Demo",
            episode=2,
            scene=3,
            fps=24,
            frame_range={"start": 0, "end_exclusive": 96},
            title_ru="Тест",
            duration_seconds=4,
            shots=rows,
        ),
    )
    return dict(
        roles={"host": dict(costume="base")},
        stage=dict(vehicles={"van": [1, 1, 1]}),
        shots={
            "Open": {"events": [dict(object="van", state="held", at=5)]},
            "Reply": {"poses": {"host": "shock"}, "lines": {"0": [2, 38], "1": [41, 72]}},
        },
        samples=dict(short=[[1, 44, 45], [2, 1, 3]]),
    )


class Tests(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp"))).resolve()
        self.d = self.root / "Demo"
        self.style = fixture(self.d)
        self.src = self.d / "scene.json"

    def test_roundtrip(self):
        before = self.src.read_bytes()
        original = copy.deepcopy(self.style)
        p = pack.compile_pack(self.d, self.style)
        self.assertEqual(
            p["delivery"],
            dict(
                engine="BLENDER_EEVEE",
                format="MP4",
                video="H.264",
                audio="AAC",
                aspect="16:9",
                samples=8,
                resolution=[1280, 720],
                profile="standard",
                fps=30,
                master=[1920, 1080],
            ),
        )
        self.assertEqual(pack.api.validate(p["story"]), 120)
        self.assertEqual([(r["first"], r["last"]) for r in p["shots"]], [(1, 45), (46, 120)])
        self.assertEqual(p["shots"][1]["start_state"], {"van": "held"})
        sc = p["story"]["scenes"][1]
        self.assertEqual(sc["dialogue"][0]["text"], "Добрый день!")
        self.assertEqual(sc["audio"][0]["text"], "Продолжаем.")
        self.assertNotIn("actor", sc["audio"][0])
        self.assertEqual(p["identities"]["host"], "Demo.Host")
        self.assertEqual(review.samples(self.root, p), {"short": [44, 45, 46, 47, 48]})
        self.assertEqual(before, self.src.read_bytes())
        self.assertEqual(self.style, original)
        self.assertEqual(pack.compile_pack(self.d)["shots"][0]["status"], "unmapped")

    def test_reject_gaps_non_integral_duplicate_and_staging_errors(self):
        original = pack.api.read(self.src)
        for key, val in [
            ("frame_start", 35),
            ("id", "Open"),
            ("zone", "missing"),
            ("dialogue_ru", ["Другой: Текст"]),
        ]:
            source = copy.deepcopy(original)
            source["shots"][1][key] = val
            pack.api.save(self.src, source)
            with self.assertRaises(ValueError):
                pack.compile_pack(self.d, self.style)
        # 40/32 seconds sits between delivery frames. Never round the cut.
        src = copy.deepcopy(original)
        src["fps"] = 32
        src["frame_range"]["end_exclusive"] = 128
        for row, a, b in zip(src["shots"], (0, 40), (40, 128)):
            row.update(frame_start=a, frame_end_exclusive=b, start_s=a / 32, end_s=b / 32)
        pack.api.save(self.src, src)
        with self.assertRaisesRegex(ValueError, "boundaries"):
            pack.compile_pack(self.d, self.style)
        pack.api.save(self.src, original)
        for rule in [
            dict(poses={"host": "missing"}),
            dict(pair=["host", "other", 5]),
            dict(eye_track=[[46, 1, 2, 3]]),
            dict(objects={"x": [[1, 1, 1, 0, 0]]}),
            dict(paths={"host": [[2, 1, 2, 3, 4], [1, 1, 2, 3, 4]]}),
        ]:
            with self.assertRaises(ValueError):
                pack.compile_pack(self.d, dict(shots={"Open": rule}))
        with self.assertRaises(ValueError):
            pack.compile_pack(self.d, dict(samples={"clip": [[2, 1, 76]]}))

    def test_files(self):
        for name in ["../scene.json", "references/../../scene.json", "C:/test.png", "bad\\file", "/abs.png"]:
            with self.assertRaises(ValueError):
                pack.local(self.d, name)
        (self.d / "references/style.png").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            pack.load(self.d)

    def test_import_idempotence_and_revisions(self):
        for module, key, value in [
            (pack, "ROOT", self.root),
            (pack, "BASE", self.root / "projects"),
            (store, "STATE", self.root / "db"),
            (store, "DB", self.root / "db/test.sqlite3"),
        ]:
            self.enterContext(patch.object(module, key, value))
        dest = self.root / "production/direction/demo_ep02_sc03.json"
        dest.parent.mkdir(parents=True)
        pack.api.save(dest, self.style)
        job = pack.ingest(self.d)
        self.assertEqual(pack.ingest(self.d), job)
        with store.db() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM projects WHERE origin LIKE 'production:%'").fetchone()[0], 1
            )
        self.style["shots"]["Reply"]["lens"] = 60
        pack.api.save(dest, self.style)
        newer = pack.ingest(self.d)
        self.assertNotEqual(job, newer)
        self.assertEqual(pack.api.read(job / "story.json")["scenes"][1]["cameras"][0]["lens"], 35)
        for task, selection in [
            ("master", "1-3"),
            ("standard", "1-200"),
            ("encode_final", "720"),
            ("export", ""),
        ]:
            with self.assertRaises(ValueError):
                run.execute(newer, task, selection)


if __name__ == "__main__":
    unittest.main()
