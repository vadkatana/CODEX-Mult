"""Tools for carried, airborne and hand-constrained poses. Import in Blender."""

from mathutils import Quaternion, Vector
from math import radians
from .body import Skeleton, aim
from .timing import ramp


def bank(pose, pitch):
    """Tilt the whole pose in world XZ after the limb solve, about its solved pelvis."""
    pose.bank = Quaternion((0, 1, 0), radians(pitch))


class FlightRig(Skeleton):
    def solve(self, pose):
        location, rotation, bases, marks = super().solve(pose)
        turn = getattr(pose, "bank", None)
        if turn is None or turn.angle < 1.0e-6:
            return location, rotation, bases, marks
        if any(foot.supports for foot in pose.feet.values()):
            raise ValueError("Airborne tilt conflicts with planted support")
        center = marks["hips"]
        for k, pos in marks.items():
            if isinstance(pos, Vector):
                marks[k] = center + turn @ (pos - center)
        return center + turn @ (location - center), turn @ rotation, bases, marks


def airborne(pose, delta, weight=1.0):
    """Blend feet toward offsets in world space with separate ankle pitch controls."""
    for side, (vec, pitch) in delta.items():
        sole = pose.feet[side]
        if weight > 0:
            sole.supports = sole.lock = False
            sole.pos = sole.pos.lerp(pose.hip + Vector(vec), weight)
            sole.pitch += (pitch - sole.pitch) * weight


def wrist_catch(holder, held, rig, hand, other, goal, weight, offset, held_pole, holder_pole):
    """Follow a moving wrist after IK. Offsets point from wrist to gripping palm in stage coordinates."""
    if not 0 <= weight <= 1:
        raise ValueError("Check grip influence")
    if weight == 0:
        return
    holder.transport = held.transport = True
    if getattr(held, "bank", None):
        goal = held.hip + held.bank.inverted() @ (goal - held.hip)
    aim(held, other, goal, weight, held_pole)
    markers = rig.solve(held)[-1]
    wrist = markers["wrist." + ("L" if other == 1 else "R")]
    aim(holder, hand, wrist + Vector(offset), weight, holder_pole)
    holder.curl = holder.curl * (1 - weight) + 0.94 * weight


def hit_stop(frame, at, slow_frames, factor):
    """Continuous local time remap, with smooth recovery to real time."""
    if slow_frames <= 0 or not 0 < factor <= 1:
        raise ValueError("Check timing")
    d = frame - at
    magnitude = abs(d)
    return at + d * (factor + (1 - factor) * ramp(magnitude, 0, slow_frames))


def secondary_keys(objects, markers, role, trigger_frames, amount=0.14):
    """Lag the free tips of skinned locks or loose hems with a damped follower, preserving the roots."""
    from .timing import Spring
    from math import sin

    blocks = []
    for i, ob in enumerate(objects):
        if ob.type != "MESH" or not len(ob.data.vertices):
            continue
        if not ob.data.shape_keys:
            ob.shape_key_add(name="Rest")
        key = ob.shape_key_add(name="Tip follow", from_mix=False)
        key.slider_min = -1
        z = [v.co.z for v in key.data]
        lo, hi = min(z), max(z)
        if hi - lo < 0.001:
            continue
        for v in key.data:
            fraction = min(1.0, (hi - v.co.z) / (hi - lo)) ** 1.9
            v.co.y += fraction * amount
            v.co.z += fraction * amount * 0.32
            v.co.x += fraction * amount * 0.24 * sin(i)
        blocks.append((key, Spring(), 14 + i % 6))
    head = [row[role]["head"] for row in markers]
    for i, pt in enumerate(head):
        previous = head[max(0, i - 1)]
        acceleration = pt[0] - 2 * previous[0] + head[max(0, i - 2)][0]
        wave = sum((1 - (i + 1 - f) / 7) ** 2 for f in trigger_frames if 0 <= i + 1 - f < 7)
        target = min(1.0, max(-1.0, 1.4 * (pt[0] - previous[0]) + 4.1 * acceleration + 0.96 * wave))
        for key, spring, rate in blocks:
            key.value = spring.tick(target, 30, rate, 0.49)
            key.keyframe_insert(data_path="value", frame=i + 1)
    return len(blocks)
