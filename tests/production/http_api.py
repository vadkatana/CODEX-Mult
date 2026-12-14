"""Production router, tested against an isolated pack, database and render lease."""

import unittest
from unittest.mock import patch
import contracts
from fastapi.testclient import TestClient
from studio.api import app
from engine.production import pack, run
from studio import store
from pathlib import Path
import tempfile


class ProductionHTTP(unittest.TestCase):
    def setUp(self):
        (pack.ROOT / "temp").mkdir(exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=pack.ROOT / "temp"))).resolve()
        source = self.root / "Demo"
        dest = self.root / "production/direction/demo_ep02_sc03.json"
        dest.parent.mkdir(parents=True)
        pack.api.save(dest, contracts.fixture(source))
        for module, key, value in [
            (pack, "ROOT", self.root),
            (pack, "BASE", self.root / "projects"),
            (run, "BASE", self.root / "projects"),
            (store, "STATE", self.root / "db"),
            (store, "DB", self.root / "db/test.sqlite3"),
        ]:
            self.enterContext(patch.object(module, key, value))
        self.enterContext(patch("studio.worker.wake"))
        self.c = self.enterContext(TestClient(app, base_url="http://127.0.0.1:7865"))
        self.base = "/api/production"
        self.guard = {"x-toon-studio": "1"}

    def test_import_note_media_and_controls(self):
        self.assertEqual(self.c.get(self.base).json()["sources"], ["Demo"])

        def start(source):
            return self.c.post(self.base + "/import", json={"source": source}, headers=self.guard)

        self.assertEqual(self.c.post(self.base + "/import", json={"source": "Demo"}).status_code, 403)
        self.assertEqual(start("../Demo").status_code, 422)
        k = start("Demo").raise_for_status().json()["key"]
        url = self.base + "/" + k
        data = self.c.get(url).raise_for_status().json()
        self.assertEqual([x["first"] for x in data["shots"]], [1, 46])
        self.assertEqual(data["windows"], {"short": ["Open", "Reply"]})

        def task(kind, **opts):
            command = dict(revision=data["revision"], task=kind, shot="Reply")
            command.update(opts)
            return self.c.post(url, json=command, headers=self.guard)

        self.assertEqual(task("note", revision="stale").status_code, 409)
        self.assertEqual(task("note", note="Подвинуть камеру").status_code, 200)
        self.assertEqual(task("note", shot="../x").status_code, 422)
        self.assertEqual(self.c.get(url).json()["notes"]["Reply"], "Подвинуть камеру")
        self.assertEqual(task("master").status_code, 422)
        self.assertEqual(task("fullhd").status_code, 422)
        self.assertEqual(task("rebuild", distance=0.2).status_code, 422)
        self.assertEqual(self.c.get(url + "/media/ref/0").status_code, 200)
        self.assertEqual(self.c.get(url + "/media/ref/1").status_code, 404)
        self.assertEqual(self.c.get(url + "/media/export/edit.csv").status_code, 200)
        self.assertEqual(self.c.get(url + "/media/export/notes.json").status_code, 404)
        self.assertEqual(self.c.get(url + "/media/export/pack.json").status_code, 404)
        self.assertEqual(self.c.get(url + "/media/clip/other").status_code, 404)
        self.assertEqual(self.c.get(url + "/media/board/123").status_code, 404)
        self.assertFalse((run.current(k) / "overrides.json").exists())
        with patch("studio.production.subprocess.Popen") as popen, patch("studio.production.running", {}):
            self.assertEqual(task("rebuild", distance=0.8).status_code, 200)
            self.assertIn("Reply", popen.call_args.args[0])
            self.assertEqual(pack.api.read(run.current(k) / "overrides.json")["Reply"]["distance"], 0.8)
            popen.return_value.poll.return_value = None
            self.assertEqual(task("build").status_code, 409)
            self.assertEqual(task("cancel").status_code, 200)


if __name__ == "__main__":
    unittest.main()
