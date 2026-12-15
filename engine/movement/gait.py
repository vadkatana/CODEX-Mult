"""Retimed CMU locomotion. A step is one support change, including the last braking step."""

from math import sin, cos, pi, degrees
from stride import capture, SIDES
from skeleton import V, X, rx
from .body import Pose, aim, plant, unitpair
from .timing import curve, ramp, rebound

WALL = 2.10


def blink(f, *frames):
    return max(0.0, max((1.0 - abs(f - k) / (2 if f < k else 3) for k in frames), default=0))


def distance(frame, running):
    if not running:
        return 0.123 * (frame - 49) + 0.11 * sin(frame * 0.067)
    if frame <= 43:
        return (frame - 43) * 0.374 - 2.95
    return curve(
        frame,
        [
            (42, -3.324),
            (44, -2.576),
            (50, -0.69),
            (55, 0.11),
            (59, 0.29),
            (67, -0.13),
            (79, 0.17),
            (90, 0.31),
            (104, 0.26),
            (114, 0.27),
        ],
    )


def step_target(frame, step, d, running):
    beat = 10.6 if running else 16.4
    i = int(step // 1)
    if (-1) ** i != d:
        i -= 1

    def mark(j):
        if running and j >= 5:
            return (0.99 if j % 2 else -0.61, 0.54 * d, 77 if j % 2 else 105)
        x = distance((j + (0.272 if running else 0.48)) * beat, running)
        return x, d * (0.286 if running else 0.33), 90 + d * (4 if running else 7)

    a = mark(i)
    b = mark(i + 2)
    if running and i >= 5:
        return plant(*a)
    hold = 0.61 if running else 1.16
    if running and i == 4:
        hold = 0.81
    t = step - i
    heel = -6 if running else -16
    toe = 41 if running else 29
    if t < hold:
        angle = heel * (1 - ramp(t, 0, 0.24 * hold)) + toe * ramp(t, hold * 0.64, hold)
        return plant(*a, angle)
    u = (t - hold) / (2 - hold)
    s = ramp(u, 0.11 if running else 0.04, 0.99)
    trim = 0.5 if running and i >= 3 else 1.0
    x = a[0] + (b[0] - a[0]) * s
    x -= trim * (0.26 if running else 0.14) * sin(2 * pi * u) * sin(pi * u)
    y = a[1] + (b[1] - a[1]) * s + d * 0.095 * sin(pi * u) ** 2
    lift = curve(
        u,
        [
            (0, 0),
            (0.28, 1.05 if running else 0.174),
            (0.55, 0.78 if running else 0.22),
            (0.80, 0.51 if running else 0.11),
            (0.92, 0.22 if running else 0.06),
            (1, 0),
        ],
    )
    angle = curve(
        u,
        [
            (0, toe),
            (0.31, 75 if running else 37),
            (0.62, 32 if running else 2),
            (0.91, heel - 3),
            (1, heel),
        ],
    )
    return plant(x, y, a[2] + (b[2] - a[2]) * s, angle, lift=lift * trim, lock=False)


def locomotion(f, running=False, bank=None):
    step = f / (10.6 if running else 16.4)
    if bank:
        root, bones = bank.stride(f, step)
    else:
        root, bones = capture("run" if running else "walk", step)
    if running and not bank:
        spr, fast = capture("sprint", step)
        w = 1 - ramp(f, 32, 55)
        root = root.lerp(spr, w * 0.48)
        bones = {k: q.slerp(fast[k], w * 0.48) for k, q in bones.items()}
    leave = ramp(f, 45, 65) if running else 0
    active = 1 - leave
    load = sin(pi * (step + 0.02))
    cycle = cos(2 * pi * (step - (0.32 if running else 0.04)))
    brake = curve(f, [(39, 0), (50, 1), (57, 0.56), (65, 0)]) if running else 0
    cover = ramp(f, 57, 76) if running else 0
    look = ramp(f, 75, 92) if running else ramp(f, 29, 53) - ramp(f, 67, 92)
    x = distance(f, running)
    y = (0.102 * load + root.x * 2.35) * active - 0.2 * cover - 0.54 * look * cover
    z = (2.275 if running else 2.37) - (0.13 if running else 0.099) * cycle + root.z * 1.1
    z = (
        z * active
        + leave * 2.16
        - brake * 0.18
        - 0.69 * cover
        + 0.117 * look
        + 0.08 * sin(f * 0.31) * cover
    )
    p = Pose(V((x, y, z)), 90)
    pel = bones["hips"].to_euler()
    ch = bones["chest"].to_euler()
    twist = (degrees(ch.z) * 0.61 + (10 if running else 6.8) * cos(pi * (step - 0.04))) * active
    lead = (16.5 if running else 3.2) + degrees(ch.x) * 0.58 + 1.3 * sin(2 * pi * step)
    p.pelvis = (
        active * 4 + 5 * cover,
        (degrees(pel.z) * 0.72 - 3.4 * cos(step * pi)) * active - 9 * cover,
        (degrees(pel.y) * 0.57 + 2 * load) * active - 4 * cover,
    )
    p.chest = (
        lead * active - 16 * brake + cover * (29 - 7 * look) + 11 * leave + 2.7 * rebound((f - 59) / 30),
        twist + 7 * brake - 19 * cover - 8 * look,
        active * (1.9 * load + degrees(ch.y) * 0.37) - 13 * cover,
    )
    p.head = (
        active * ((6 if running else 0.4) + 1.4 * cos(2 * pi * step))
        + cover * (13 - 19 * look)
        - 3 * brake,
        -look * (38 if running else 24) - 5 * cover + 2 * sin(0.125 * f),
        -4.5 * look + 1.6 * load * active,
    )
    p.face = {
        "left": 0.11,
        "right": 0.8 * (ramp(f, 64, 81) if running else ramp(f, 21, 35) - ramp(f, 66, 79)),
        "blink": blink(f, 51, 98) if running else blink(f, 24, 80),
        "lower.L": 0.8 * active if running else 0.06,
        "lower.R": 0.67 * active if running else 0.03,
        "worry.R": 0.79 * cover,
        "wide": 0.77 * cover + 0.15 * look,
        "raise.L": 0.43 * look,
        "open": (0.14 + 0.15 * (0.5 + 0.5 * sin(0.42 * f))) * cover,
        "smile": 0 if running else 0.24 * (1 - look),
    }
    for d, side in SIDES:
        p.feet[d] = step_target(f, step, d, running)
        a, b = [bones[k + side] @ (d * X) for k in ("upper_arm", "forearm")]
        a.x = d * max(0.24, min(0.42, d * a.x))
        b.x = max(-0.44, min(0.44, b.x))
        b = rx(-9 if running else -4) @ b
        # The retargeted swing leads the hand. A different braking arc on each side.
        settle = unitpair((d * 0.52, 0.31, -0.78), (-d * 0.33, -0.77, 0.57))
        if running:
            a = a.lerp(V((d * 0.72, -0.44, -0.69)), brake * 0.75)
            b = b.lerp(V((d * 0.15, -0.91, 0.54)), brake * 0.75)
        p.arms[d] = unitpair(a.lerp(settle[0], leave), b.lerp(settle[1], leave))
        p.shrug[d] = (1.8 * load * d + brake * 10 + cover * 6, brake * 9 + cover * 13)
    if running:
        aim(p, -1, V((WALL - 0.16, -0.76, 2.91)), ramp(f, 57, 72), (-1, 0.03, -0.52))
        p.curl = 0.27 + 0.41 * active
    return p
