"""Three synchronized projections of one baked performance, in one Eevee pass.
Open a single-actor Animation Lab revision's scene.blend, then -P this script.
Never saves changes to the opened file.
"""
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/"engine/studio"), str(root/"engine/cinema")]
from geometry import box
from skeleton import rz
from stride import Track, Strides
from story import profiles, read

s = bpy.context.scene
job = Path(bpy.data.filepath).parent
plan = read(job/"plan.json")
actor, = plan["characters"]
rig = bpy.data.objects["Cast."+actor]
assert all(sc["location"] == "animation_lab" for sc in plan["scenes"])
collection = bpy.data.collections.new("Performance")
for obj in list(s.objects):
    if obj == rig or obj.parent == rig or obj.name.startswith("Contact shadow"):
        collection.objects.link(obj)
        for group in list(obj.users_collection):
            if group != collection:
                group.objects.unlink(obj)
    elif obj.type not in ("LIGHT", "CAMERA"):
        obj.animation_data_clear()
        obj.hide_render = True

cam = s.camera
cam.animation_data_clear()
cam.data.animation_data_clear()
cam.data.type = "ORTHO"
cam.data.ortho_scale = 14.4
cam.data.dof.use_dof = False
cam.location = (0, -25, 6.7)
cam.rotation_quaternion = (Vector((0,0,3.04))-cam.location).to_track_quat("-Z","Y")
cam.data.shift_x = cam.data.shift_y = 0
s.render.use_persistent_data = True
s.render.simplify_subdivision_render = 1  # diagnostic stage only, never the film
box("Deck",(0,0,-.06),(32,13,.12),"273950")
box("Horizon",(0,6.45,.02),(32,.1,.04),"6990aa")
panels = []
for i, angle in enumerate((0,90,42)):
    x = (i-1)*4.8
    view = bpy.data.objects.new("Lab view", None)
    view.instance_type = "COLLECTION"
    view.instance_collection = collection
    s.collection.objects.link(view)
    view.rotation_euler.z = math.radians(angle)
    # Ruler follows world translation, never the leaning/swaying pelvis.
    ticks = [box("Tick",(x,0,.005),(.028,11,.008),"49647e") for _ in range(5)]
    marks = [box("Mark",(x,0,.005),(4.77,.028,.008),"49647e") for _ in range(13)]
    panels.append((view,x,rz(angle),ticks,marks))

def positions():
    for scene in plan["scenes"]:
        track = Track(scene, actor, rig, profiles(plan)[actor], plan["fps"])
        for f in range(1,scene["length"]+1):
            pos = track.origin
            for start,end,path,dest,_ in track.parts:
                if f < start:
                    break
                if f <= end and isinstance(path,Strides):
                    pos = path.position(f)
                    break
                pos = dest
            yield pos

selection = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
folder = job/("lab_preview" if selection else "lab")
folder.mkdir(exist_ok=True)
for f, pos in enumerate(positions(),1):
    if selection and str(f) not in selection:
        continue
    if (job/"cancel").exists():
        break
    file = folder/f"{f:06d}.png"
    if file.exists():
        continue
    start = time.perf_counter()
    s.frame_set(f)
    for view,x,q,ticks,marks in panels:
        shift = -(q @ pos)
        view.location = Vector((x,0,0))+shift
        for i, obj in enumerate(ticks):
            obj.location.x = x-2.4+(i+shift.x)%5
            obj.hide_render = obj.location.x>x+2.39
        for i, obj in enumerate(marks):
            obj.location.y = -6.5+(i+shift.y)%13
    s.render.filepath = str(folder/"pending.png")
    bpy.ops.render.render(write_still=True)
    (folder/"pending.png").replace(file)
    with (folder/"times.csv").open("a") as out:
        print(f, round(time.perf_counter()-start,4), sep=",", file=out)
