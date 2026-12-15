from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio.api import app
from studio import adapter, screenplay


class Script(unittest.TestCase):
    def setUp(self):
        self.raw = adapter.demo("tram_41")
        self.before = deepcopy(self.raw)
        self.client = TestClient(app,base_url="http://127.0.0.1",headers={"X-Toon-Studio":"1"})

    def test_api(self):
        data = dict(story=self.raw,actor="max",scene=1,
                    text="На складе. Макс замечает Нику, пугается и бежит влево. Ника машет рукой.")
        r = self.client.post("/api/screenplay",json=data).raise_for_status().json()
        story = r["story"]
        _,count = adapter.validate(story)
        self.assertEqual(story["scenes"][:-1],self.raw["scenes"])
        sc = story["scenes"][-1]
        self.assertEqual(count,300+sc["length"])
        self.assertEqual(sc["location"],"warehouse")
        self.assertEqual(sc["emotions"][0]["name"],"fear")
        self.assertEqual(sc["actions"][-1]["actor"],"nika")
        self.assertEqual(sc["audio"][-1]["at"],sc["actions"][3]["at"])
        self.assertTrue(all("capture" in a for a in sc["actions"][1:] if a["do"]!="turn"))
        self.assertEqual(sc["actions"][2]["do"],"turn")
        self.assertLess(sc["actions"][2]["angle"],-90)
        self.assertIn("track",[c["type"] for c in sc["cameras"]])

    def test_refusals(self):
        with patch.object(screenplay.bank,"inventory",return_value=dict(items=[])):
            for text in ("Он летит", "Герой машет рукой","Герой бежит","Герой не идёт","Герой замечает Макса"):
                with self.assertRaises(ValueError):
                    screenplay.propose(self.raw,1,"max",text)
        self.assertEqual(self.raw,self.before)

    def test_provider(self):
        class Custom:
            def parse(self,text,cast,lead):
                return [screenplay.Intent(lead,"pause")]
        result = screenplay.propose(self.raw,1,"max","Промедление",Custom())
        self.assertEqual(result["story"]["duration"],11)
        self.assertEqual(self.raw,self.before)


if __name__=="__main__":
    unittest.main()
