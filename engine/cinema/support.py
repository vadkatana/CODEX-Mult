"""V2 constraints. Preserve V1's FK, action poses and revision fingerprints."""
from math import cos, radians, sqrt
from skeleton import Q, V, Z, rx, ry, rz, solve
from stride import SIDES


def hinge(axis, pole, a, b, max_bend):
    """Two rigid segments in the pole plane. Keep a little flex at extension."""
    length = max(sqrt(a*a+b*b+2*a*b*cos(radians(max_bend))), min(a+b-.002, axis.length))
    along = axis.normalized()
    if not along.length:
        along = -Z
    normal = pole - along * pole.dot(along)
    if normal.length < .001:
        normal = along.orthogonal()
    reach = (a*a - b*b + length*length) / (2*length)
    middle = along*reach + normal.normalized()*sqrt(max(0, a*a-reach*reach))
    return middle, along*length-middle


def constrained(a, info, soles=None, contacts=None, pelvis=(0, 0), wrists=None, reaches=None, **args):
    if soles is None:
        return solve(a, info, **args)
    bones = a.data.bones
    loc, q, pivot, feet, angles, _ = info
    scale = a.scale.x
    old = rx(angles[0]*.29)
    hips = old @ rz(pelvis[0]) @ ry(pelvis[1])
    origin = bones["hips"].head_local.copy()

    def hip(suffix):
        return pivot + hips @ (bones["thigh"+suffix].head_local-origin)

    # Lower once, before FK and reach, to satisfy both support circles.
    lower = 0.
    for d, side in SIDES:
        v = hip(side)-feet[d]
        length = bones["thigh"+side].length + bones["shin"+side].length - .008
        lower = max(lower, v.z - sqrt(max(0, length*length-v.xy.length_squared)))
    pivot.z -= lower
    loc.z -= lower*scale
    basis, marks = solve(a, info, **args)

    def rest(name):
        return bones[name].matrix_local.to_quaternion()

    def local(name, delta):
        r = rest(name)
        return r.inverted() @ delta @ r

    # Cancel pelvis counter-rotation at the spine, preserving look and acting.
    basis["hips"] = local("hips", hips)
    basis["spine"] = local("spine", hips.inverted() @ old) @ basis["spine"]
    spine = bones["spine"].head_local - origin
    shift = q @ (hips @ spine - old @ spine) * scale
    marks["face"] += shift
    for d, side in SIDES:
        marks["upper_arm"+side] += shift
        marks["hand"+side] += shift
        if wrists:
            basis["hand"+side] = local("hand"+side, rx(wrists[d]))
        if reaches and d in reaches:
            # Aim the hand tip, not just the wrist. Reconstruct the FK chain
            # first so the blend also works over a moving shoulder.
            goal, weight = reaches[d]
            shoulder = marks["upper_arm"+side]
            target = q.inverted() @ (goal-shoulder) / scale
            chain = ["upper_arm"+side, "forearm"+side, "hand"+side]
            a_len, b_len, hand_len = (bones[name].length for name in chain)
            upper, lower = hinge(target, V((d*.58,.35,-.65)), a_len, b_len+hand_len, 148)
            fk = Q()
            for name in ("hips","spine","chest","clavicle"+side):
                fk = fk @ rest(name) @ basis[name] @ rest(name).inverted()
            parent, tip = fk, V()
            for name, direction in zip(chain, (upper, lower, lower)):
                fk = fk @ rest(name) @ basis[name] @ rest(name).inverted()
                vector = bones[name].tail_local - bones[name].head_local
                aim = (fk @ vector).rotation_difference(direction) @ fk
                rotation = fk.slerp(aim, weight)
                basis[name] = local(name, parent.inverted() @ rotation)
                parent = rotation
                tip += rotation @ vector
            marks["hand"+side] = shoulder + q @ tip * scale
        top, bottom, shoe = "thigh"+side, "shin"+side, "foot"+side
        start = hip(side)
        upper, shin = hinge(feet[d]-start, V((d*.15, -1, 0)),
                            bones[top].length, bones[bottom].length, 148)
        parent = hips
        for name, vector in ((top, upper), (bottom, shin)):
            axis = parent @ (bones[name].tail_local - bones[name].head_local)
            rotation = axis.rotation_difference(vector) @ parent
            basis[name] = local(name, parent.inverted() @ rotation)
            parent = rotation
        basis[shoe] = local(shoe, parent.inverted() @ soles[d])
        ankle = start+upper+shin
        marks[shoe] = loc + q @ (ankle-pivot+origin) * scale
        marks[top] = loc + q @ (start+upper-pivot+origin) * scale
        marks["error"+side] = (ankle-feet[d]).length
        marks["contact"+side] = contacts[d]
    return basis, marks
