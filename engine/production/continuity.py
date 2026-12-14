"""Measure the signed side of the actual camera relative to two staged performers."""
from math import hypot


def sample(pair, positions, camera, frame, shot):
    a, b = (positions[k]["face"] for k in pair)
    x, y = b[0]-a[0], b[1]-a[1]
    u, v = camera[0]-(a[0]+b[0])/2, camera[1]-(a[1]+b[1])/2
    denom = hypot(x,y)*hypot(u,v)
    side = (x*v-y*u)/denom if denom > .0001 else 0
    return dict(frame=frame, shot=shot, pair=list(pair), side=round(side, 5))


def audit(samples):
    previous = None
    warnings = []
    for current in samples:
        if previous and current["pair"] == previous["pair"]:
            if (previous["shot"] != current["shot"] and current["frame"] == previous["frame"]+1
                    and min(abs(previous["side"]),abs(current["side"])) > .08
                    and previous["side"]*current["side"] < 0):
                warnings.append(dict(frame=current["frame"], shot=current["shot"],
                                     pair=current["pair"], issue="axis reversal at cut"))
        previous = current
    return warnings
