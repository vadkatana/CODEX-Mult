"""One authored cue drives both performers. Positions in metres, shot-local frames."""
import math


def validate(rule, actors, length):
    taken = {}
    if not isinstance(rule.get("contacts", []), list):
        raise ValueError("Expected a list of shared contacts")
    for event in rule.get("contacts", []):
        if not isinstance(event, dict) or set(event) - {
            "hands", "at", "hold", "prepare", "release", "point", "intensity", "sound"
        }:
            raise ValueError("Invalid contact fields")
        at, before, hold, after = timing(event)
        if (not all(type(n) is int and n >= 1 for n in (at, before, hold, after))
                or before < 3 or after < 3 or at-before < 1 or at+hold-1+after > length):
            raise ValueError("Contact exceeds shot")
        point = event.get("point")
        gain = event.get("intensity", .65)
        if (not isinstance(point, list) or len(point) != 3
                or not all(type(v) in (float, int) and math.isfinite(v) for v in point)
                or type(gain) not in (int, float) or not 0 <= gain <= 1):
            raise ValueError("Invalid contact point or intensity")
        if event.get("sound") not in (None, "cloth", "drop", "steel", "grit"):
            raise ValueError("Unknown contact sound")
        hands = event.get("hands")
        if not isinstance(hands, dict) or len(hands) != 2:
            raise ValueError("Specify two performers")
        for actor, side in hands.items():
            if actor not in actors or side not in ("L", "R"):
                raise ValueError("Unknown performer or hand")
            if ("hand." + side in rule.get("performance", {}).get(actor, {})
                    or rule.get("poses", {}).get(actor) in ("silence", "lift", "throw")
                    or any(actor in pair[:2] for pair in rule.get("pairs", []) +
                           ([rule["pair"]] if "pair" in rule else []))):
                raise ValueError("Conflicting hand tracks for " + actor)
            a, b = at-before, at+hold-1+after
            if any(not (b < lo or hi < a) for lo, hi in taken.get(actor, [])):
                raise ValueError("Overlapping performance for " + actor)
            taken.setdefault(actor, []).append((a, b))


def timing(event):
    return event.get("at"), event.get("prepare", 10), event.get("hold", 2), event.get("release", 12)


def smooth(t):
    x = max(0, min(1, t))
    return x*x*(3-2*x)


def pose(event, actor, f):
    at, before, hold, after = timing(event)
    end = at+hold-1
    if actor not in event["hands"] or not at-before <= f <= end+after:
        return None
    d = 1 if event["hands"][actor] == "L" else -1
    # Stable role order must survive JSON serialisers that sort object keys.
    lag = 0 if actor == sorted(event["hands"])[0] else .15
    t = (f-at+before) / before
    reach = smooth((t-lag)/(1-lag)) * (1-smooth((f-end)/after))
    load = math.sin(math.pi * max(0, min(1, t))) ** 2
    settle = math.sin(math.pi * max(0, min(1, (f-end)/after))) ** 2
    intensity = event.get("intensity", .65)
    pitch = intensity * (8*reach - 4*load - 5*settle)
    twist = d * intensity * (11*reach - 9*load - 4*settle)
    nod = intensity * (-4*load + 3*settle)
    return d, reach, pitch, twist, nod


def inspect(row, frame, marks, scale):
    reports = []
    for event in row["staging"].get("contacts", []):
        at, _, hold, _ = timing(event)
        if not at <= frame < at+hold:
            continue
        tips = [marks[a]["hand." + side] / scale for a, side in event["hands"].items()]
        reports.append(dict(shot=row["id"], frame=row["first"]+frame-1,
                            gap_mm=round(1000 * math.dist(*tips), 3),
                            target_mm=round(1000 * max(math.dist(v, event["point"]) for v in tips), 3)))
    return reports


def sound_cues(rows):
    for row in rows:
        for event in row["staging"].get("contacts", []):
            if event.get("sound"):
                at = event["at"]
                yield ["impacts", event["sound"], row["first"]+at-1, min(10, row["frames"]-at+1),
                       110, event.get("intensity", .65), 0]
