"""Measure both evaluated shoes on the baked scene, independently of IK targets.

For each adjacent pair during stance, measure the displacement of the SAME
material vertex, lowest at the midpoint. This follows the contact patch as
the shoe rolls. Sum the lengths (not the net displacement) until liftoff.
"""
import json
import sys
from pathlib import Path
from math import degrees

import bpy
import numpy as np


def mesh(obj, deps):
    obj = obj.evaluated_get(deps)
    points = np.empty(3*len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get("co", points)
    transform = np.array(obj.matrix_world)
    return points.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]


def measure(rig, samples, first, last):
    s = bpy.context.scene
    role = rig.name.split(".")[1]
    shoes = [bpy.data.objects[role+"_Sole."+side] for side in "LR"]
    for shoe in shoes:
        for mod in shoe.modifiers:
            if mod.type == "SUBSURF":
                mod.levels = mod.render_levels
    prev = {}
    report = {"flight":[], "bend_max":0, "root_acceleration":0, "bone_error":0}
    last_root = velocity = None
    for f in range(first, last+1):
        s.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        root = rig.matrix_world.translation.copy()
        if velocity is not None:
            report["root_acceleration"] = max(report["root_acceleration"], (root-last_root-velocity).length)
        if last_root is not None:
            velocity = root-last_root
        last_root = root
        airborne = True
        for side, obj in zip("LR",shoes):
            p = mesh(obj,deps)
            z = float(p[:,2].min())
            upper, lower, foot = (rig.pose.bones[name+"."+side] for name in ("thigh","shin","foot"))
            if side not in report:
                local = p @ np.array((rig.matrix_world @ foot.matrix @ foot.bone.matrix_local.inverted()).to_quaternion().to_matrix())
                report[side] = dict(length=float(np.ptp(local[:,1])), drift=0., penetration=0.,
                                    gap=0., pairs=0, heel=0, toe=0, flat=0, swing=0)
            for bone in (upper, lower, foot):
                report["bone_error"] = max(report["bone_error"], abs(bone.length-bone.bone.length))
            report["bend_max"] = max(report["bend_max"], degrees(upper.vector.angle(lower.vector)))
            row = report[side]
            row["penetration"] = max(row["penetration"],-z)
            # Original scene has no contact annotations. Its rest gap is .0124.
            state = samples[f-1][role]["contact."+side] if samples else ("flat" if z < .0135 else "swing")
            row[state] += 1
            if z < (.002 if samples else .0135):
                airborne = False
            if state == "swing":
                prev.pop(side,None)
                continue
            row["gap"] = max(row["gap"],z)
            drift = 0.
            if side in prev:
                old, drift = prev[side]
                j = np.argmin(old[:,2]+p[:,2])
                drift += float(np.linalg.norm(p[j,:2]-old[j,:2]))
                row["drift"] = max(row["drift"],drift)
                row["pairs"] += 1
            prev[side] = p, drift
        if airborne:
            report["flight"].append(f)
    return report


if __name__ == "__main__":
    scene = bpy.context.scene
    assert scene.render.fps == 30 and scene.render.fps_base == 1
    job = Path(bpy.data.filepath).parent
    original = "--baseline" in sys.argv
    marks = None if original else json.loads((job/"marks.json").read_text(encoding="utf-8"))
    ranges = sys.argv[sys.argv.index("--")+1:]
    result = {}
    for value in ranges:
        if value == "--baseline":
            continue
        actor, a, b = value.split(":")
        assert 1 <= int(a) < int(b) <= scene.frame_end
        result[value] = measure(bpy.data.objects["Cast."+actor],marks,int(a),int(b))
        print(value, result[value],flush=True)
    assert result
    if not original:
        (job/"support.json").write_text(json.dumps(result,indent=2))
        for key, metrics in result.items():
            for side in "LR":
                shoe = metrics[side]
                assert shoe["pairs"] and shoe["gap"] < .005*shoe["length"], (key,side,shoe)
                assert shoe["drift"] <= .01*shoe["length"], (key,side,shoe)
                assert shoe["penetration"] <= .005*shoe["length"], (key,side,shoe)
            assert metrics["bone_error"] < .0001 and metrics["bend_max"] < 149
