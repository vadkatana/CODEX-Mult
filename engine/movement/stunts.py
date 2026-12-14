"""Paired animation beats, directional reaction, staged landings and assisted flight."""

from math import sin, pi, cos
from skeleton import V, rz
from stride import SIDES
from .body import Pose, Sole, unitpair, aim, plant
from .gait import blink
from .timing import curve, ramp, rebound, impulse, ballistic


def value(f, *knots):
    return curve(f, knots)


def beat(f, a, b, c, d):
    return ramp(f, a, b) - ramp(f, c, d)


def footwork(f, rig, stops):
    """Footfalls in world space with explicit takeoff, heel strike and support."""
    x, y, yaw = stops[0]
    for a, b, nx, ny, angle, h in stops[1:]:
        if f <= a:
            break
        if f < b:
            u = (f - a) / (b - a)
            s = ramp(u, 0, 1)
            pitch = sin(2 * pi * u) * 14
            return plant(
                x + (nx - x) * s,
                y + (ny - y) * s,
                yaw + (angle - yaw) * s,
                pitch,
                rig.sole,
                h * sin(pi * u) ** 2,
                False,
            )
        x, y, yaw = nx, ny, angle
    return plant(x, y, yaw, height=rig.sole)


def ready(f, rig, hip, yaw, feet, guard=1.0):
    p = Pose(V(hip), yaw)
    p.curl = 0.83
    for d, side in SIDES:
        p.feet[d] = footwork(f, rig, feet[d])
        p.arms[d] = unitpair(
            (d * 0.25, -0.28 - 0.31 * guard, -0.98 + 0.24 * guard), (-d * 0.22, -0.63, 0.19 + 0.76 * guard)
        )
        p.shrug[d] = (5 * guard + sin(f * 0.16 + d), 10 * guard)
    p.face = {
        "lower.L": 0.83,
        "lower.R": 0.98,
        "blink": blink(f, 13, 87),
        "wide": 0.13,
        "Unveil": 1.0,
        "Judgement": 1.0,
        "Breathe": 0.47 + 0.4 * sin(f * 0.14),
        "open": 0.1 + 0.08 * sin(0.17 * f),
    }
    p.cloth = 0.24 + 0.09 * sin(f * 0.14)
    return p


def drive(p, side, f, hit, weight=1.0):
    """Offset hips, collar, head and fist in time. Keep the fist at contact for two frames."""
    t = f - hit
    prep = beat(t, -16, -7, -6, -2)
    turn = beat(t, -7, -1, 2, 14)
    arm = beat(t, -5, 0, 1, 10)
    carry = beat(t, -3, 2, 3, 14)
    p.pelvis = (p.pelvis[0] + 5 * turn, side * (15 * prep - 19 * turn) * weight, -side * 3 * turn)
    p.chest = (
        p.chest[0] + weight * (12 * carry - 8 * prep),
        p.chest[1] + side * (29 * prep - 33 * turn) * weight,
        p.chest[2] + side * (5 * prep - 8 * turn),
    )
    p.head = (p.head[0] + 5 * turn, p.head[1] - side * 6 * arm, p.head[2] - side * 4 * turn)
    p.shrug[side] = (5 + 8 * turn, 7 + 21 * turn - 12 * prep)
    u, v = p.arms[side]
    p.arms[side] = unitpair(
        u.lerp(V((side * 0.55, 0.57, -0.61)), prep), v.lerp(V((side * 0.13, -0.86, 0.45)), prep)
    )
    p.cloth += 0.43 * turn
    return arm


