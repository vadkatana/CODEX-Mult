"""Audit an edited continuous take in Blender. Does not alter the input scene."""

import bpy
import sys
import json
from pathlib import Path
from math import degrees, acos
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.cinema import contact_review


def patch(rig, side, deps):
    arm = rig.evaluated_get(deps)
    hand = arm.pose.bones["hand." + side]
    center = arm.matrix_world @ hand.tail
    limit = hand.length * 2.7
    clouds = []
    for obj in rig.children_recursive:
        if obj.hide_render or obj.type != "MESH":
            continue
        data = obj.evaluated_get(deps)
        if not len(data.data.polygons):
            continue
        pts = contact_review.mesh(obj, deps)
        if np.any(pts.min(axis=0) > np.array(center) + limit) or np.any(
            pts.max(axis=0) < np.array(center) - limit
        ):
            continue
        near = pts[np.sum((pts - np.array(center)) ** 2, axis=1) < limit**2]
        if len(near):
            clouds.append((obj.name, near))
    if not clouds:
        raise ValueError("No hand surfaces")
    return clouds


def distance(a, b):
    # Symmetric upper bound using actual vertices, not a penetration-depth estimate.
    from mathutils.kdtree import KDTree

    tree = KDTree(sum(len(pts) for _, pts in a))
    for i, (_, pts) in enumerate(a):
        for v in pts:
            tree.insert(v, i)
    tree.balance()
    gap = float("inf")
    for label, pts in b:
        for v in pts:
            _, i, d = tree.find(v)
            if d < gap:
                gap, pair = d, [a[i][0], label]
    return gap, pair


def inspect(scene, manifest, scale):
    rigs = {r["motion_role"]: r for r in scene.objects if r.type == "ARMATURE" and "motion_role" in r}
    deps = bpy.context.evaluated_depsgraph_get()
    if not rigs or bpy.data.libraries:
        raise ValueError("Missing rig or linked source")
    result = {"surfaces": [], "rigs": {}, "peaks": {}}
    original = scene.frame_current
    for cue in manifest["cues"]:
        for f in range(cue["at"], cue["at"] + cue["hold"]):
            scene.frame_set(f)
            gap, pair = distance(*(patch(rigs[k], s, deps) for k, s in cue["hands"].items()))
            result["surfaces"].append(
                dict(frame=f, closest_vertices_mm=round(gap * 1000 / scale, 3), meshes=pair)
            )
    last = {}
    for f in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        for k, r in rigs.items():
            for bone in r.evaluated_get(deps).pose.bones:
                key = k + "." + bone.name
                q = bone.matrix_basis.to_quaternion().normalized()
                if key in last:
                    angle = degrees(2 * acos(min(1.0, abs(last[key].dot(q)))))
                    if angle > result["peaks"].get(key, [0])[0]:
                        result["peaks"][key] = [round(angle, 3), f]
                last[key] = q
    for k, r in rigs.items():
        soles = []
        for s in (".L", ".R"):
            (o,) = [
                o
                for o in r.children_recursive
                if o.type == "MESH" and o.name.endswith(("Tread" + s, "Sole" + s))
            ]
            soles.append(o)
        row = contact_review.inspect(scene, r, soles, scene.frame_start, scene.frame_end)
        row["tracks"] = [t.name for t in r.animation_data.nla_tracks if not t.mute]
        result["rigs"][k] = row
        print(k, row["left"]["flags"], row["right"]["flags"], flush=True)
    scene.frame_set(original)
    return result


if __name__ == "__main__":
    source, dest, scale = sys.argv[sys.argv.index("--") + 1 :]
    result = inspect(bpy.context.scene, json.loads(Path(source).read_text("utf8")), float(scale))
    with Path(dest).open("x", encoding="utf8") as fp:
        json.dump(result, fp, indent=2)
