"""Vertical prop fall, flat ground. Shared deterministic 30 Hz keys for picture and Foley."""
from math import isfinite, sqrt

G = 9.81
FPS = 30


def solve(item, total):
    spec = item["drop"]
    if not isinstance(spec, dict) or set(spec) - {"at", "floor", "bounce", "mass", "sound", "dust"}:
        raise ValueError("Invalid drop options")
    at, floor = spec.get("at"), spec.get("floor", 0)
    bounce, mass = spec.get("bounce", .25), spec.get("mass", 1.)
    sound = spec.get("sound", "drop")
    height = item["point"][2]
    if (type(at) is not int or not 1 <= at <= total
            or not all(type(v) in (float, int) and isfinite(v) for v in (height, floor, bounce, mass))
            or not .01 <= height-floor <= 100 or not 0 <= bounce <= .8 or not .01 <= mass <= 500
            or sound not in ("drop", "steel", "grit", None) or type(spec.get("dust", False)) is not bool):
        raise ValueError("Check drop height, timing, material and mass")
    z = height-floor
    t = sqrt(2*z/G)
    frames = max(1, round(t*FPS))
    keys = [[at+i, height-z*(i/frames)**2] for i in range(frames)]
    at += frames
    speed = G*t
    impacts = []
    while True:
        if at > total:
            raise ValueError("Drop extends past the end of the sequence")
        keys.append([at, floor])
        impacts.append(dict(frame=at, speed=speed, impulse=mass*speed*(1+bounce)))
        speed *= bounce
        span = round(2*speed/G*FPS)
        if span < 3:
            break
        for i in range(1,span):
            u = i/span
            keys.append([at+i, floor+2*speed*speed/G*u*(1-u)])
        at += span
    return keys, impacts


def cues(items, frames):
    for item in items.values():
        if "drop" not in item:
            continue
        spec = item["drop"]
        sound = spec.get("sound", "drop")
        _, contacts = solve(item, frames)
        if sound:
            for impact in contacts:
                f = impact["frame"]
                gain = min(.85, .23*sqrt(impact["impulse"]))
                pitch = min(750, max(55, 190/spec.get("mass", 1)**.2))
                yield ["impacts", sound, f, min(12, frames-f+1), pitch, gain, 0]


def bake(obj, item, frames, scale):
    keys, impacts = solve(item, frames)
    for frame, z in keys:
        obj.location.z = z*scale
        obj.keyframe_insert(data_path="location", index=2, frame=frame)
    # Do not let Bezier handles overshoot the floor between impact samples.
    action = obj.animation_data.action
    bag = action.layers[0].strips[0].channelbag(obj.animation_data.action_slot)
    for point in bag.fcurves.find("location", index=2).keyframe_points:
        point.interpolation = "LINEAR"
    return impacts
