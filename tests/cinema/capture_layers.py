"""Verify matching against the actual installed clips and both feet under a gesture."""
from pathlib import Path
import sys
import bpy
import copy
from math import acos, degrees

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"),str(root/"engine/studio"),str(root)]
import director
from engine.cinema import matching, motion_bank as bank
from acting import animate
from stride import Track
from support import constrained

bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                         load_ui=False, use_scripts=False)
rig = bpy.data.objects["Cast.max"]
keys = {x["metadata"]["take"]:x["key"] for x in bank.inventory()["items"]
        if x["metadata"].get("license") == "CMU-BVH-2010" and "take" in x["metadata"]}
story = director.load_story(root/"stories/tram_41.json")
sc = story["scenes"][0]
sc["actions"] = [
    dict(actor="max", do="brisk", at=1, end=91, to=[-2.27,-7.8]),
    dict(actor="max", do="brisk", at=92, end=155, to=[-2.27,-18.9]),
    dict(actor="max", do="idle", at=8, end=89, blend=8, capture=keys["111_37"])
]
suggested = matching.suggest(sc,"max",{},30)
assert [d["key"] for d in suggested] == [keys["81_04"], keys["07_12"]], suggested
for d in suggested:
    sc["actions"][d["index"]]["capture"] = d["key"]
director.validate(story)
for bad in (keys["07_12"], keys["16_03"], "unknown"):
    invalid = copy.deepcopy(story)
    invalid["scenes"][0]["actions"][-1]["capture"] = bad
    try:
        director.validate(invalid)
    except ValueError:
        continue
    raise AssertionError("Incompatible overlay")
profile = story["characters"]["max"]
def probe(sc):
    track = Track(sc,"max",rig,profile,30)
    assert track.parts[0][2].takes[0] != track.parts[0][2].takes[1]
    result = []
    for frame in range(1,161):
        args = animate("max", rig, sc, frame, profile, {}, 0, 30, track)[0]
        basis, marks = constrained(rig, **args)
        result.append((marks, basis))
    return result

applied = probe(sc)
del sc["actions"][-1]["capture"]
reference = probe(sc)
diff = max((after["foot."+s]-before["foot."+s]).length
           for (after,_),(before,_) in zip(applied,reference) for s in ("L","R"))
reach = max((after["hand."+s]-before["hand."+s]).length
            for (after,_),(before,_) in zip(applied,reference) for s in ("L","R"))
peak = max(degrees(2*acos(min(1,abs(a[k].dot(b[k])))))
           for (_,a),(_,b) in zip(applied,applied[1:])
           for k in ("upper_arm.L","upper_arm.R","forearm.L","forearm.R"))
print("Peak foot delta", diff, "hand excursion", reach, "peak arm angle/frame", peak)
assert diff < .001 and reach > .15 and peak < 25
for i in [0,90,120]:
    assert all((applied[i][0]["hand."+s]-reference[i][0]["hand."+s]).length < .001 for s in ("L","R"))
print("Layering and retrieval OK")

# Compare the unmasked arm to both the walk alone and a two-arm capture.
from acting import opening, digit
sc["actions"][-1].update(capture=keys["111_37"],capture_side="R",palm=.9)
director.validate(story)
single = probe(sc)
def distance(result,side):
    return sum((v[0]["hand."+side]-base[0]["hand."+side]).length
               for v,base in zip(result,reference))
print("Free hand total deviation",distance(single,"L"),distance(applied,"L"))
assert distance(single,"L") < .3*distance(applied,"L")
assert abs(distance(single,"R")-distance(applied,"R")) < .001
assert opening(sc,"max","R",20) == .9 and opening(sc,"max","L",20) == 0.
assert opening(sc,"max","R",90) == 0.
finger = rig.pose.bones["digit0.R"]
q = finger.rotation_quaternion
assert digit(finger,q,"R",0,0.) == q
assert abs(q.dot(digit(finger,q,"R",0,.9))) < .999
for bad in (dict(capture_side="right"), dict(palm=-.01), dict(palm=1.1)):
    invalid = copy.deepcopy(story)
    invalid["scenes"][0]["actions"][-1].update(bad)
    try:
        director.validate(invalid)
    except ValueError:
        continue
    raise AssertionError("Invalid hand control")
print("Arm mask and finger opening OK")