def recoil(p, f, at, power, direction, side):
    """A delayed, damped torso and head response in the receiver's facing frame."""
    t = (f - at) / 30
    if t < 0:
        return
    local = rz(-p.yaw) @ V(direction).normalized()
    load = impulse(t, 5.2 * power, 9.0)
    body = load * (1 - ramp(t, 0.19, 0.68))
    lag = beat(t, 0.012, 0.113, 0.147, 0.48) * power
    p.hip += V(direction).normalized() * body
    p.hip.z -= 0.18 * body
    pitch, yaw, lean = p.chest
    p.chest = (
        pitch - 35 * local.y * body,
        yaw + side * 25 * body,
        lean + local.x * 30 * body + side * 6 * body,
    )
    p.head = (p.head[0] - 26 * lag * local.y, p.head[1] + side * 18 * lag, p.head[2] + 9 * side * lag)
    p.face.update(
        blink=max(p.face["blink"], beat(t, 0.01, 0.058, 0.114, 0.21)), open=0.1 + 0.46 * lag, Grimace=lag
    )
    p.cloth += 0.84 * body


def touch(p, d, other, sk, amount, height, depth, lateral=0.0):
    if amount <= 0:
        return
    marks = sk.solve(other)[-1]
    center = marks["chest"]
    target = center + rz(other.yaw) @ V((lateral, -depth, height))
    aim(p, d, target, amount, (d * 0.93, 0.53, -0.57))


