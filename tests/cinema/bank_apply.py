"""Blender integration with the existing public rig, not a render job."""
from copy import deepcopy
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine/cinema"), str(root/"engine/studio"), str(root)]
import director
from engine.cinema import motion_bank as bank
from acting import animate, tracks
from support import constrained
from stride import DATA

lab = director.load_story(root / "stories/animation_lab.json")
keys = {x["metadata"]["category"]:x["key"] for x in bank.inventory()["items"]
        if x["metadata"]["license"] == "CMU-BVH-2010" and "take" not in x["metadata"]}
assert len(keys) == 3, "Import CMU with scripts/motion_bank.py first"
unchanged = deepcopy(DATA)
lab["scenes"][0]["locomotion"]["clips"] = keys
director.validate(lab)
for invalid in ({"run": keys["walk"]}, {"walk": "../input"}, {"unknown": keys["run"]}):
    bad = deepcopy(lab)
    bad["scenes"][0]["locomotion"]["clips"] = invalid
    try:
        director.validate(bad)
    except ValueError:
        continue
    raise AssertionError(invalid)
bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                         load_ui=False, use_scripts=False)
rig = bpy.data.objects["Cast.max"]
profile = lab["characters"]["max"]
for scale in (1, .77):
    rig.scale = (scale,)*3
    sc = dict(cast={"max":[0,0,0]}, length=152, locomotion=dict(clips=keys, through=False),
              actions=[dict(actor="max", do=k, at=a, end=b, to=[0,-y*scale]) for k,a,b,y in
                       [("walk",1,55,4), ("run",56,100,12), ("sprint",101,147,23)]])
    track = tracks({"max":rig}, sc, {"max":profile}, 30)["max"]
    chain = track.parts[0][2]
    assert chain.clips["run"] is not DATA["run"]
    assert .1 < chain.gait(55)[2] < .9
    worst = 0.
    flat = {}
    drift = 0.
    samples = 0
    for frame in range(1,153):
        args = animate("max", rig, sc, frame, profile, {}, 0, 30, track)[0]
        basis, marks = constrained(rig, **args)
        worst = max(worst, marks["error.L"], marks["error.R"])
        for d, side in ((1,".L"), (-1,".R")):
            if args["contacts"][d] != "flat":
                flat.pop(d,None)
                continue
            if d in flat:
                samples += 1
                drift = max(drift,(marks["foot"+side] - flat[d]).xy.length)
            else:
                flat[d] = marks["foot"+side].copy()
    print("scale", scale, "IK", worst, "flat frames", samples, "drift", drift)
    assert samples > 5 and worst < .001 and drift < .001
assert DATA == unchanged
print("bank_apply OK")

# Use an independent copy. Confirm target rest-space conversion, blending and mask.
from engine.cinema.action_layer import layer
bpy.context.scene.render.fps = 30
copy = rig.copy()
copy.data = rig.data.copy()
copy.animation_data_clear()
bpy.context.scene.collection.objects.link(copy)
assert not copy.animation_data
bpy.context.view_layer.objects.active = copy
copy.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
copy.data.edit_bones["thigh.L"].length *= .9
copy.data.edit_bones["thigh.R"].length *= .9
bpy.ops.object.mode_set(mode="OBJECT")
assert copy.data.bones["thigh.L"].length < .91 * rig.data.bones["thigh.L"].length
nla = layer(copy, keys["walk"], 10, frames=34, blend=5)
assert nla.frame_start == 10 and nla.frame_end == 44
assert nla.blend_in == 5 and nla.blend_out == 5
bag = nla.action.layers[0].strips[0].channelbag(nla.action_slot)
assert len(bag.fcurves) == 12 * 4
assert not any("hips" in c.data_path or "foot" in c.data_path for c in bag.fcurves)
def sample(frame):
    bpy.context.scene.frame_set(frame)
    return copy.pose.bones["upper_arm.L"].rotation_quaternion.copy()
assert abs(sample(9).dot(sample(45))) > .99999
assert abs(sample(15).dot(sample(27))) < .99
from mathutils import Quaternion
# Verify the actual middle sample against the source in the new bone basis.
j = 3 + list(bank.PARENTS).index("upper_arm.L") * 4
clip = bank.load(keys["walk"])["clip"]["knots"]
rest = copy.data.bones["upper_arm.L"].matrix_local.to_quaternion()
expected = rest.inverted() @ Quaternion(clip[len(clip)//2][j:j+4]) @ rest
assert abs(sample(27).dot(expected)) > .99999
full = layer(copy, keys["sprint"], 46, frames=30, blend=3, upper=False)
assert len(full.action.layers[0].strips[0].channelbag(full.action_slot).fcurves) == 79
assert abs(sample(54).dot(sample(69))) < .999
sample(61)
sprint = bank.load(keys["sprint"])["clip"]["knots"]
leg = sum(copy.data.bones[k].length for k in ("thigh.L", "shin.L"))
from mathutils import Vector
expected = Vector(sprint[len(sprint)//2][:3]) * leg
actual = copy.data.bones["hips"].matrix_local.to_quaternion() @ copy.pose.bones["hips"].location
assert (expected-actual).length < .0001
print("NLA OK")
