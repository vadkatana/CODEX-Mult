"""Deterministic stage physics. Distances and acceleration use a single caller-selected unit."""

from math import exp, sin, sqrt
from random import Random


def split(poly, a, b):
    """Clip a convex polygon by the perpendicular bisector, retaining site a."""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    result = []
    prev = poly[-1]
    last = (prev[0] - mx) * dx + (prev[1] - my) * dy
    for p in poly:
        side = (p[0] - mx) * dx + (p[1] - my) * dy
        if (side <= 0) != (last <= 0):
            t = last / (last - side)
            result.append(tuple(x + (y - x) * t for x, y in zip(prev, p)))
        if side <= 0:
            result.append(p)
        last, prev = side, p
    return result


def tessellate(width, height, cols, rows, seed):
    if min(width, height, cols, rows) <= 0 or cols * rows > 512:
        raise ValueError("Check break panel dimensions")
    rng = Random(seed)
    sites = [
        (
            width * ((i + rng.uniform(0.09, 0.91)) / cols - 0.5),
            height * (j + rng.uniform(0.09, 0.91)) / rows,
        )
        for i in range(cols)
        for j in range(rows)
    ]
    border = [(-width / 2, 0), (width / 2, 0), (width / 2, height), (-width / 2, height)]
    for site in sites:
        poly = border
        for other in sites:
            if other != site:
                poly = split(poly, site, other)
        yield site, poly


def scatter(start, velocity, gravity, dt, count, floor=0.0, elasticity=0.24, friction=0.56):
    """Step at a fixed rate, resolving floor impacts at the quadratic time of impact."""
    if gravity <= 0 or dt <= 0 or count < 1 or not 0 <= elasticity < 1 or not 0 <= friction <= 1:
        raise ValueError("Invalid fragment integration settings")
    x, y, z = start
    vx, vy, vz = velocity
    z = max(z, floor)
    yield (x, y, z), False
    resting = False
    for i in range(1, count):
        left = dt
        while not resting and left > 1e-10:
            impact = (vz + sqrt(vz**2 + 2 * gravity * max(0, z - floor))) / gravity
            t = min(left, impact)
            x += vx * t
            y += vy * t
            z = max(floor, z + vz * t - gravity * t * t / 2)
            vz -= gravity * t
            left -= t
            if impact <= t:
                z = floor
                vx *= friction
                vy *= friction
                vz = -vz * elasticity
                resting = vz < gravity * dt * 0.55
        if resting:
            x += vx * left
            y += vy * left
            vx *= exp(-11 * dt)
            vy *= exp(-11 * dt)
        yield (x, y, z), resting


def dent(point, center, radii, depth):
    """Compact-support displacement along local -Y with a downward crease at the lip."""
    if min(radii) <= 0 or depth < 0:
        raise ValueError("Invalid dent")
    u, v, w = ((x - c) / r for x, c, r in zip(point, center, radii))
    t = max(0.0, 1 - u * u - v * v - w * w)
    d = depth * t * t
    return (
        0.0,
        -d * (1 + 0.11 * sin(11 * u + 3 * w)),
        -d * (0.11 + 0.17 * max(0, w) + 0.065 * sin(17 * u)),
    )
