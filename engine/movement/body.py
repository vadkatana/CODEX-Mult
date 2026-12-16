"""Rig-specific rest transforms, body-space acting and world-space constraints.

Distances are in armature units. +Z is up. A neutral character looks down -Y.
Input angles are absolute relative to the facing frame, in degrees.
"""

from dataclasses import dataclass, field
from math import sqrt
from skeleton import rx, ry, rz, V
from stride import SIDES, roll
from support import hinge
from .timing import Spring


def ori(triple):
    pitch, yaw, lean = triple
    return rz(yaw) @ ry(lean) @ rx(pitch)


@dataclass
class Sole:
    pos: V
    yaw: float
    pitch: float = 0.0
    lock: bool = False
    supports: bool = False


@dataclass
class Pose:
    hip: V
    yaw: float
    feet: dict = field(default_factory=dict)
    arms: dict = field(default_factory=dict)
    goals: dict = field(default_factory=dict)
    face: dict = field(default_factory=dict)
    shrug: dict = field(default_factory=dict)
    pelvis: tuple = (0, 0, 0)
    chest: tuple = (0, 0, 0)
    head: tuple = (0, 0, 0)
    curl: float = 0.15
    cloth: float = 0.0
    spread: dict = field(default_factory=dict)
    transport: bool = False

    def relative(self, p):
        return self.hip + rz(self.yaw) @ V(p)


def plant(x, y, yaw, pitch=0.0, height=0.324, lift=0.0, lock=True):
    foot = V((x, y, lift)) + rz(yaw) @ roll(pitch, 1.0)
    foot.z += height - 0.3236
    return Sole(foot, yaw, pitch, lock and abs(pitch) < 0.01 and lift == 0.0, lock and lift == 0.0)


def aim(p, d, goal, weight=1.0, pole=None):
    p.goals[d] = (goal, weight, V(pole if pole is not None else (d * 0.76, 0.49, -0.64)))


def unitpair(u, v):
    return V(u).normalized(), V(v).normalized()


