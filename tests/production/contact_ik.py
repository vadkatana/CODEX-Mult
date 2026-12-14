"""Measure two different performers with Production's real driver and keyed bones."""
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"engine"/k) for k in ("production", "cinema", "studio")] + [str(root)]
from engine.production import interaction
import blocking
from lot import M

bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                         load_ui=False, use_scripts=False)
rig = bpy.data.objects["Cast.max"]
actors = {}
for k, scale in (("a", 1.), ("b", .93)):
    a = rig.copy()
    a.animation_data_clear()
    a.scale = (scale,)*3
    a.rotation_mode = "QUATERNION"
    bpy.context.scene.collection.objects.link(a)
    actors[k] = a
event = dict(hands={"a":"R", "b":"L"}, at=16, hold=4, point=[0, -.19, 1.24], sound="cloth")
rule = dict(contacts=[event])
interaction.validate(rule, actors, 40)
row = dict(id="Contact", frames=40, first=61, cast={"a":[-.47,0,0,90], "b":[.47,0,0,-90]}, staging=rule)
sc = dict(length=40, cast={k:[x*M,y*M,r] for k,(x,y,z,r) in row["cast"].items()},
          actions=[], emotions=[], dialogue=[], locomotion={})
profiles = {k:dict(preset="hero") for k in actors}
walk = blocking.acting.tracks(actors, sc, profiles, 30)
records = []
for f in range(1,41):
    marks = blocking.drive(actors, profiles, {"a":[], "b":[]}, {}, sc, row, f, 60+f, walk, {})
    records += interaction.inspect(row, f, marks, M)
assert [r["frame"] for r in records] == [76,77,78,79]
print(records)
assert max(r["gap_mm"] for r in records) < 1
for f in range(76,80):
    bpy.context.scene.frame_set(f)
    tips = {k:{"hand."+side: actors[k].matrix_world @ actors[k].pose.bones["hand."+side].tail}
            for k, side in event["hands"].items()}
    report, = interaction.inspect(row, f-60, tips, M)
    print("evaluated", report)
    assert max(report["gap_mm"], report["target_mm"]) < 1
print("contact_ik OK")
