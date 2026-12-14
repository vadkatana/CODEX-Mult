"""Numerical inspection of all pinned CMU takes. No renders or network."""
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"), str(root/"engine/studio"), str(root)]
from scripts.motion_bank import EXTRA, TAKES
from engine.cinema import motion_bank as bank
from engine.cinema.action_layer import layer
from skeleton import X,Z
from stride import capture

bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                         load_ui=False, use_scripts=False)
rig = bpy.data.objects["Cast.max"].copy()
rig.animation_data_clear()
bpy.context.scene.collection.objects.link(rig)
bpy.context.scene.render.fps = 30
expected = {r["sha256"] for r in EXTRA.values()} | {r[-1] for r in TAKES.values()}
results = {}
for item in bank.inventory()["items"]:
    m = item["metadata"]
    if m["license"] != "CMU-BVH-2010" or m["sha256"] not in expected:
        continue
    record = bank.load(item["key"])
    clip = record["clip"]
    kind = m["category"]
    if kind in bank.GAITS:
        _, fk = capture(kind, 0, {kind:clip})
        assert (fk["upper_arm.L"] @ X).y > 0 and (fk["thigh.L"] @ -Z).y < 0
        assert .5 < clip["stride"]/clip["seconds"] < 6
        assert m["contacts"][1]["joint"] != m["contacts"][0]["joint"]
    else:
        p = record["preview"][0]
        a, b = [record["bones"].index("thigh."+side)*3 for side in "LR"]
        assert p[a]-p[b] > .1 and abs(p[a+1]-p[b+1]) < .001
        assert record["root"] == "relative"
        start = 1 + len(results)*1000
        strip = layer(rig,item["key"],start,upper=kind in ("gesture","daily","emotion"))
        assert strip.frame_end > start + 30
        assert len({tuple(row) for row in clip["knots"]}) > 20
    results[m["sha256"]] = kind
assert set(results) == expected, "Use --fetch-cmu --extended"
print("CMU", len(results), "sources,", sum(k in bank.GAITS for k in results.values()), "cycles")
