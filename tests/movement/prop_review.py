"""Blender CLI. Measure evaluated triangle overlaps with prop groups over requested contact windows."""

import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.cinema.contact_review import mesh


def scan(scene, role, prop, first, last):
    if not scene.frame_start <= first <= last <= scene.frame_end:
        raise ValueError("Invalid impact window")
    deps = bpy.context.evaluated_depsgraph_get()
    (rig,) = [obj for obj in scene.objects if obj.type == "ARMATURE" and obj.get("motion_role") == role]
    props = [o for o in scene.objects if o.name.startswith(prop) and o.type == "MESH"]
    if prop in scene.objects:
        props.extend(o for o in scene.objects[prop].children_recursive if o.type == "MESH")
    if not props:
        raise ValueError("Missing geometry")
    rows = {}
    for f in range(first, last + 1):
        scene.frame_set(f)
        cache = {}

        def tree(o):
            if o not in cache:
                geo = o.evaluated_get(deps).data
                tri = np.empty(3 * len(geo.loop_triangles), dtype=np.int32)
                geo.loop_triangles.foreach_get("vertices", tri)
                cache[o] = BVHTree.FromPolygons(mesh(o, deps), tri.reshape(-1, 3), all_triangles=True)
            return cache[o]

        def bounds(objects):
            group = []
            lows = []
            highs = []
            for o in objects:
                obj = o.evaluated_get(deps)
                if obj.type != "MESH" or obj.hide_render or not obj.data.polygons:
                    continue
                matrix = np.array(obj.matrix_world)
                pts = np.array(obj.bound_box) @ matrix[:3, :3].T + matrix[:3, 3]
                lows.append(pts.min(axis=0))
                highs.append(pts.max(axis=0))
                group.append(o)
            return group, np.array(lows), np.array(highs)

        actor, low, high = bounds(rig.children_recursive)
        targets, lo, hi = bounds(props)
        if not actor or not targets:
            raise ValueError("No visible surfaces")
        check = ((low[:, None] <= hi) & (high[:, None] >= lo)).all(axis=2)
        pairs = []
        for i, j in zip(*np.where(check)):
            if tree(actor[i]).overlap(tree(targets[j])):
                pairs.append([actor[i].name, targets[j].name])
        rows[f] = pairs
    return rows


if __name__ == "__main__":
    config, dest = sys.argv[sys.argv.index("--") + 1 :]
    result = [scan(bpy.context.scene, *spec) for spec in json.loads(Path(config).read_text("utf-8-sig"))]
    with Path(dest).open("x") as out:
        json.dump(result, out)
    for row in result:
        print("intersecting frames", [f for f, l in row.items() if l])
