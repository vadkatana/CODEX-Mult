"""Regression with actual evaluated geometry, lift-off, drift and penetration."""
from pathlib import Path
import sys
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.cinema.contact_review import inspect, increment

scene = bpy.context.scene
scene.frame_end = 10
scene.render.fps = 30
bpy.ops.object.armature_add()
rig = bpy.context.object
soles = []
for sign in (-1,1):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(sign,0,.1))
    sole = bpy.context.object
    sole.scale = (.5,1,.2)
    soles.append(sole)
    for f in range(1,11):
        sole.location.y = (.02 if f%2 else 0) if sign == -1 and f <= 4 else 0
        sole.location.z = .1 + (.3 if f in (5,6) else -.01 if sign == 1 and f==9 else 0)
        sole.keyframe_insert(data_path="location",frame=f)
scene.frame_set(7,subframe=.25)
data = inspect(scene,rig,soles,1,10,bones=["Bone"])
left,right = data["left"],data["right"]
assert scene.frame_current == 7 and abs(scene.frame_subframe-.25)<1e-5
assert data["contact_source"] == "estimated" and left["pairs"] == 6
assert left["flags"] == ["slip"] and abs(left["worst"]["drift"]-.06) < 1e-6
assert right["flags"] == ["penetration"] and right["penetration"]["frame"] == 9
marked = inspect(scene,rig,soles,1,10,marks={f:(True,False) for f in range(1,11)})
assert "gap" in marked["left"]["flags"] and marked["left"]["gap"]["frame"] == 5
assert "insufficient_contact" in marked["right"]["flags"]
# A heel-to-toe patch change alone must not count as sliding.
assert increment(np.array([[0,0,0],[0,1,.1]]),np.array([[0,0,.11],[0,1,0]])) == 0
for start,end in ((1,11),(2,2)):
    try:
        inspect(scene,rig,soles,start,end)
    except ValueError:
        continue
    raise AssertionError("Invalid range")
print("Evaluated mesh review OK")
