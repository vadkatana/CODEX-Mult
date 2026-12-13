"""Local API and Director contract tests. No Blender, speech synthesis or user DB."""

import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from studio import adapter, store, worker
from studio.api import app
from studio.provider import propose


class StudioTest(unittest.TestCase):
    def setUp(self):
        (ROOT / "temp").mkdir(exist_ok=True)
        self.temp = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT / "temp"))
        self.enterContext(patch.object(store, "STATE", Path(self.temp)))
        self.enterContext(patch.object(store, "DB", Path(self.temp) / "test.sqlite3"))
        # Inspect the persisted queue before an independent process claims it.
        self.enterContext(patch.object(worker, "wake"))
        self.c = self.enterContext(
            TestClient(app, base_url="http://127.0.0.1:7865", headers={"X-Toon-Studio": "1"})
        )
        self.raw = adapter.demo("tram_41")

    def post(self, url, **data):
        return self.c.post("/api/" + url, json=data).raise_for_status().json()

    def test_provider_can_only_propose_a_valid_draft(self):
        class LocalSource:
            def draft(_, text, catalog):
                self.assertIn("cinema", catalog)
                return dict(self.raw, title=text)

        draft = propose(LocalSource(), "Другая история")
        self.assertEqual(draft["title"], "Другая история")
        with self.assertRaises(ValueError):
            propose(LocalSource(), "")
        self.assertEqual(store.jobs(), [])
        self.assertEqual(len(self.c.get("/api/projects").json()["items"]), len(adapter.DEMO))

    def test_examples_are_copies(self):
        index = self.c.get("/api/projects").json()
        self.assertEqual(len(index["items"]), len(adapter.DEMO))
        for item in index["items"]:
            s = self.post("projects/" + item["id"] + "/open")["story"]
            self.assertEqual(s, adapter.demo(item["origin"]))
            self.assertTrue(self.post("validate", story=s)["valid"])
        self.assertEqual(self.c.get("/api/projects").json()["last"], item["id"])
        catalog = self.c.get("/api/catalog").json()
        self.assertEqual(len(catalog["cinema"]["cameras"]), 27)
        self.assertEqual(len(catalog["cinema"]["transitions"]), 11)
        self.assertTrue(catalog["samples"])

    def test_project_lifecycle_and_extensions(self):
        s = self.raw
        s["future"] = {"mode": ["night", 33]}
        s["scenes"][0]["actions"][0]["timing_v3"] = {"control": [1, 2]}
        obj = self.post("projects", story=s, description="Первая версия")
        path = "projects/" + obj["id"]
        self.assertEqual(obj["story"], s)
        self.assertTrue(self.post("validate", story=s)["draftable"])
        self.assertEqual(
            self.c.post(
                "/api/" + path + "/jobs", json={"revision": 1, "kind": "render"}
            ).status_code,
            422,
        )
        edited = deepcopy(s)
        edited["title"] = "Другое название"
        data = dict(revision=1, story=edited, description="Новая версия")
        update = self.c.put("/api/" + path, json=data).raise_for_status().json()
        self.assertEqual(update["story"], edited)
        self.assertEqual(update["revision"], 2)
        self.assertEqual(self.c.put("/api/" + path, json=data).status_code, 409)
        self.assertEqual(self.c.get("/api/" + path + "/versions/1").json()["story"], s)
        copy = self.post(path + "/duplicate")
        self.assertNotEqual(copy["id"], obj["id"])
        self.assertEqual(copy["story"]["future"], s["future"])
        self.post(path + "/trash")
        self.assertEqual(self.post(path + "/open")["archived"], 1)
        self.post(path + "/trash?restore=true")
        self.assertEqual(self.post(path + "/open")["story"], edited)
        self.assertNotIn("future", adapter.demo("tram_41"))

    def test_frames_and_plan(self):
        story = self.raw
        sc = story["scenes"][0]
        self.assertEqual(sc["cameras"][1]["cut"], "j_cut")
        sc2 = deepcopy(sc)
        sc2["dialogue"] = []
        story["scenes"].append(sc2)
        story["duration"] *= 2
        validated, n = adapter.validate(story)
        self.assertEqual(n, 600)
        plan = adapter.shots(validated)
        self.assertEqual(plan[1]["source"], 1)
        self.assertEqual(
            plan[1]["first"], sc["cameras"][1]["at"] + sc["cameras"][1].get("frames", 6)
        )
        self.assertEqual(next(p["first"] for p in plan if p["scene"] == 2), 301)
        self.assertEqual(adapter.targets(validated, "scene", 1, 1), list(range(301, 601)))
        self.assertEqual(
            adapter.targets(validated, "board", 1, 0), [(p["first"] + p["last"]) // 2 for p in plan]
        )
        with self.assertRaises(ValueError):
            adapter.targets(validated, "preview", 601, 1)
        silent, _ = adapter.for_job(story, "tf_0123456789ab0123", True)
        self.assertFalse(adapter.engine.contract.lines(silent))
        self.assertTrue(sc["dialogue"])
        self.assertNotIn("fps", story)

    def test_mute_keeps_automatic_coverage_and_split_edits(self):
        for manual in (True, False):
            raw = deepcopy(self.raw)
            if not manual:
                raw["scenes"][0].pop("cameras")
            before = adapter.shots(adapter.validate(raw)[0])
            muted, _ = adapter.for_job(raw, "tf_0123456789ab0123", True)
            after = adapter.shots(muted)

            def picture(rows):
                return [
                    {k: v for k, v in sh.items() if k not in ("reason", "source")} for sh in rows
                ]

            self.assertEqual(picture(after), picture(before))
            self.assertFalse(adapter.engine.contract.lines(muted))

    def test_persistent_queue(self):
        pid = self.post("projects", story=self.raw)["id"]
        path = "projects/" + pid + "/jobs"
        data = dict(kind="preview", frame=42, revision=1, muted=True)
        key = self.post(path, **data)["id"]
        self.assertEqual(self.c.post("/api/" + path, json=data).status_code, 409)
        self.assertEqual(self.c.post("/api/projects/" + pid + "/trash").status_code, 409)
        store.initialize()
        self.assertEqual(store.jobs()[0]["frames"], [42])
        self.post(f"jobs/{key}/cancel")
        again = self.post(f"jobs/{key}/retry")["id"]
        with store.db(True) as c:
            self.assertEqual(store.job(c, key)["namespace"], store.job(c, again)["namespace"])
            c.execute("UPDATE jobs SET state='running' WHERE id=?", (again,))
        with worker.lease():
            worker.drain()
        self.assertEqual(store.jobs()[0]["state"], "interrupted")
        fresh = self.post(f"jobs/{again}/retry?fresh=true")["id"]
        with store.db() as c:
            self.assertNotEqual(store.job(c, fresh)["namespace"], store.job(c, key)["namespace"])
        self.post(f"jobs/{fresh}/cancel")
        self.assertEqual(
            self.c.post("/api/" + path, json={**data, "kind": "unregistered"}).status_code, 422
        )

    def test_reject_invalid_shapes_and_non_media(self):
        for bad in [
            dict(scenes=[]),
            dict(fps=0),
            dict(duration="10"),
            dict(scenes=[{"length": 10, "cast": {}}]),
        ]:
            self.assertEqual(
                self.c.post("/api/projects", json={"story": dict(self.raw, **bad)}).status_code, 422
            )
        self.assertEqual(self.c.post("/api/audio", content=b"no audio").status_code, 422)
        for file in (
            "README.md",
            "assets/audio/../invalid.wav",
            "/test.mp3",
            "assets/audio/invalid.exe",
        ):
            self.assertEqual(self.c.get("/api/audio", params={"file": file}).status_code, 422)
        with self.assertRaises(ValueError):
            adapter.media("tf_1234567890abcdef/0123456789ab", "story.json")
        with self.assertRaises(ValueError):
            adapter.revision("other/0123456789ab")
        self.assertEqual(
            self.c.get("/api/catalog", headers={"Host": "example.org"}).status_code, 403
        )
        self.assertEqual(
            self.c.post("/api/validate", headers={"Origin": "https://example.org"}).status_code, 403
        )
        self.assertEqual(self.c.post("/api/stop", headers={"X-Toon-Studio": ""}).status_code, 403)

    @unittest.skipUnless(shutil.which("ffmpeg") or adapter.engine.FF.is_file(), "requires FFmpeg")
    def test_audio_transcode(self):
        buf = BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(bytes(16000))
        raw = buf.getvalue()
        mp3 = subprocess.run(
            [adapter.engine.FF, "-loglevel", "error", "-i", "pipe:0", "-f", "mp3", "pipe:1"],
            input=raw,
            capture_output=True,
            check=True,
        ).stdout
        with patch.object(adapter, "AUDIO", Path(self.temp)):
            for data in (raw, mp3):
                name = self.c.post("/api/audio", content=data).raise_for_status().json()["file"]
                with wave.open(str(ROOT / name)) as f:
                    self.assertEqual(
                        (f.getframerate(), f.getsampwidth(), f.getnchannels()), (48000, 2, 2)
                    )
                    self.assertGreater(f.getnframes(), 0)


if __name__ == "__main__":
    unittest.main()