class Skeleton:
    def __init__(self, rig):
        self.rig = rig
        self.b = rig.data.bones
        self.rest = {k.name: k.matrix_local.to_quaternion() for k in self.b}
        self.hip = self.b["hips"].head_local.copy()
        self.sole = (
            self.b["foot.L"].head_local.z - 0.012 + (0.029 if self.b["foot.L"].head_local.z > 0.45 else 0.0)
        )
        self.follow = [Spring() for _ in range(3)]
        self.keys = [
            o.data.shape_keys.key_blocks
            for o in rig.children_recursive
            if o.type == "MESH" and o.data.shape_keys and "Sweep" in o.data.shape_keys.key_blocks
        ]
        self.prev = {}
        if any(abs(x - 1) > 1e-4 for x in rig.scale):
            raise ValueError("Expected normalized rig scale")

    def solve(self, p):
        bones = self.b
        yaw = rz(p.yaw)
        pelvis = yaw @ ori(p.pelvis)
        chest = yaw @ ori(p.chest)
        head = yaw @ ori(p.head)
        xy = p.hip.copy()
        # First resolve both reach limits at the pelvis. Never move a planted target.
        for _ in range(5):
            for d, side in SIDES:
                foot = p.feet[d]
                if not foot.supports:
                    continue
                a = bones["thigh" + side]
                reach = a.length + bones["shin" + side].length - 0.014
                delta = xy + pelvis @ (a.head_local - self.hip) - foot.pos
                if delta.length > reach:
                    if delta.xy.length < reach and delta.z > 0:
                        xy.z -= delta.z - sqrt(max(0, reach**2 - delta.xy.length_squared))
                    else:
                        xy -= delta.normalized() * (delta.length - reach)
        pos = xy - yaw @ self.hip
        rot = {}
        tails = {}
        bases = {}
        marks = {"hips": xy, "correction": (xy - p.hip).length}

        def origin(name):
            bone = bones[name]
            parent = bone.parent
            if parent is None:
                return xy
            return tails[parent.name] + rot[parent.name] @ (bone.head_local - parent.tail_local)

        def put(name, D):
            bone = bones[name]
            R = self.rest[name]
            par = rot[bone.parent.name] if bone.parent else yaw
            rot[name] = D
            bases[name] = R.inverted() @ par.inverted() @ D @ R
            tails[name] = origin(name) + D @ (bone.tail_local - bone.head_local)

        def point(name, axis):
            bone = bones[name]
            parent = rot[bone.parent.name]
            put(name, (parent @ (bone.tail_local - bone.head_local)).rotation_difference(axis) @ parent)

        put("hips", pelvis)
        put("spine", pelvis.slerp(chest, 0.59))
        put("chest", chest)
        put("neck", chest.slerp(head, 0.57))
        put("head", head)
        marks["head"] = origin("head") + head @ V((0, 0, 0.53))
        marks["chest"] = origin("chest") + chest @ V((0, 0, 0.34))
        for d, side in SIDES:
            a, b, c = ("thigh" + side, "shin" + side, "foot" + side)
            shoe = p.feet[d]
            target = shoe.pos.copy()
            if not shoe.supports:
                delta = origin(a) - target
                reach = bones[a].length + bones[b].length - 0.02
                if delta.z > 0 and delta.length > reach:
                    target.z = origin(a).z - sqrt(max(0.05, reach**2 - delta.xy.length_squared))
            u, v = hinge(
                target - origin(a),
                rz(shoe.yaw) @ rx(min(0, p.pelvis[0])) @ V((d * 0.16, -1, 0.13)),
                bones[a].length,
                bones[b].length,
                155,
            )
            point(a, u)
            point(b, v)
            put(c, rz(shoe.yaw) @ rx(shoe.pitch))
            marks[c] = origin(c)
            marks["knee" + side] = origin(b)
            marks["slip" + side] = (origin(c) - shoe.pos).length if shoe.lock else None
            a, b, c = ("upper_arm" + side, "forearm" + side, "hand" + side)
            shrug, reach = p.shrug.get(d, (0.0, 0.0))
            put("clavicle" + side, chest @ rz(-d * reach) @ ry(-d * shrug))
            shoulder = origin(a)
            marks["shoulder" + side] = shoulder
            u, v = p.arms[d]
            u, v = yaw @ u, yaw @ v
            if d in p.goals:
                goal, mix, pole = p.goals[d]
                first, second = hinge(
                    goal - shoulder, yaw @ pole, bones[a].length, bones[b].length + bones[c].length, 153
                )
                if p.transport:
                    # Carry the elbow frame through the IK blend before changing its bend.
                    from mathutils import Quaternion
                    lift = u.rotation_difference(first)
                    q = Quaternion().slerp(lift, mix)
                    v = q @ v.slerp(lift.inverted() @ second.normalized(), mix, v)
                    u = q @ u
                else:
                    u = u.slerp(first.normalized(), mix, u)
                    v = v.slerp(second.normalized(), mix, v)
            point(a, u)
            point(b, v)
            point(c, v)
            marks["elbow" + side] = origin(b)
            marks["wrist" + side] = origin(c)
            marks[c] = tails[c]
            if d in p.goals and p.goals[d][1] >= 0.999:
                marks["error" + side] = (tails[c] - p.goals[d][0]).length
            for i in range(4):
                name = "digit" + str(i) + side
                if name in bones:
                    put(name, rot[c] @ ry(d * p.curl * (35 + 4 * i)))
            if "thumb" + side in bones:
                put("thumb" + side, rot[c] @ rx(17 * p.curl))
        return pos, yaw, bases, marks

    def bake(self, p, f):
        pos, yaw, bases, marks = self.solve(p)
        rig = self.rig
        if p.spread:
            from acting import digit

            for side, weight in p.spread.items():
                for index in range(4):
                    name = f"digit{index}.{side}"
                    if name in bases:
                        bases[name] = digit(rig.pose.bones[name], bases[name], side, index, weight)
        rig.location = pos
        rig.keyframe_insert(data_path="location", frame=f)
        for name, quat in [("root", yaw), *bases.items()]:
            target = rig if name == "root" else rig.pose.bones[name]
            target.rotation_mode = "QUATERNION"
            if name in self.prev and quat.dot(self.prev[name]) < 0:
                quat.negate()
            target.rotation_quaternion = quat
            self.prev[name] = quat
            target.keyframe_insert(data_path="rotation_quaternion", frame=f, group=name)
        for k, value in p.face.items():
            if k in rig:
                rig[k] = float(min(1.0, max(0.0, value)))
                rig.keyframe_insert(data_path='["' + k + '"]', frame=f, group="Acting")
        if self.keys:
            a = self.follow[0].tick(p.cloth, 30, 19)
            b = self.follow[1].tick(a, 30, 15)
            c = self.follow[2].tick(b, 30, 11)
            for key, amount in {
                "Cuff clearance": 0.97,
                "Sweep": 0.27 + 0.54 * a,
                "Wind": 0.16 + 0.68 * b,
                "Return": max(0, c - a),
                "Gust": max(0, a - c) * 0.87,
                "Lift": max(0, b) * 0.72,
                "Lag.0": a,
                "Lag.1": b,
                "Lag.2": c,
                "Trailing pleats": 0.45 + 0.4 * c,
            }.items():
                for group in self.keys:
                    if key in group:
                        block = group[key]
                        block.value = min(block.slider_max, max(block.slider_min, amount))
                        block.keyframe_insert(data_path="value", frame=f)
        return marks
