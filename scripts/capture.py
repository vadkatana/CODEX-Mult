"""Offline MotionBuilder BVH/FBX -> normalized, cyclic Toon Factory motion curves.

Run in a fresh Blender process. No scene, armature or Action from the import
is linked into the film. See docs/animation.md for footage and rights.
"""
import hashlib
import json
import sys
from math import atan2, ceil
from pathlib import Path

import bpy
import addon_utils
from mathutils import Quaternion, Vector

# First contact, opposite contact, next contact. Frame 1 is the reference T.
TAKES = {
    "walk": ("02_01.bvh", 2, 69, 136, "L", "cf56db43157acc3d200b3d4215523f54d354a8926bea67e1f6c8031bd335ba7e"),
    "run": ("02_03.bvh", 54, 100, 149, "L", "6f4d38b92b041221030de2e1058903e0f7a8fa08f9c6c9efabf7df9a128011ac"),
    "sprint": ("09_01.bvh", 40, 84, 127, "R", "90641ccca814b9d8d59f63576a548bb5612477364462d142a9f741268fbe3b78"),
}
# Collapse twists and helper joints by taking the delta *between* mapped parents.
MAP = {"hips": "Hips", "spine": "Spine", "chest": "Spine1", "neck": "Neck1", "head": "Head"}
for side, prefix in (("L", "Left"), ("R", "Right")):
    for target, source in zip(("clavicle", "upper_arm", "forearm", "hand", "thigh", "shin", "foot"),
                              ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot")):
        MAP[target + "." + side] = prefix + source


def extract(path, hierarchy, start, middle, end, lead, *, mapping=None, rate=120,
            reference=1, action=None, preview=None):
    # With no middle strike keep the unmodified, non-cyclic motion.
    names = mapping if mapping is not None else MAP
    if set(names) != set(hierarchy) or len(set(names.values())) != len(hierarchy):
        raise ValueError("A one-to-one mapping for all target bones is required")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.suffix.lower() == ".bvh":
        addon_utils.enable("io_anim_bvh")
        bpy.ops.import_anim.bvh(filepath=str(path), axis_forward="-Z", axis_up="Y",
                               rotate_mode="QUATERNION", update_scene_fps=True)
    elif path.suffix.lower() == ".fbx":
        # Native importer. The default one-frame offset would lose the reference pose.
        bpy.ops.wm.fbx_import(filepath=str(path), anim_offset=0)
    elif path.suffix.lower() == ".glb":
        addon_utils.enable("io_scene_gltf2")
        bpy.context.scene.render.fps = rate
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif path.suffix.lower() == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    else:
        raise ValueError("Expected BVH, FBX, GLB or Blender Action")
    scene = bpy.context.scene
    rig, = (o for o in scene.objects if o.type == "ARMATURE")
    if action:
        take = bpy.data.actions.get(action)
        if take is None or len(take.slots) != 1:
            raise ValueError("Expected an existing single-slot Action")
        anim = rig.animation_data_create()
        anim.action = take
        anim.action_slot = take.slots[0]
        anim.use_nla = False
    if not rig.animation_data or not rig.animation_data.action or max(rig.scale)-min(rig.scale) > 1e-5:
        raise ValueError("Expected one animated, uniformly scaled armature")
    fps = scene.render.fps / scene.render.fps_base
    first_key, last_key = rig.animation_data.action.frame_range
    if (abs(fps - rate) > .01 or first_key > min(reference, start) + .01
            or last_key < max(reference, end) - .01):
        raise ValueError("Check capture rate and contact frames")
    bones = rig.pose.bones
    missing = set(names.values()).difference(bones.keys())
    if missing:
        raise ValueError("Missing bones: " + ", ".join(sorted(missing)))
    length = rig.scale.x * sum(bones[names[k]].length for k in ("thigh.L", "shin.L"))
    if length <= 1e-6:
        raise ValueError("Invalid scale")

    def sample(frame):
        scene.frame_set(int(frame), subframe=frame % 1)
        rot = {k: (rig.matrix_world @ bones[n].matrix).to_quaternion() for k, n in names.items()}
        return rig.matrix_world @ bones[names["hips"]].head, rot

    _, ref = sample(reference)
    first, _ = sample(start)
    last, _ = sample(end)
    travel = last - first
    if middle:
        align = Quaternion((0, 0, 1), -atan2(travel.x, -travel.y))
    else:
        # Keep the actor's entry heading in Director. Remove only the capture's
        # initial yaw, preserving all subsequent turns and relative translation.
        sample(start)
        axis = (rig.matrix_world @ bones[names["thigh.L"]].head
                - rig.matrix_world @ bones[names["thigh.R"]].head)
        if axis.xy.length < .01 * length:
            raise ValueError("Choose a start frame with an identifiable hip axis")
        align = Quaternion((0, 0, 1), -atan2(axis.y, axis.x))
    # Uniform phase knots, time-warp the two half-cycles independently.
    half = ceil((end - start) * 30 / fps / 2)
    count = 2 * half if middle else max(1, round((end-start)*30/fps))
    rows = []
    for i in range(count + 1):
        t = start + (end-start)*i/count
        if middle:
            a, b = (start, middle) if i < half else (middle, end)
            t = a + (b - a) * (i if i < half else i - half) / half
        hip, pose = sample(t)
        path_offset = travel * ((t-start)/(end-start)) if middle else Vector()
        root = align @ (hip - first - path_offset) / length
        delta = {k: align @ pose[k] @ ref[k].inverted() for k in names}
        local = {k: delta[p].inverted() @ delta[k] if p else delta[k] for k, p in hierarchy.items()}
        rows.append((root, local))
        if preview is not None:
            pts = [align @ (rig.matrix_world @ bones[names[k]].head - first - path_offset) / length
                   for k in hierarchy]
            preview.append([round(x, 5) for pt in pts for x in pt])
    if not middle:
        knots = [[round(x, 6) for v in (p, *pose.values()) for x in v] for p, pose in rows]
        return dict(seconds=round((end-start)/fps, 6), stride=round(travel.xy.length/length, 6), knots=knots)
    if preview is not None:
        preview.pop()
        if lead == "R":
            preview[:] = preview[half:] + preview[:half]

    # Remove capture drift and close the seam over four knots, preserving asymmetry.
    mean = sum((p for p, _ in rows[:-1]), Vector()) / (2 * half)
    knots = []
    for i, (p, pose) in enumerate(rows[:-1]):
        arr = list(p - mean)
        for k, q in pose.items():
            if min(i, 2 * half - i) < 3:
                seam = rows[0][1][k].slerp(rows[-1][1][k], .5)
                q = q.slerp(seam, 1 - min(i, 2 * half - i) / 3)
            if q.w < 0:
                q.negate()
            arr.extend(q)
        knots.append([round(x, 6) for x in arr])
    if lead == "R":
        knots = knots[half:] + knots[:half]
    return dict(seconds=round((end - start) / fps, 6),
                stride=round(travel.xy.length / length, 6), knots=knots)


def main(folder, output):
    root = Path(__file__).resolve().parents[1]
    bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                             load_ui=False, use_scripts=False)
    target = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    hierarchy = {k: (target.data.bones[k].parent.name if target.data.bones[k].parent else None) for k in MAP}
    data = {"parents": hierarchy}
    for gait, (name, a, b, c, lead, sha) in TAKES.items():
        path = folder / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("Unexpected capture: " + name)
        data[gait] = extract(path, hierarchy, a, b, c, lead)
    # One row per knot so diffs stay local.
    output.write_text(json.dumps(data, separators=(",", ":")).replace("],[", "],\n["), encoding="utf8", newline="\n")


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[-2:]))
