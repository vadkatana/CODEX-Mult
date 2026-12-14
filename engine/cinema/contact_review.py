"""Measure local Blender animation on evaluated meshes. Never save the input file."""
import argparse
import hashlib
import json
from math import acos, degrees, isfinite
from pathlib import Path
import sys
import tempfile

import numpy as np


def mesh(obj, deps):
    obj = obj.evaluated_get(deps)
    points = np.empty(3*len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get("co", points)
    transform = np.array(obj.matrix_world)
    world = points.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
    if not len(world) or not np.isfinite(world).all():
        raise ValueError("Empty or invalid sole geometry")
    return world


def increment(old, points):
    # Follow the same vertex across a frame pair. The lowest patch can roll
    # heel to toe, so comparing the two independent minima would count roll as slip.
    if old.shape != points.shape:
        raise ValueError("Changing topology during stance")
    j = np.argmin(old[:,2]+points[:,2])
    return float(np.linalg.norm(points[j,:2]-old[j,:2]))


def peak(row, key, value, frame):
    if key not in row or row[key]["value"] < value:
        row[key] = dict(value=value, frame=frame)


def inspect(scene, rig, soles, first, last, floor=0., marks=None, bones=()):
    """Marks map each absolute frame to a bool per shoe. Otherwise infer by height."""
    import bpy
    if not scene.frame_start <= first < last <= scene.frame_end or last-first >= 900:
        raise ValueError("Select 2–900 existing frames from a single continuous shot")
    if len(soles) != 2 or soles[0] == soles[1] or any(o.type != "MESH" for o in soles):
        raise ValueError("Select two distinct, fixed-topology sole meshes")
    if not isfinite(floor) or not 0 < scene.render.fps_base:
        raise ValueError("Check floor and frame rate")
    if rig.type != "ARMATURE" or any(name not in rig.pose.bones for name in bones):
        raise ValueError("Check rig and bone names")
    old_frame = scene.frame_current, scene.frame_subframe
    previous = {}
    angles = {}
    speed = {}
    shoes = [dict(steps=[], pairs=0), dict(steps=[], pairs=0)]
    deps = bpy.context.evaluated_depsgraph_get()
    try:
        for frame in range(first, last+1):
            scene.frame_set(frame)
            evaluated = rig.evaluated_get(deps)
            for name in bones:
                pose = evaluated.pose.bones[name]
                mat = pose.matrix
                if pose.parent:
                    mat = pose.parent.matrix.inverted_safe() @ mat
                q = mat.to_quaternion().normalized()
                if name in angles:
                    delta = degrees(2*acos(min(1., abs(q.dot(angles[name])))))
                    peak(speed, name, delta, frame)
                angles[name] = q
            for i, sole in enumerate(soles):
                row = shoes[i]
                points = mesh(sole, deps)
                if "length" not in row:
                    # Extent along the principal axis in the initial pose.
                    centered = points - points.mean(axis=0)
                    axis = np.linalg.eigh(centered.T @ centered)[1][:,-1]
                    row["length"] = float(np.ptp(centered @ axis))
                    if row["length"] <= 1e-6:
                        raise ValueError("Degenerate sole")
                length = row["length"]
                gap = float(points[:,2].min()) - floor
                peak(row, "penetration", max(0.,-gap)/length, frame)
                contact = marks[frame][i] if marks is not None else gap <= .005*length
                if not contact:
                    previous.pop(i, None)
                    continue
                peak(row, "gap", max(0.,gap)/length, frame)
                if i not in previous:
                    row["steps"].append(dict(first=frame, last=frame, drift=0.))
                else:
                    drift = increment(previous[i],points)/length
                    step = row["steps"][-1]
                    step["last"] = frame
                    step["drift"] += drift
                    peak(row, "slip_pair", drift, frame)
                    row["pairs"] += 1
                previous[i] = points
    finally:
        scene.frame_set(old_frame[0], subframe=old_frame[1])
    for row in shoes:
        worst = max(row["steps"], key=lambda s:s["drift"], default=None)
        row["worst"] = worst
        row["flags"] = []
        if not row["pairs"]:
            row["flags"].append("insufficient_contact")
        if worst and worst["drift"] > .01:
            row["flags"].append("slip")
        if row["penetration"]["value"] > .005:
            row["flags"].append("penetration")
        if marks is not None and row.get("gap",{}).get("value",0) > .005:
            row["flags"].append("gap")
    return dict(first=first,last=last,fps=scene.render.fps/scene.render.fps_base,
                contact_source="marks" if marks is not None else "estimated",
                floor=floor, units="sole lengths", left=shoes[0],right=shoes[1],
                peak_degrees_per_frame=speed)


def main():
    import bpy
    cli = argparse.ArgumentParser()
    cli.add_argument("--rig", required=True)
    cli.add_argument("--soles", nargs=2, required=True, metavar=("LEFT", "RIGHT"))
    cli.add_argument("--frames", type=int, nargs=2, required=True)
    cli.add_argument("--floor", type=float, default=0.)
    cli.add_argument("--bone", action="append", default=[])
    cli.add_argument("--director-role", help="Read contact states from the adjacent marks.json")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene = bpy.context.scene
    blend = Path(bpy.data.filepath)
    marks = None
    if args.director_role:
        rows = json.loads(blend.with_name("marks.json").read_text(encoding="utf-8-sig"))
        if len(rows) != scene.frame_end or scene.frame_start != 1:
            raise ValueError("Check scene and marks length")
        marks = {}
        for f, row in enumerate(rows,1):
            if args.frames[0] <= f <= args.frames[1]:
                pair = [row[args.director_role]["contact."+s] for s in "LR"]
                if not set(pair) <= {"swing","toe","heel","flat"}:
                    raise ValueError("Unknown contact state")
                marks[f] = [state != "swing" for state in pair]
    result = inspect(scene, scene.objects[args.rig], [scene.objects[n] for n in args.soles],
                     *args.frames, args.floor, marks, args.bone)
    with blend.open("rb") as stream:
        result["scene_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    result["blender"] = bpy.app.version_string
    result["rig"], result["soles"] = args.rig, args.soles
    folder = Path(__file__).resolve().parents[2]/"temp"/"contact-review"
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", dir=folder, suffix=".json", encoding="utf-8", delete=False) as out:
        json.dump(result, out, indent=2, ensure_ascii=False, allow_nan=False)
    for side in ("left","right"):
        row = result[side]
        print(side, row["flags"], row["worst"])
    print("Local review:", out.name)


if __name__ == "__main__":
    main()
