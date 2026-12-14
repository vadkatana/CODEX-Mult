"""Contact and timing functions, independent of the scene and Blender."""

from math import exp, sin, pi


def ramp(f, left, right):
    t = min(1.0, max(0.0, (f - left) / (right - left)))
    return t * t * (3 - 2 * t)


def curve(f, keys):
    """C1 monotone cubic with zero velocity at reversals, not at every key."""
    if f <= keys[0][0]:
        return keys[0][1]
    if f >= keys[-1][0]:
        return keys[-1][1]

    def slope(i):
        if i == 0 or i == len(keys) - 1:
            return 0
        a, b, c = keys[i - 1 : i + 2]
        u = (b[1] - a[1]) / (b[0] - a[0])
        v = (c[1] - b[1]) / (c[0] - b[0])
        return 2 * u * v / (u + v) if u * v > 0 else 0

    i = next(i for i, row in enumerate(keys) if row[0] > f) - 1
    a, b = keys[i : i + 2]
    h = b[0] - a[0]
    u = (f - a[0]) / h
    return (
        a[1]
        + (b[1] - a[1]) * u * u * (3 - 2 * u)
        + h * u * (1 - u) * ((1 - u) * slope(i) - u * slope(i + 1))
    )


def impulse(elapsed, speed, drag):
    """Displacement of a unit mass with exponential velocity loss."""
    return speed * (1 - exp(-drag * max(0.0, elapsed))) / drag


def ballistic(t, seconds, height, end_height, gravity):
    vy = (end_height - height) / seconds + 0.5 * gravity * seconds
    return height + vy * t - 0.5 * gravity * t * t


def rebound(t, frequency=3.0, drag=9):
    return 0.0 if t < 0 else exp(-drag * t) * sin(t * 2 * pi * frequency)


class Spring:
    """Damped follower with fixed substeps. Evaluate in chronological order."""

    def __init__(self, x=0.0):
        self.x = x
        self.v = 0.0

    def tick(self, goal, fps, omega=16.0, damping=0.65):
        dt = 1 / (4 * fps)
        for _ in range(4):
            self.v += dt * ((goal - self.x) * omega**2 - 2 * damping * omega * self.v)
            self.x += dt * self.v
        return self.x