def exchange(f, rigs, events):
    a = rigs["lead"]
    b = rigs["partner"]
    if f == 1:
        events.extend(
            [
                (12, "Gather"),
                (26, "Parry"),
                (51, "Counter"),
                (72, "Duck"),
                (101, "Contact"),
                (122, "Recover"),
            ]
        )
    x = value(
        f,
        (1, -3.04),
        (11, -3.37),
        (18, -2.47),
        (25, -1.23),
        (29, -1.12),
        (38, -1.82),
        (44, -1.94),
        (51, -1.27),
        (58, -1.5),
        (70, -1.87),
        (78, -1.51),
        (86, -1.59),
        (92, -1.99),
        (101, -1.15),
        (105, -1.09),
        (117, -1.78),
        (132, -1.68),
    )
    dip = beat(f, 60, 71, 75, 92)
    load = beat(f, 3, 12, 16, 24) + beat(f, 81, 92, 94, 100)
    z = 2.19 - 0.24 * load - 0.72 * dip + 0.14 * sin((f - 9) * 0.26)
    p = ready(
        f,
        a,
        (x, -0.06 - 0.51 * dip + 0.13 * sin(0.14 * f), z),
        90,
        {
            -1: [
                (-2.51, -0.57, 86),
                (11, 24, -0.56, -0.52, 88, 0.31),
                (33, 42, -0.95, -0.63, 73, 0.17),
                (59, 68, -1.18, -0.99, 76, 0.22),
                (90, 100, -0.36, -0.63, 86, 0.31),
            ],
            1: [
                (-3.95, 0.49, 121),
                (15, 29, -2.11, 0.56, 115, 0.32),
                (42, 50, -1.77, 0.74, 105, 0.24),
                (56, 66, -2.57, 0.14, 118, 0.2),
                (74, 82, -2.2, 0.25, 113, 0.22),
                (108, 120, -2.61, 0.39, 120, 0.2),
            ],
        },
    )
    p.chest = (12 + 31 * dip + 4 * load, 5 + 8 * sin(0.14 * f) - 21 * dip, -4 - 10 * dip)
    p.head = (-8 + 19 * dip, 3 + 8 * dip, -3 - 10 * dip)
    p.face.update(blink=blink(f, 15, 66, 108), wide=0.22 + 0.6 * dip)
    y = value(
        f,
        (1, 1.97),
        (20, 1.58),
        (27, 1.43),
        (38, 1.72),
        (54, 1.39),
        (62, 1.47),
        (73, 0.72),
        (81, 0.92),
        (96, 1.42),
        (101, 1.38),
        (113, 2.13),
        (123, 2.58),
        (132, 2.44),
    )
    bshift = beat(f, 42, 50, 53, 64)
    lunge = beat(f, 59, 72, 76, 88)
    q = ready(
        f,
        b,
        (y, 0.09 + 0.4 * bshift, 2.88 + 0.09 * cos(0.16 * f) - 0.39 * lunge),
        -90,
        {
            1: [
                (0.97, -0.62, -89),
                (58, 71, -0.07, -0.67, -91, 0.32),
                (80, 92, 0.64, -0.54, -92, 0.25),
                (111, 123, 1.71, -0.73, -84, 0.24),
            ],
            -1: [
                (2.84, 0.77, -118),
                (37, 48, 2.28, 1.09, -113, 0.15),
                (70, 86, 2.09, 0.75, -122, 0.19),
                (98, 112, 3.54, 0.59, -115, 0.39),
            ],
        },
        0.72,
    )
    q.chest = (6 - 14 * bshift + 7 * lunge, -6 - 12 * bshift, 4 - 12 * bshift)
    q.head = (8 + 2 * sin(0.16 * f) + 14 * dip, 0, -6 * bshift)
    # Each support mark stays in world space even as the distance closes.
    for pose, shift in ((p, -0.64), (q, 0.18)):
        pose.hip.x += shift
        for sole in pose.feet.values():
            sole.pos.x += shift
    p.hip.x += 0.49 * beat(f, 41, 49, 53, 60)
    p.hip.z -= 0.18 * dip
    q.head = (q.head[0], 14 - 8 * dip, q.head[2])
    p.head = (p.head[0], -12 + 6 * dip, p.head[2])
    # The moving parry is a shared constraint in world space.
    tap = beat(f, 16, 24, 28, 40)
    m = drive(p, -1, f, 26, 0.76)
    palm = V((0.35 + 0.26 * ramp(f, 25, 30), -0.55, 4.59 + 0.29 * ramp(f, 25, 32)))
    if tap:
        aim(q, 1, palm + V((0.15, 0, 0)), tap, (0.86, 0.11, -0.86))
    if m:
        aim(p, -1, palm - V((0.14, 0, 0)), m)
    recoil(q, f, 26, 0.34, (1, 0.24, 0), -1)
    if 34 <= f <= 64:
        m = drive(p, 1, f, 51)
        touch(p, 1, q, b, m, -0.33, 0.79, -0.08)
        recoil(q, f, 51, 0.77, (1, 0.39, 0.02), 1)
    if 55 <= f <= 88:
        m = drive(q, 1, f, 72)
        if m:
            aim(q, 1, V((-2.16, -1.12 + 1.23 * ramp(f, 67, 77), 4.91)), m, (0.66, 0.25, -0.83))
        k = beat(f, 55, 66, 79, 88)
        p.arms[-1] = unitpair(
            *(u.lerp(v, k) for u, v in zip(p.arms[-1], unitpair((-0.48, -0.35, -0.73), (0.22, -0.29, 1))))
        )
    if f >= 84:
        m = drive(p, -1, f, 101)
        touch(p, -1, q, b, m, -0.42, 0.85, 0.23)
        recoil(q, f, 101, 1.26, (1, -0.12, 0.08), -1)
        p.face["open"] += 0.36 * m
        k = beat(f, 86, 99, 113, 129)
        q.arms[1] = unitpair(
            *(u.lerp(v, k) for u, v in zip(q.arms[1], unitpair((0.62, 0.36, -0.9), (-0.1, -0.91, 0.54))))
        )
    return {"lead": p, "partner": q}


def framing(name, f, marks):
    if name == "exchange":
        return (
            V((-0.15 + 0.21 * ramp(f, 61, 97), 0, 3.22)),
            V((5.1 - 9.7 * ramp(f, 22, 110), -21, 3.4)),
            16.55,
        )
    return stunt_camera(name, f)


def choreograph(test, f, rigs, events):
    return {"exchange": exchange, "impact": impact, "flight": flight}[test](f, rigs, events)


