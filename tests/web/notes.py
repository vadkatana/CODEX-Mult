from copy import deepcopy
from pathlib import Path
import sys
import unittest
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio.api import app
from studio import adapter, notes


class Notes(unittest.TestCase):
    def setUp(self):
        self.raw = adapter.demo("tram_41")
        self.sc = self.raw["scenes"][0]

    def test_motion_cost_and_lock(self):
        from engine.cinema.matching import choose
        bank = {"walk":{"fast":(2.,[0.]),"slow":(1.,[2.])},
                "run":{"A":(3.,[0.]),"B":(3.,[2.])}, "sprint":{}}
        chain = [({"do":"walk"},2.),({"do":"run"},3.)]
        self.assertEqual(choose(chain,bank),["fast","A"])
        chain[0][0]["capture"] = "slow"
        self.assertEqual(choose(chain,bank),["slow","B"])
        chain[0][0]["capture"] = "unknown"
        with self.assertRaises(ValueError):
            choose(chain,bank)
        with self.assertRaises(ValueError):
            choose([({"do":"sprint"},3.)],bank)

    def test_api(self):
        c = TestClient(app, base_url="http://127.0.0.1", headers={"X-Toon-Studio":"1"})
        data = dict(story=self.raw, actor="max", scene=1, frame=3)
        r = c.post("/api/notes", json=dict(data, text="Сделай движения быстрее на 20%"))
        self.assertEqual(r.raise_for_status().json()["story"]["scenes"][0]["actions"][0]["end"], 40)
        for text in ("Сделай шаг быстрее на 95%", "удали историю", "не делай быстрее"):
            self.assertEqual(c.post("/api/notes", json=dict(data,text=text)).status_code,422)

    def test_reaction(self):
        self.sc["emotions"] = []
        self.sc["actions"] = [dict(actor="max",do="punch",target="nika",at=1,end=26)]
        data = notes.propose(self.raw,1,"max",2,"Удар выглядит слишком слабым.")
        hit = data["story"]["scenes"][0]["actions"][-1]
        self.assertEqual((hit["actor"],hit["do"],hit["at"]),("nika","hit",14))
        self.assertEqual(len(self.sc["actions"]),1)

    def test_sequence_and_conflict(self):
        self.sc.update(emotions=[],actions=[])
        original = deepcopy(self.raw)
        data = notes.propose(self.raw,1,"max",10,"Обернись, испугайся и беги")
        self.assertEqual(original,self.raw)
        sc = data["story"]["scenes"][0]
        self.assertEqual([a["do"] for a in sc["actions"]],["turn","look","run"])
        self.assertEqual(sc["emotions"][0]["name"],"fear")
        self.assertEqual(sc["actions"][-1]["end"],99)
        with self.assertRaises(ValueError):
            notes.propose(data["story"],1,"max",30,"добавь испуг")
        with self.assertRaises(ValueError):
            notes.propose(data["story"],1,"max",30,"Обернись, испугайся и беги")

    def test_keep_local_bindings(self):
        sc = notes.propose(self.raw,1,"max",5,"Зафиксируй стопы")["story"]["scenes"][0]
        self.assertFalse(sc["locomotion"]["through"])
        self.assertEqual(self.sc["actions"],sc["actions"])


if __name__ == "__main__":
    unittest.main()
