"""Re-bake only the body tracks of a reference shot, keeping the camera,
effects, visemes and the original mix. Run in Blender, never edits the input.
"""
import sys
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/"engine/cinema"), str(root/"engine/studio"), str(root)]
import acting
import director
from effects import feet
from story import profiles, read

original, project = (Path(arg).resolve() for arg in sys.argv[-2:])
plan = read(project/"plan.json")
source = director.contract.compile_story(director.load_story(original))
assert plan["id"] != source["id"]
source["id"] = plan["id"]
for sc in source["scenes"]:
    sc["locomotion"] = {}
assert source == plan, "For comparison, only change id and enable locomotion"
s = bpy.context.scene
assert s.render.fps == plan["fps"] and s.frame_end == director.validate(read(project/"story.json"))
assert len(plan["scenes"]) == 1
# Never seed the director's frames or overwrite its voice cache/progress.
project = project/"comparison"
if (project/"comparison.blend").exists():
    raise FileExistsError("Comparison already exists. Keep it with its renders.")
for directory in ("frames", "logs", "previews"):
    (project/directory).mkdir(parents=True,exist_ok=True)
director.save(project/"plan.json",plan)
sc = plan["scenes"][0]
cast = {k:bpy.data.objects["Cast."+k] for k in sc["cast"]}
cfg = profiles(plan)
tracks = acting.tracks(cast, sc, cfg, plan["fps"])
s.frame_set(1)
keys = {k:bpy.data.objects[a.name+".Viseme"].data.shape_keys.key_blocks for k,a in cast.items()}
shadow = sorted((o for o in s.objects if o.animation_data and o.name.startswith("Contact shadow") and .02 < o.location.z < .03), key=lambda o:o.name)
shadows = {k:shadow[i*3:i*3+3] for i,k in enumerate(cast)}
assert len(shadow) == 3*len(cast)
cues = {k:{} for k in cast}
for f in range(1,s.frame_end+1):
    s.frame_set(f)
    for k in cast:
        cues[k][str(f)] = {key.name:key.value for key in list(keys[k])[1:]}
director.save(project/"visemes.json",cues)
stats = []
errors = dict.fromkeys(cast, 0.)
s.frame_set(1)
for k,rig in cast.items():
    # Keep all face animation on the original shape key IDs.
    rig.animation_data.action = rig.animation_data.action.copy()
    rig.animation_data.action.name = "Motion."+k
for f in range(1,s.frame_end+1):
    marks = acting.act(cast,sc,f,cfg,cues,None,0,plan["fps"],tracks)
    feet(shadows,marks,f)
    for k,row in marks.items():
        errors[k] = max(errors[k],row['error.L'],row['error.R'])
    stats.append({k:{n:list(v) if not isinstance(v,(str,float)) else v for n,v in row.items()} for k,row in marks.items()})
director.save(project/"marks.json",stats)
director.save(project/"checks.json",dict(ik_error=errors,preview=[event["at"] for event in sc["cameras"]]))
s.frame_set(1)
s.render.filepath = "//frames/"
bpy.ops.wm.save_as_mainfile(filepath=str(project/"comparison.blend"),check_existing=True)