def impact(f, rigs, events):
    a = rigs["lead"]
    b = rigs["partner"]
    if f == 1:
        events.extend(
            [
                (19, "Coil"),
                (28, "Launch"),
                (34, "Contact"),
                (38, "Release"),
                (58, "Ground"),
                (65, "Settle"),
                (83, "Breath"),
            ]
        )
    load = beat(f, 1, 20, 22, 32)
    thrust = beat(f, 23, 34, 36, 55)
    recover = beat(f, 35, 44, 47, 63)
    p = ready(
        f,
        b,
        (
            -2.51 - 0.54 * load + 0.92 * thrust + 0.51 * recover,
            0.12 - 0.2 * thrust,
            2.93 - 0.54 * load + 0.12 * thrust - 0.36 * recover + 0.048 * sin(f * 0.22),
        ),
        90,
        {
            -1: [(-1.88, -0.75, 77), (20, 32, -0.78, -0.89, 76, 0.38), (55, 68, -1.59, -0.76, 70, 0.24)],
            1: [(-3.59, 0.66, 119), (30, 41, -2.61, 0.62, 111, 0.32), (48, 62, -3.48, 0.76, 118, 0.2)],
        },
        0.6,
    )
    p.chest = (6 + 14 * recover, 3, 3 * load)
    p.head = (8 + 6 * load + 9 * ramp(f, 51, 80), -11, -8 * load)
    arm = drive(p, -1, f, 34, 1.0)
    p.cloth += 0.27 * thrust + 0.52 * recover
    p.face.update(blink=blink(f, 22, 68), Grimace=0.67 * thrust)
    if f > 50:
        release = ramp(f, 50, 87)
        for d in (-1, 1):
            p.arms[d] = unitpair(
                *(
                    u.lerp(v, release)
                    for u, v in zip(p.arms[d], unitpair((d * 0.31, 0.07, -1), (d * 0.05, -0.38, -1)))
                )
            )
    # Ballistic hip path after separation. A different sequence drives spine, knees and head.
    t = (f - 38) / 30
    dt = (f - 58) / 30
    power = 1.0
    move = impulse((f - 34) / 30, 6 * power, 3.8)
    base = 1.76 - 0.25 * beat(f, 6, 24, 27, 34)
    if f < 38:
        x = base + move
        z = 2.18 + 0.08 * sin(0.27 * f) - 0.15 * beat(f, 22, 29, 30, 35)
    elif f <= 58:
        x = 1.76 + impulse(4 / 30, 6 * power, 3.8) + t * 8.15 * power
        z = ballistic(t, 20 / 30, 2.25, 0.65, 32.86)
    else:
        x = 1.76 + impulse(4 / 30, 6 * power, 3.8) + 20 / 30 * 8.15 * power + impulse(dt, 5.8 * power, 6.3)
        z = 0.57 + 0.08 * max(0.0, 1 - dt * 20) + 0.31 * rebound(dt, 3.2, 8)
    p2 = ready(
        f,
        a,
        (x, -0.06 - 0.37 * ramp(f, 35, 59), z),
        -90,
        {1: [(0.97, -0.46, -81)], -1: [(2.58, 0.5, -115)]},
    )
    if f >= 35:
        for d, side in SIDES:
            lag = 3 if d == 1 else 0
            lift = beat(f, 35 + lag, 47 + lag, 53 + lag, 62 + lag)
            dz = value(
                f,
                (34, 0.324),
                (39 + lag, 0.47),
                (47 + lag, 1.14 if d > 0 else 1.65),
                (54 + lag, 1.55 if d > 0 else 2.05),
                (62 + lag, 0.52),
                (66 + lag, 0.64),
                (73 + lag, 0.485),
                (99, 0.482),
            )
            length = value(
                f,
                (34, 0.79 * d),
                (41, 0.78 + 0.49 * d),
                (52, 1.52 + 0.44 * d),
                (60, 1.88 + 0.27 * d),
                (69, 1.96 + 0.15 * d),
                (99, 2.24 if d > 0 else 1.38),
            )
            start = p2.feet[d].pos
            pos = start.lerp(
                V((x - length, p2.hip.y - d * (0.4 + 0.22 * lift), dz)), ramp(f, 34 + lag, 42 + lag)
            )
            p2.feet[d] = Sole(pos, -90 + 12 * d * ramp(f, 40, 58), -68 * ramp(f, 41 + lag, 62 + lag))
    arc = value(
        f, (1, 6), (26, 16), (33, 11), (36, -26), (44, -58), (58, -91), (63, -94), (82, -91), (99, -89)
    )
    pitch = value(f, (1, 4), (25, 12), (34, 6), (42, -27), (57, -82), (64, -75), (86, -86), (99, -86))
    p2.pelvis = (pitch, 10 * sin(0.2 * f) * (1 - ramp(f, 48, 61)), 11 * beat(f, 35, 45, 49, 60))
    p2.chest = (arc, -21 * beat(f, 34, 45, 47, 56), 7 * beat(f, 33, 43, 51, 59) + 9 * ramp(f, 62, 87))
    p2.head = (
        value(
            f,
            (1, -3),
            (33, -6),
            (37, -37),
            (50, -23),
            (56, -46),
            (61, -58),
            (66, -39),
            (88, -63),
            (99, -61),
        ),
        8 * beat(f, 3, 25, 30, 44),
        23 * beat(f, 36, 44, 46, 57) + 12 * ramp(f, 70, 94),
    )
    p2.face.update(
        blink=max(blink(f, 21), beat(f, 34, 36, 43, 51), beat(f, 57, 59, 80, 95)),
        wide=beat(f, 22, 32, 34, 37) + beat(f, 43, 51, 54, 59),
        open=0.64 * beat(f, 33, 37, 56, 70),
        **{"worry.L": 0.6 * ramp(f, 53, 81)},
    )
    for d, side in SIDES:
        weight = ramp(f, 33, 46)
        drag = ramp(f, 44, 65)
        u = V((0.72 * d, -0.94, 0.11)).lerp(V((d * 0.65, -0.69, -0.18)), drag)
        v = V((0.37 * d, -0.66, 0.35)).lerp(V((d * 0.2, -0.91, 0.37 if d < 0 else -0.05)), drag)
        p2.arms[d] = unitpair(p2.arms[d][0].lerp(u, weight), p2.arms[d][1].lerp(v, weight))
        if f > 52:
            target = p2.relative((1.09 * d, 0.38 if d < 0 else 0.30, 0.33 if d < 0 else -0.26))
            aim(p2, d, target, ramp(f, 52, 66), (d * 0.7, 0.71, -0.25))
    p2.curl = 0.83 - 0.52 * ramp(f, 37, 62)
    touch(p, -1, p2, a, arm, 0.27, 0.68, 0.22)
    return {"partner": p, "lead": p2}


