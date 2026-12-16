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


def inspect(scene, config=None):
    original = scene.frame_current, scene.frame_subframe
    try:
        return scan(scene, {} if config is None else config)
    finally:
        scene.frame_set(original[0], subframe=original[1])


def scan(scene, cfg):
    from engine.production import continuity, inspection

    shots = inspection.validate(cfg, scene.frame_start, scene.frame_end)
    objects = scene.objects
    labels = cfg.get("roots") or [
        r.name for r in objects if r.type == "ARMATURE" and (r.name.startswith("Cast.") or "motion_role" in r)
    ]
    roots = [objects[k] for k in labels]
    if not roots:
        raise ValueError("Select actor or prop roots")
    children = {r: [o for o in [r, *r.children_recursive] if o.type == "MESH"] for r in roots}
    flat = [m for group in children.values() for m in group]
    if len(set(flat)) != len(flat) or any(not v for v in children.values()):
        raise ValueError("Roots must own disjoint, nonempty mesh groups")
    if len(roots) < 2 and not any(cfg.get(k) for k in ("contacts", "visibility", "shots", "deformations")):
        raise ValueError("Expected multiple roots or explicit checks")
    for rule in cfg.get("allowed", []):
        if any(objects[k] not in flat for k in rule["meshes"]):
            raise ValueError("Allowed mesh outside checked groups")
    scale = 1000 / cfg.get("units_per_meter", 1)
    deps = bpy.context.evaluated_depsgraph_get()
    issues, collisions, peaks, previous = [], [], {}, {}
    axis, anchors, tracked, stats = [], {}, {}, {}
    rest = {}
    cuts = {s["first"]: s for s in shots[1:]}

    def angle(a, b):
        return degrees(2 * acos(min(1, abs(a.normalized().dot(b.normalized())))))

    def active(cue):
        return cue["first"] <= frame <= cue["last"]

    def issue(kind, subject, value=None):
        record = dict(frame=frame, kind=kind, subject=subject)
        if value is not None:
            record["value"] = round(value, 4)
        issues.append(record)

    def evaluated(name):
        return objects[name].evaluated_get(deps)

    def tree(o):
        if o not in cache:
            geo = o.evaluated_get(deps).data
            triangles = np.empty(3 * len(geo.loop_triangles), dtype=np.int32)
            geo.loop_triangles.foreach_get("vertices", triangles)
            cache[o] = BVHTree.FromPolygons(mesh(o, deps), triangles.reshape(-1, 3), all_triangles=True)
        return cache[o]

    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        cache = {}
        cut = cuts.get(frame)
        if cut and cut.get("jump"):
            axis.clear()
            previous.clear()
            anchors.clear()
        if cfg.get("axis") and (cut or frame + 1 in cuts):
            if not scene.camera:
                raise ValueError("Missing active camera")
            pair = cfg["axis"]
            points = {k: {"face": evaluated(k).matrix_world.translation} for k in pair}
            shot = next(s for s in shots if active(s))
            axis.append(
                continuity.sample(
                    pair, points, evaluated(scene.camera.name).matrix_world.translation, frame, shot["id"]
                )
            )
            for warning in continuity.audit(axis[-2:]):
                issue("axis", warning["shot"])
        for i, c in enumerate(cfg.get("deformations", [])):
            if frame != c["reference"] and not active(c):
                continue
            obj = evaluated(c["object"])
            points = obj.data.vertices
            if frame == c["reference"]:
                rest[i] = (len(points), points[c["vertex"]].co.copy())
            if active(c):
                count, base = rest[i]
                if count != len(points):
                    issue("topology", obj.name)
                    continue
                # Discard rigid object motion. Probe displacement in the current world scale.
                displacement = obj.matrix_world.to_3x3() @ (points[c["vertex"]].co - base)
                mm = displacement.length * scale
                if mm < c["min_mm"] or mm > c.get("max_mm", float("inf")):
                    issue("deformation_mm", obj.name, mm)
        for c in cfg.get("visibility", []):
            if active(c) and bool(evaluated(c["object"]).hide_render) == c["visible"]:
                issue("visibility", c["object"])
        for c in cfg.get("contacts", []):
            if not active(c):
                continue
            label = c["id"]
            probe, target = evaluated(c["probe"]), evaluated(c["target"])
            if target.type != "MESH":
                raise ValueError("Expected mesh target " + c["target"])
            row = stats.setdefault(label, dict(samples=0, missing=0, max_slip_mm=0))
            if target.hide_render or not target.data.polygons or (probe.type == "MESH" and probe.hide_render):
                issue("missing_surface", label)
                row["missing"] += 1
                continue
            point = probe.matrix_world.translation.copy()
            if "vertex" in c:
                point = probe.matrix_world @ probe.data.vertices[c["vertex"]].co
            if "bone" in c:
                point = probe.matrix_world @ probe.pose.bones[c["bone"]].tail
            nearest = tree(objects[c["target"]]).find_nearest(point)
            if nearest[0] is None:
                raise ValueError("Invalid surface " + label)
            gap = nearest[3] * scale
            row["samples"] += 1
            row["min_mm"] = min(row.get("min_mm", gap), gap)
            row["max_mm"] = max(row.get("max_mm", gap), gap)
            if gap > c.get("max_mm", float("inf")):
                issue("gap_mm", label, gap)
            if gap < c.get("min_mm", 0):
                issue("clearance_mm", label, gap)
            if "slip_mm" in c:
                mat = target.matrix_world
                if label not in anchors:
                    anchors[label] = mat.inverted() @ point
                slip = (mat @ anchors[label] - point).length * scale
                row["max_slip_mm"] = max(row["max_slip_mm"], slip)
                if slip > c["slip_mm"]:
                    issue("anchor_drift_mm", label, slip)
        boxes = {}
        for r in roots:
            root = r.evaluated_get(deps)
            mat = root.matrix_world.copy()
            if cut and not cut.get("jump"):
                old = tracked[r]
                step = (mat.translation - old.translation).length * scale
                turn = angle(mat.to_quaternion(), old.to_quaternion())
                if step > cfg.get("max_step_mm", 250):
                    issue("cut_step_mm", r.name, step)
                if turn > cfg.get("max_turn_deg", 45):
                    issue("cut_turn_deg", r.name, turn)
            tracked[r] = mat
            for pb in root.pose.bones if root.type == "ARMATURE" else ():
                key = r.name + "." + pb.name
                # Evaluated parent-relative pose includes IK/constraints, unlike matrix_basis.
                pose = pb.matrix if not pb.parent else pb.parent.matrix.inverted_safe() @ pb.matrix
                q = pose.to_quaternion().normalized()
                if key in previous:
                    delta = angle(previous[key], q)
                    if delta > peaks.get(key, [0])[0]:
                        peaks[key] = [round(delta, 3), frame]
                    if delta > cfg.get("max_joint_deg", 45):
                        issue("joint_deg", key, delta)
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
                if root.type == "ARMATURE":
                    issue("missing_actor", r.name)
                continue
            boxes[r] = visible, np.array(low), np.array(high)
        for a, b in combinations(boxes, 2):
            left, l, h = boxes[a]
            right, x, y = boxes[b]
            candidates = ((l[:, None] <= y) & (h[:, None] >= x)).all(axis=2)
            for i, j in zip(*np.where(candidates)):
                p, q = left[i], right[j]
                if tree(p).overlap(tree(q)):
                    collisions.append([frame, p.name, q.name])

                    if not any(
                        active(c) and set(c["meshes"]) == {p.name, q.name} for c in cfg.get("allowed", [])
                    ):
                        issue("intersection", [p.name, q.name])
    return dict(
        first=scene.frame_start,
        last=scene.frame_end,
        shots=shots,
        intersections=collisions,
        peak_degrees_per_frame=peaks,
        contacts=stats,
        issues=issues,
        fps=scene.render.fps / scene.render.fps_base,
    )


if __name__ == "__main__":
    from engine.production.quality import digest

    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(args) == 3:
        bpy.ops.wm.open_mainfile(filepath=str(Path(args.pop(0)).resolve()), load_ui=False, use_scripts=False)
    if len(args) not in (0, 2):
        raise ValueError("Expected -- contract.json output.json")
    source = Path(bpy.data.filepath)
    cfg = json.loads(Path(args[0]).read_text(encoding="utf-8-sig")) if args else {}
    output = Path(args[1]) if args else source.with_suffix(".ensemble.json")
    identity = digest(source)
    report = inspect(bpy.context.scene, cfg)
    if identity != digest(source):
        raise ValueError("Scene changed during inspection")
    report.update(scene_sha256=identity, contract=cfg)
    with output.open("x" if args else "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print("Reviewed", report["last"] - report["first"] + 1, "frames. Findings", len(report["issues"]))
