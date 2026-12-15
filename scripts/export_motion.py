"""Write an editable full-body strip on the public rig to a new local file."""
from pathlib import Path
import sys
import bpy
from mathutils import Matrix
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from engine.cinema.motion_bank import load,PARENTS
from engine.cinema.action_layer import layer

key,dest = sys.argv[sys.argv.index("--")+1:]
target = Path(dest).resolve()
if target.exists() or target.suffix != ".blend":
    raise ValueError("Use a new .blend filename")
record = load(key)
bpy.ops.wm.open_mainfile(filepath=str(root/"assets/characters/character_v2.blend"),
                         load_ui=False,use_scripts=False)
rig = bpy.data.objects["Cast.max"]
scene = bpy.context.scene
rig.animation_data_clear()
rig.location = (0,0,0)
rig.rotation_mode = "QUATERNION"
rig.rotation_quaternion = (1,0,0,0)
for bone in rig.pose.bones:
    bone.matrix_basis = Matrix.Identity(4)
    bone.rotation_mode = "QUATERNION"
scene.render.fps = 30
scene.render.fps_base = 1
strip = layer(rig,key,1,blend=0,upper=False,mapping={k:k for k in PARENTS})
scene.frame_start = 1
scene.frame_end = int(strip.frame_end)
scene.render.filepath = "//frames/"
for c in record["metadata"].get("contacts",[]):
    meta = record["metadata"]
    if meta["category"] not in ("walk","brisk","run","sprint"):
        scene.timeline_markers.new(c["joint"],frame=1+round((c["frame"]-meta["start"])*30/meta["fps"]))
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False)