def flight(f, rigs, events):
    sk = rigs["partner"]
    if f == 1:
        events.extend(
            [(17, "Gather"), (24, "Takeoff"), (43, "Bank"), (61, "Redirect"), (82, "Land"), (88, "Absorb")]
        )
    crouch = beat(f, 3, 17, 18, 24)
    launch = beat(f, 17, 26, 32, 43)
    bank = beat(f, 34, 51, 54, 69)
    descend = beat(f, 56, 77, 82, 94)
    land = beat(f, 81, 87, 88, 103)
    x = value(
        f,
        (1, -6),
        (17, -6.22),
        (24, -5.75),
        (38, -4.76),
        (50, -1.68),
        (63, 4.05),
        (73, 6.19),
        (82, 5.73),
        (89, 5.4),
        (108, 5.53),
    )
    y = value(f, (1, 0), (25, 0), (39, 1), (53, 2.2), (64, 0.5), (76, -1), (85, -1.21), (114, -1.21))
    z = value(
        f,
        (1, 3.03),
        (8, 3.11),
        (17, 1.98),
        (24, 3.23),
        (30, 6.04),
        (41, 8.35),
        (56, 7.53),
        (65, 8.05),
        (73, 6.29),
        (82, 3.14),
        (87, 1.94),
        (98, 3.01),
        (104, 2.91),
        (114, 3.05),
    )
    yaw = value(
        f, (1, 53), (18, 58), (29, 64), (44, 84), (55, 62), (68, 12), (80, -39), (90, -53), (114, -48)
    )
    p = ready(f, sk, (x, y, z), yaw, {-1: [(-6.19, -0.74, 46)], 1: [(-5.76, 0.72, 68)]}, 0.25)
    p.pelvis = (12 * crouch + 37 * bank + 14 * land, -14 * bank, 24 * bank)
    p.chest = (
        3 + 37 * crouch - 14 * launch + 49 * bank - 8 * descend + 45 * land,
        13 * crouch - 31 * bank - 17 * land,
        -6 * launch + 26 * bank - 12 * land,
    )
    p.head = (
        5 + 13 * crouch - 32 * launch - 5 * bank + 19 * descend + 9 * land,
        -21 * beat(f, 23, 48, 54, 65) + 19 * land,
        -8 * launch + 16 * bank,
    )
    p.face.update(blink=blink(f, 13, 81, 102), Judgement=0.68 + 0.32 * launch, Grimace=0.82 * land)
    p.cloth = 0.18 + 0.67 * launch + 0.61 * bank + 0.87 * descend - 0.18 * land
    for d, side in SIDES:
        if f > 23:
            trailing = p.relative(
                (
                    d * 0.68,
                    0.56 + bank * 1.25 + d * 0.52 * bank,
                    -2.52 + (0.65 + 0.37 * d) * bank + (0.21 * d) * descend,
                )
            )
            target = plant(5.58 + 0.61 * d, -1.21 + 0.53 * d, -47 + 18 * d, height=sk.sole)
            start = p.feet[d].pos
            weight = ramp(f, 23, 30)
            land_at = 82 if d > 0 else 84
            contact = ramp(f, 70, land_at)
            pos = start.lerp(trailing, weight).lerp(target.pos, contact)
            if f < land_at:
                pos.z = max(pos.z, sk.sole)
                p.feet[d] = Sole(pos, yaw, weight * (1 - contact) * (41 + 17 * bank))
            else:
                p.feet[d] = target
        u = V((d * 0.37, 0.03, -0.94))
        v = V((d * 0.17, -0.41, -0.92))
        for w, upper, lower in [
            (crouch, (d * 0.47, 0.79, -0.56), (d * 0.03, 0.51, -0.85)),
            (launch, (d * 0.33, 0.59, -0.87), (d * 0.18, 0.24, -1)),
            (bank, (d * 0.86, 0.51 * d, 0.21 * d), (d * 0.56, 0.22 * d, -0.43)),
            (descend, (d * 0.83, 0.14, -0.46), (d * 0.61, -0.47, -0.51)),
            (land, (d * 0.65, -0.66, -0.41), (-d * 0.34, -0.81, -0.44)),
        ]:
            u = u.lerp(V(upper), w)
            v = v.lerp(V(lower), w)
        p.arms[d] = unitpair(u, v)
        p.shrug[d] = (9 * bank + 11 * land - 6 * launch, 12 * land - 9 * launch)
    return {"partner": p}


def stunt_camera(test, f):
    if test == "impact":
        pull = ramp(f, 31, 57)
        return (
            V((-0.45 + 3.23 * pull, 0, 3.32 - 0.46 * pull)),
            V((-3 + 6 * pull, -22, 3.45 + 2 * pull)),
            14.32 + 7.13 * pull,
        )
    follow = ramp(f, 19, 40) - ramp(f, 64, 86)
    x = value(f, (1, -5.65), (25, -5.18), (41, -3.35), (60, 3.5), (75, 5.65), (114, 5.45))
    return (
        V((x, 0, 3.66 + 4.41 * follow)),
        V((4 - 10 * ramp(f, 40, 83), -24, 4.5 - 2 * follow)),
        16.45 + 6.6 * follow,
    )
