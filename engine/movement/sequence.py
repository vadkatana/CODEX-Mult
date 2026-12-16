"""Tools for a continuous performance across editorial cuts on local production rigs."""

from functools import lru_cache
import math
from mathutils import Vector as V, Quaternion
from engine.cinema import motion_bank, action_layer
from engine.production import drama, interaction
from .timing import ramp
from .body import aim
from stride import sample, SIDES
from skeleton import X


@lru_cache(maxsize=1)
def take_keys():
    return {
        i["metadata"]["take"]: i["key"]
        for i in motion_bank.inventory()["items"]
        if i["metadata"].get("take")
    }


@lru_cache(maxsize=12)
def samples(take):
    return motion_bank.load(take_keys()[take])["clip"]["knots"]


def capture_window(p, take, f, at, sample_frame, before, after, weight, side=None, rate=1.0):
    """Match the marked source sample to an editorial beat. IK runs after this pass."""
    if not at - before < f < at + after:
        return
    rows = samples(take)
    x = sample_frame - 1 + (f - at) * rate
    if not 0 <= x <= len(rows) - 1:
        raise ValueError(f"Outside capture {take} at {x}")
    w = weight * (ramp(f, at - before, at) - ramp(f, at, at + after))
    _, pose = sample(rows, x)
    e = pose["chest"].to_euler()
    # Use bounded torso residuals instead of copying capture facing onto the actor.
    p.chest = tuple(
        a + max(-16.0, min(16.0, math.degrees(b))) * w for a, b in zip(p.chest, (e.x, e.z, e.y))
    )
    for d, suffix in SIDES:
        if side is not None and d != side:
            continue
        dest = p.arms[d]
        u, v = (pose[n + suffix] @ (d * X) for n in ("upper_arm", "forearm"))
        lift = dest[0].rotation_difference(u)
        q = Quaternion().slerp(lift, w)
        p.arms[d] = (q @ dest[0], q @ dest[1].slerp(lift.inverted() @ v, w, dest[1]))


def stage_contact(poses, event, frame, scale, poles=None):
    """Resolve a common spacetime target with separate calibrated palm offsets."""
    anchors = {k: list(p.hip / scale) for k, p in poses.items()}
    for role in event["hands"]:
        body = interaction.pose(event, role, frame)
        if not body:
            continue
        d, w, *_ = body
        target, mix = interaction.trajectory(event, anchors, role, frame, w)
        if mix > 0:
            poses[role].transport = True
            aim(poses[role], d, V(target) * scale, mix, (poles or {}).get(role))


def compose(scene, cuts, frame, marks, follow=1.0):
    """Use Production's shot timing with optional weighted targets and auto fitting.
    A cut's eye/to/aim are in stage units. Tracking is applied to camera and aim together.
    """
    cam = scene.camera
    shot = next(row for row in cuts if row["at"] <= frame <= row["end"])
    spec = drama.camera(cuts, frame)
    target = V(spec["aim"])
    eye = V(spec["eye"])
    if shot.get("watch"):
        points = [(marks[role][bone], w) for role, bone, w in shot["watch"]]
        center = sum((v * w for v, w in points), V()) / sum(w for _, w in points)
        delta = (center - target) * follow
        delta = V([v * weight for v, weight in zip(delta, shot.get("follow", (1, 1, 1)))])
        target += delta
        eye += delta * shot.get("truck", 0.55)
    q = (target - eye).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(shot.get("roll", 0)))
    lens = spec["lens"]
    if shot.get("fit"):
        # Compute the minimum pullback for every selected articulated joint.
        tx = cam.data.sensor_width / (2 * lens)
        ty = tx * scene.render.resolution_y / scene.render.resolution_x
        extra = 0.0
        for role, bone, radius in shot["fit"]:
            x, y, z = q.inverted() @ (marks[role][bone] - eye)
            extra = max(extra, z + (abs(x) + radius) / tx, z + (abs(y) + radius) / ty)
        eye += q @ V((0, 0, extra))
    if cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.location = eye
    cam.rotation_quaternion = q
    cam.data.lens = lens
    cam.data.dof.focus_distance = (eye - target).length
    for ob, key in [
        (cam, "location"),
        (cam, "rotation_quaternion"),
        (cam.data, "lens"),
        (cam.data.dof, "focus_distance"),
    ]:
        ob.keyframe_insert(data_path=key, frame=frame)


def stack(rig, clips):
    """Move the baked base Action to NLA, then restrict each imported strip to a bone mask."""
    anim = rig.animation_data
    action, slot = anim.action, anim.action_slot
    anim.action = None
    base = anim.nla_tracks.new()
    base.name = "Performance / body and contacts"
    strip = base.strips.new(base.name, int(action.frame_range[0]), action)
    strip.action_slot = slot
    for item in clips:
        key = item["key"] if "key" in item else take_keys()[item["take"]]
        clip = action_layer.layer(rig, key, item["at"], frames=item["frames"], blend=item["blend"])
        allowed = {rig.pose.bones[name].path_from_id("rotation_quaternion") for name in item["mask"]}
        bag = clip.action.layers[0].strips[0].channelbag(clip.action_slot)
        for curve in list(bag.fcurves):
            if curve.data_path not in allowed:
                bag.fcurves.remove(curve)
        if not len(bag.fcurves):
            raise ValueError("Empty NLA mask")
        clip.use_animated_influence = True
        for frame, value in [
            (clip.frame_start, 0),
            (clip.frame_start + item["blend"], item["mix"]),
            (clip.frame_end - item["blend"], item["mix"]),
            (clip.frame_end, 0),
        ]:
            clip.influence = value
            clip.keyframe_insert(data_path="influence", frame=frame)
    return base
