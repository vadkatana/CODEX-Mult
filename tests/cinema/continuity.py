"""Reopen a bake. Compare sampled camera, mouth shapes and body constraints.
Pass one lab blend, or the reference followed by the new comparison blend.
"""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def scan(file):
    bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False, use_scripts=False)
    s = bpy.context.scene
    actors = sorted(o.name for o in s.objects if o.type == "ARMATURE")
    assert s.render.fps==30 and s.render.fps_base==1 and not bpy.data.libraries
    rows = []
    issues = {}
    angles = {}
    plan = file.with_name("plan.json")
    cuts = {1}
    if plan.is_file():
        items = json.loads(plan.read_text(encoding="utf-8"))["scenes"]
        cuts.update(1+np.cumsum([sc["length"] for sc in items]))
    last, speed, rotations = {}, {}, {}
    peak_accel = peak_arc = 0.
    for f in range(1,s.frame_end+1):
        s.frame_set(f)
        if f in cuts:
            last.clear()
            speed.clear()
            rotations.clear()
        c = s.camera
        row = [*c.matrix_world.translation,*c.matrix_world.to_quaternion(),c.data.lens,
               c.data.shift_x,c.data.shift_y,c.data.dof.focus_distance,c.data.dof.aperture_fstop]
        deps = bpy.context.evaluated_depsgraph_get()
        for name in actors:
            rig = bpy.data.objects[name]
            role = name.split(".")[1]
            position = rig.matrix_world.translation.copy()
            if name in last:
                delta = position-last[name]
                if name in speed:
                    peak_accel = max(peak_accel,(delta-speed[name]).length/rig.scale.x)
                speed[name] = delta
            last[name] = position
            mouth = bpy.data.objects[name+".Viseme"].data.shape_keys.key_blocks
            row.extend(k.value for k in mouth)
            for side in (".L",".R"):
                for segment in ("thigh","shin"):
                    bone = rig.pose.bones[segment+side]
                    key = (name,bone.name)
                    rotation = (rig.matrix_world @ bone.matrix).to_quaternion()
                    if key in rotations:
                        arc = rotations[key].rotation_difference(rotation).angle
                        peak_arc = max(peak_arc,min(np.degrees(arc),360-np.degrees(arc)))
                    rotations[key] = rotation
                for top, bottom in (("upper_arm","forearm"),("thigh","shin")):
                    bend = rig.pose.bones[top+side].vector.angle(rig.pose.bones[bottom+side].vector)
                    angles[top] = max(angles.get(top,0),round(float(np.degrees(bend)),3))
            if s.frame_end==300 and 58<f<257:
                continue
            # Rigidly co-parented body meshes use the same local coordinates.
            trees = {}
            def tree(part):
                if part not in trees:
                    obj = bpy.data.objects[role+"_"+part]
                    assert obj.matrix_world == rig.matrix_world
                    trees[part] = BVHTree.FromObject(obj,deps)
                return trees[part]
            for side, other in ((".L",".R"),(".R",".L")):
                for source, targets in (("Palm",["Tank","Head","Trouser.L","Trouser.R"]),
                                        ("Sole",["Vamp"+other,"Trouser"+other]),
                                        ("Vamp",["Trouser"+other])):
                    for target in targets:
                        if tree(source+side).overlap(tree(target)):
                            issues.setdefault((role,source+side,target),[]).append(f)
            for part in ("Sole","Vamp"):
                if tree(part+".L").overlap(tree(part+".R")):
                    issues.setdefault((role,part+".L",part+".R"),[]).append(f)
        rows.append(row)
    print(file.name,"peak bend",angles,"overlap",issues,
          "leg change (deg)",round(peak_arc,3),"root acceleration",round(peak_accel,4),flush=True)
    return np.array(rows),issues,angles,peak_arc,peak_accel


paths = [Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:]]
assert len(paths) in (1,2)
if len(paths)==2:
    reference, known, *_ = scan(paths[0])
else:
    known = {}
result, issues, angles, arc, accel = scan(paths[-1])
if len(paths)==2:
    print("Maximum camera/shape difference",np.max(abs(result-reference)))
    assert np.allclose(reference,result,atol=1e-6,rtol=0)
assert max(angles.values())<=149.
# Include the seams between gaits, even when individual stance reports split there.
assert arc < 90 and accel < .18, (arc,accel)
for pair,frames in issues.items():
    assert set(frames).issubset(known.get(pair,())),(pair,frames)
print("OK",len(result))
