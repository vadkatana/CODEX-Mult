"""Read back keyed Production contacts from the saved scene. No rendering."""
import math

from . import interaction


def surface(rig, side, deps, scale):
    """Evaluated skin triangles influenced by the selected hand or its digits."""
    from mathutils.bvhtree import BVHTree

    names = {name+"."+side for name in ("hand", "thumb", "digit0", "digit1", "digit2", "digit3")}
    points, faces = [], []
    for child in rig.children_recursive:
        if child.type != "MESH" or child.hide_render:
            continue
        groups = {g.index for g in child.vertex_groups if g.name in names}
        if not groups:
            continue
        obj = child.evaluated_get(deps)
        mesh = obj.data
        indices = {}
        world = obj.matrix_world
        for v in mesh.vertices:
            if any(g.group in groups and g.weight > .05 for g in v.groups):
                indices[v.index] = len(points)
                points.append(world @ v.co / scale)
        for tri in mesh.loop_triangles:
            if all(i in indices for i in tri.vertices):
                faces.append(tuple(indices[i] for i in tri.vertices))
    if faces:
        return BVHTree.FromPolygons(points, faces, all_triangles=True), points


def geometry(first, second):
    if not first or not second:
        return dict(overlap=None, surface_mm=None)
    a, left = first
    b, right = second
    if a.overlap(b):
        return dict(overlap=True, surface_mm=0.)
    # Vertex to opposite triangle in both directions. An upper bound, not exact
    # edge-to-edge distance or a penetration depth.
    best = math.inf
    for tree, points in ((a, right), (b, left)):
        for v in points:
            distance = tree.find_nearest(v, best)[3]
            if distance is not None:
                best = distance
    return dict(overlap=False, surface_mm=round(1000*best, 3))


def review(scene_path, rows, scale):
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(scene_path), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    result = []
    for row in rows:
        for event in row["staging"].get("contacts", []):
            at, pre, hold, post = interaction.timing(event)
            pair = [(scene.objects["Cast."+name], side) for name,side in event["hands"].items()]
            positions = [row["cast"][name] for name in event["hands"]]
            axis = [positions[1][i]-positions[0][i] for i in (0, 1)]
            length = math.hypot(*axis)
            for f in range(at-pre, at+hold+post):
                scene.frame_set(row["first"]+f-1)
                deps = bpy.context.evaluated_depsgraph_get()
                tips = [rig.matrix_world @ rig.pose.bones["hand."+side].tail / scale for rig,side in pair]
                record = interaction.measure(row, event, f, tips)
                signed = sum(x*y for x,y in zip(axis, tips[1]-tips[0]))
                record.update(hands=event["hands"], at=at,
                              axial_mm=round(1000*signed/length, 3) if length else None)
                record.update(geometry(*(surface(rig,side,deps,scale) for rig,side in pair)))
                result.append(record)
    return result
