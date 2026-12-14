"""Reopen the baked actions. Measure world-space supports and evaluated mesh clearances."""

import bpy
import json
import sys
import math
from pathlib import Path
import numpy as np


def audit(job, test):
    baked = json.loads((job / (test + ".json")).read_text(encoding="utf-8"))["frames"]
    bpy.ops.wm.open_mainfile(filepath=str(job / (test + ".blend")), load_ui=False, use_scripts=False)
    s = bpy.context.scene
    assert (s.frame_start, s.frame_end, s.render.fps, s.render.fps_base) == (1, len(baked), 30, 1.0)
    assert not bpy.data.libraries
    rigs = {o["motion_role"]: o for o in s.objects if o.type == "ARMATURE"}
    assert set(rigs) == set(baked[0])
    children = {
        k: [o for o in a.children_recursive if o.type == "MESH" and not o.hide_render]
        for k, a in rigs.items()
    }
    offsets = {k: [] for k in rigs}
    probe = {}
    last = {}
    previous = {}
    angles = []
    drifts = []
    residuals = []
    bounds = []
    under = []
    for f, row in enumerate(baked, 1):
        s.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        camera = s.camera
        view = np.array(camera.matrix_world.inverted())
        view[0, :] /= camera.data.ortho_scale / 2
        view[1, :] /= camera.data.ortho_scale * 9 / 32
        for role, rig in rigs.items():
            actual = rig.evaluated_get(deps)
            for bone in actual.pose.bones:
                k = role, bone.name
                quat = bone.rotation_quaternion.copy()
                if k in previous:
                    angles.append(
                        (round(math.degrees(2 * math.acos(min(1.0, abs(quat.dot(previous[k]))))), 2), f, *k)
                    )
                previous[k] = quat
            for side in [".L", ".R"]:
                for name in ["hand", "foot"]:
                    bone = actual.pose.bones[name + side]
                    mark = actual.matrix_world @ (bone.tail if name == "hand" else bone.head)
                    residuals.append((math.dist(mark, row[role][name + side]), f, role, name + side))
                k = role, side
                if row[role]["slip" + side] is None:
                    last.pop(k, None)
                else:
                    a = actual.matrix_world @ bone.head
                    b = actual.matrix_world @ bone.tail
                    if k in last:
                        drifts.append(
                            (max(math.dist(a, last[k][0]), math.dist(b, last[k][1])), f, role, side)
                        )
                    else:
                        last[k] = (a, b)
            low = (100.0, "")
            limit = (0.0, "")
            for o in children[role]:
                ob = o.evaluated_get(deps)
                if not ob.data.vertices:
                    continue
                xyz = np.empty(3 * len(ob.data.vertices), dtype="f")
                ob.data.vertices.foreach_get("co", xyz)
                xyz = xyz.reshape(-1, 3)
                m = np.array(ob.matrix_world, dtype="f")
                z = float((xyz @ m[2, :3]).min() + m[2, 3])
                if z < low[0]:
                    low = (z, o.name)
                m = (view[:2] @ m).astype("f")
                w = max(float(np.max(np.abs(xyz @ m[j, :3] + m[j, 3]))) for j in (0, 1))
                if w > limit[0]:
                    limit = (w, o.name)
            offsets[role].append([round(low[0], 4), low[1], round(limit[0], 4), limit[1]])
            if low[0] < -0.025:
                under.append((round(low[0], 4), f, role, low[1]))
            if limit[0] > 1:
                bounds.append((round(limit[0], 4), f, role, limit[1]))
    report = dict(
        frames=len(baked),
        worst_drift=max(drifts, default=None),
        lock_samples=len(drifts),
        worst_residual=max(residuals),
        angle_peaks=sorted(angles, reverse=True)[:10],
        below=sorted(under),
        cropped=sorted(bounds, reverse=True),
        geometry=offsets,
    )
    (job / (test + ".audit.json")).write_text(json.dumps(report), encoding="utf-8")
    print(
        test,
        "drift",
        report["worst_drift"],
        "mark",
        report["worst_residual"],
        "turn",
        max(angles),
        "under",
        len(under),
        min(under, default=None),
        "crop",
        len(bounds),
        max(bounds, default=None),
        flush=True,
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    for pair in args:
        path = Path(pair).resolve()
        audit(path.parent, path.name)
