import json
from pathlib import Path
import sys
import bpy
root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
from engine.cinema.expression_map import apply,parse

bpy.ops.object.armature_add()
rig = bpy.context.object
control = rig.pose.bones[0]
control["Arc"] = 0.
bpy.ops.mesh.primitive_cube_add()
obj = bpy.context.object
obj.parent = rig
obj["tf_face_id"] = "Mask"
obj.shape_key_add(name="Basis")
key = obj.shape_key_add(name="Lid_R")
binding = [dict(channel="blink",shape="Mask",key=key.name),
           dict(channel="tilt",bone=control.name,key="Arc",gain=-.1)]
rig["tf_expression_map"] = json.dumps(binding)
for f in (1,7,12):
    apply(rig,dict(blink=f/10),(0,0,0,0,f),0,0,f)
for f in (7,1,12):
    bpy.context.scene.frame_set(f)
    assert abs(key.value-min(f/10,1))<.001 and abs(control["Arc"]+f/10)<.001
for bad in (binding*2,[dict(binding[0],channel="unknown")],[dict(binding[1],path="forbidden")]):
    try:
        parse(json.dumps(bad))
    except ValueError:
        continue
    raise AssertionError("Invalid binding accepted")
print("Mapped Shape Keys and pose property keys OK")
