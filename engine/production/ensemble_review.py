"""Inter-character surface intersections and joint jumps on a reopened Production timeline."""

import json
import sys
from itertools import combinations
from math import acos, degrees
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.cinema.contact_review import mesh


def inspect(scene):
    rigs = [r for r in scene.objects if r.type == "ARMATURE" and r.name.startswith("Cast.")]
    if len(rigs) < 2:
        raise ValueError("Select an ensemble Production scene")
    deps = bpy.context.evaluated_depsgraph_get()
    collisions, peaks, previous = [], {}, {}
    children = {r: [o for o in r.children_recursive if o.type == "MESH"] for r in rigs}
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        cache = {}

        def tree(o, cache=cache):
            if o not in cache:
                geo = o.evaluated_get(deps).data
                triangles = np.empty(3 * len(geo.loop_triangles), dtype=np.int32)
                geo.loop_triangles.foreach_get("vertices", triangles)
                cache[o] = BVHTree.FromPolygons(mesh(o, deps), triangles.reshape(-1, 3), all_triangles=True)
            return cache[o]

        boxes = {}
        for r in rigs:
            for pb in r.evaluated_get(deps).pose.bones:
                key = r.name + "." + pb.name
                q = pb.matrix_basis.to_quaternion().normalized()
                if key in previous:
                    delta = degrees(2 * acos(min(1, abs(previous[key].dot(q)))))
                    if delta > peaks.get(key, [0])[0]:
                        peaks[key] = [round(delta, 3), frame]
                previous[key] = q
            visible, low, high = [], [], []
            for o in children[r]:
                obj = o.evaluated_get(deps)
                if obj.hide_render or not obj.data.polygons:
                    continue
                m = np.array(obj.matrix_world)
                pts = np.array(obj.bound_box) @ m[:3, :3].T + m[:3, 3]
                visible.append(o)
                low.append(pts.min(axis=0))
                high.append(pts.max(axis=0))
            if not visible:
                raise ValueError("Missing geometry for " + r.name)
            boxes[r] = visible, np.array(low), np.array(high)
        for a, b in combinations(rigs, 2):
            left, l, h = boxes[a]
            right, x, y = boxes[b]
            candidates = ((l[:, None] <= y) & (h[:, None] >= x)).all(axis=2)
            for i, j in zip(*np.where(candidates)):
                p, q = left[i], right[j]
                if tree(p).overlap(tree(q)):
                    collisions.append([frame, p.name, q.name])
    return dict(
        first=scene.frame_start, last=scene.frame_end, intersections=collisions, peak_degrees_per_frame=peaks
    )


if __name__ == "__main__":
    report = inspect(bpy.context.scene)
    path = Path(bpy.data.filepath).with_suffix(".ensemble.json")
    path.write_text(json.dumps(report, indent=2))
    print(
        report["intersections"][:10],
        sorted(report["peak_degrees_per_frame"].items(), key=lambda pair: -pair[1][0])[:10],
    )
