"""An opt-in pass between the local performance curves and the final world-space IK solve."""

from math import sin, cos, pi

from acting import opening
from motion import amount
from skeleton import V, rz
from stride import Track, capture
from engine.cinema import matching, motion_bank
from engine.production import interaction
from .body import aim, unitpair
from .gait import distance
from .stunts import beat
from .timing import ramp, rebound, curve

SCALE = 3.35


def add(v, x=0, y=0, z=0):
    return v[0] + x, v[1] + y, v[2] + z


def arm(p, d, a, b, t):
    upper, lower = p.arms[d]
    # Blend angular travel instead of snapping through a zero length vector.
    p.arms[d] = unitpair(upper.slerp(V(a).normalized(), t, upper), lower.slerp(V(b).normalized(), t, lower))


def palm(actor, side, start, end, blend, weight):
    return dict(actor=actor, capture_side=side, at=start, end=end, blend=blend, palm=weight)


def selection(actor, legs, running):
    # Director owns the path. Fit adjacent cycles to speed and pose at the seam.
    spans = (
        [("sprint", 1, 30), ("run", 31, 48)]
        if running
        else [("walk", 1, 32), ("brisk", 33, 65), ("walk", 66, 98)]
    )
    sc = {
        "cast": {actor: [distance(1, running), 0, 90]},
        "actions": [
            dict(actor=actor, do=kind, at=a, end=b, to=[distance(b, running), 0]) for kind, a, b in spans
        ],
    }
    results = matching.suggest(sc, actor, {"legs": legs / 2.184}, 30)
    for result in results:
        sc["actions"][result["index"]]["capture"] = result["key"]
    return sc["actions"]


class Performance:
    def __init__(self, test, n, rigs):
        self.test = test
        self.rigs = rigs
        self.actions = []
        self.overlays = []
        self.hands = []
        self.contact = []
        self.seams = []
        self.offset = {}
        self.heels = {}
        self.report = dict(
            cycles=self.actions, layers=[], contacts=self.contact, palms=self.hands, measurements=[]
        )
        if test in ("walk", "brake"):
            leg = sum(rigs["walker"].b[k + ".L"].length for k in ("thigh", "shin"))
            self.actions.extend(selection("walker", leg, test == "brake"))
            for a in self.actions:
                clip = motion_bank.load(a["capture"], a["do"])["clip"]
                self.seams.append((a["at"], a["do"], {a["do"]: clip}))
            if test == "brake":
                self.overlay("walker", "brake", 27, 70, 0.69, "both")
                self.hands.extend(
                    [palm("walker", "R", 52, 114, 12, 0.87), palm("walker", "L", 42, 67, 9, 0.54)]
                )
            else:
                self.hands.append(palm("walker", "L", 21, 69, 14, 0.32))
        elif test == "flight":
            self.overlay("partner", "jump", 6, 42, 0.53, "both", 0, 0.65)
            self.overlay("partner", "jump", 67, 109, 0.42, "both", 0.42, 1)
            self.hands.extend(
                [palm("partner", "L", 19, 59, 11, 0.83), palm("partner", "both", 63, 98, 10, 0.72)]
            )
        elif test == "exchange":
            self.contact.append(
                dict(
                    hands=dict(lead="R", partner="L"),
                    at=26,
                    prepare=7,
                    hold=2,
                    release=9,
                    intensity=0.72,
                    sound="cloth",
                    point=[v / SCALE for v in (0.372, -0.55, 4.62)],
                )
            )
            self.hands.extend(
                [
                    palm("partner", "L", 14, 41, 9, 0.9),
                    palm("lead", "L", 53, 85, 12, 0.73),
                    palm("partner", "R", 101, 129, 9, 0.74),
                ]
            )
        else:
            self.hands.extend(
                [palm("lead", "both", 34, 68, 6, 0.94), palm("partner", "R", 49, 85, 13, 0.46)]
            )
        interaction.validate({"contacts": self.contact}, rigs, n)
        self.row = dict(id=test, first=1, frames=n, staging={"contacts": self.contact})

    def overlay(self, actor, kind, start, end, strength, side, a=0, b=1):
        choices = sorted(
            i["key"] for i in motion_bank.inventory()["items"] if i["metadata"]["category"] == kind
        )
        if not choices:
            raise ValueError("Missing motion category: " + kind)
        event = dict(
            actor=actor,
            do=kind,
            at=start,
            end=end,
            blend=10,
            strength=strength,
            capture=choices[0],
            capture_side=side,
        )
        sc = dict(cast={actor: [0, 0, 0]}, actions=[event])
        layer = Track(sc, actor, self.rigs[actor].rig, {}, 30)
        # Window the capture around take-off / absorption, never move the root twice.
        _, rows = layer.overlays[0]
        layer.overlays[0] = (event, rows[round(a * (len(rows) - 1)) : round(b * (len(rows) - 1)) + 1])
        self.overlays.append((actor, layer))
        self.report["layers"].append(dict(event, source_interval=[a, b]))

    def stride(self, f, step):
        _, kind, clips = self.seams[0]
        root, bones = capture(kind, step, clips)
        for start, kind, clips in self.seams[1:]:
            w = ramp(f, start - 9, start + 9)
            if not w:
                break
            other, pose = capture(kind, step, clips)
            root = root.lerp(other, w)
            bones = {k: q.slerp(pose[k], w) for k, q in bones.items()}
        return root, bones

    def apply(self, f, poses):
        for role, track in self.overlays:
            p = poses[role]
            angles = (*p.chest[:2], *p.head)
            args = dict(
                info=(None, None, None, None, angles, None),
                arms={d: list(pair) for d, pair in p.arms.items()},
            )
            track.overlay(f, args, amount)
            pitch, twist, *head = args["info"][4]
            p.chest = (pitch, twist, p.chest[2])
            p.head = tuple(head)
            p.arms = args["arms"]
        for role, p in poses.items():
            p.spread = {s: opening({"actions": self.hands}, role, s, f) for s in "LR"}
            # Oversized soles need a larger roll radius while the boot leaves the floor.
            for d, shoe in p.feet.items():
                if not shoe.supports and self.rigs[role].sole > 0.45:
                    shoe.pos.z += min(0.14, abs(shoe.pitch) * 0.012)
        if self.test in ("walk", "brake"):
            self.travel(f, poses["walker"])
        elif self.test == "exchange":
            self.exchange(f, poses)
        elif self.test == "impact":
            self.fall(f, poses)
        else:
            self.aerial(f, poses["partner"])

    def travel(self, f, p):
        running = self.test == "brake"
        stride = pi * f / (10.6 if running else 16.4)
        weight = 1 - ramp(f, 40, 58) if running else 1
        p.hip.y += 0.057 * sin(stride - 0.47) * weight
        p.pelvis = add(p.pelvis, 0, -4 * cos(stride) * weight, 3 * sin(stride - 0.53) * weight)
        p.chest = add(p.chest, 0, 3.8 * cos(stride - 0.25) * weight, -3.3 * sin(stride - 0.69) * weight)
        p.head = add(p.head, 1.35 * sin(2 * stride - 0.7) * weight, -3 * sin(f * 0.22), 1.2 * sin(f * 0.18))
        for d in (1, -1):
            p.shrug[d] = add(
                (*p.shrug[d], 0), d * 3 * sin(stride - 0.4) * weight, d * 5 * cos(stride - 0.28) * weight
            )[:2]
        if running:
            # The free hand draws in as the other palm takes the load.
            reach = beat(f, 51, 67, 75, 99)
            arm(p, 1, (0.47, -0.54, -0.74), (-0.39, -0.44, 0.86), reach)
            hide = beat(f, 59, 73, 78, 94)
            p.hip.z -= hide * 0.21
            p.head = add(p.head, 8 * hide, -12 * beat(f, 71, 81, 91, 104), -10 * reach)
            p.chest = add(p.chest, 6 * hide, 10 * reach, -6 * hide)
        else:
            glance = beat(f, 22, 38, 53, 78)
            p.head = add(p.head, -6 * glance, -13 * glance, -5 * glance)
            p.chest = add(p.chest, -3 * glance, -8 * beat(f, 29, 46, 60, 80))
            p.curl = 0.33 + 0.12 * sin(stride - 0.75)

    def exchange(self, f, poses):
        a, b = poses["lead"], poses["partner"]
        cue = self.contact[0]
        for role, p in poses.items():
            body = interaction.pose(cue, role, f)
            if body:
                d, reach, pitch, turn, nod = body
                p.chest = add(p.chest, pitch * 0.45, turn * 0.65)
                p.head = add(p.head, nod)
                if d in p.goals:
                    mark, w, pole = p.goals[d]
                    # Surface offsets between the end of each hand bone and the palm.
                    shift = V((0.15 if d > 0 else -0.14, 0, 0))
                    self.offset[role] = shift
                    target = V(cue["point"]) * SCALE + shift
                    aim(p, d, mark.lerp(target, reach), w, pole)
        # Lower the centre before the evade. Opposite arm sweeps for balance.
        evade = beat(f, 58, 68, 75, 88)
        a.hip.y -= 0.36 * evade
        a.hip.z -= 0.18 * evade
        if 1 in b.goals and 64 <= f <= 82:
            target, w, pole = b.goals[1]
            lift = beat(f, 64, 69, 75, 82)
            aim(b, 1, target + V((0.15, 0.04, 0.55)) * lift, w, (0.68, 0.22, -0.58))
        b.hip.z += 0.13 * evade
        a.chest = add(a.chest, 6 * evade, -15 * evade, 9 * evade)
        a.head = add(a.head, -7 * evade, 19 * beat(f, 69, 77, 80, 89))
        arm(a, 1, (0.48, 0.61, -0.65), (0.91, 0.32, -0.23), beat(f, 55, 68, 72, 91))
        arm(b, -1, (-0.74, 0.44, -0.62), (-0.52, -0.65, 0.51), beat(f, 61, 72, 76, 87))
        b.cloth += 0.12 * beat(f, 65, 75, 78, 92)
        for t, sign, power in [(51, 1, 0.65), (101, -1, 1)]:
            shock = beat(f, t, t + 4, t + 6, t + 17) * power
            arm(b, sign, (sign * 0.68, 0.48, -0.64), (sign * 0.62, 0.18, 0.79), shock)
            b.chest = add(b.chest, -10 * shock, sign * 12 * shock, sign * 5 * shock)
            b.head = add(b.head, -10 * shock, -sign * 12 * shock)
            b.hip.z -= 0.23 * beat(f, t + 3, t + 9, t + 11, t + 21) * power
            b.face["Grimace"] = max(shock, b.face.get("Grimace", 0))
        a.face["blink"] = max(a.face["blink"], beat(f, 65, 67, 68, 71))

    def record(self, f, marks):
        for event in self.contact:
            if event["at"] <= f < event["at"] + event["hold"]:
                adjusted = {
                    r: {"hand." + s: marks[r]["hand." + s] - self.offset[r]}
                    for r, s in event["hands"].items()
                }
                self.report["measurements"].extend(interaction.inspect(self.row, f, adjusted, SCALE))

    def fall(self, f, poses):
        a, b = poses["lead"], poses["partner"]
        coil = beat(f, 1, 18, 22, 32)
        b.hip.z -= 0.23 * coil
        b.chest = add(b.chest, 7 * coil, -9 * coil, -6 * coil)
        b.head = add(b.head, 7 * coil, -7 * coil)
        arm(b, 1, (0.4, -0.78, -0.4), (-0.32, -0.87, 0.45), coil)
        arm(b, 1, (0.48, 0.61, -0.58), (0.17, 0.37, -0.92), beat(f, 24, 34, 41, 59))
        b.cloth += 0.21 * beat(f, 23, 29, 30, 39) - 0.11 * beat(f, 37, 45, 48, 57)
        if 27 <= f < 34:
            # Keep the approach clear of the receiver's face. End the arc on the moving chest mark.
            end = self.rigs["lead"].solve(a)[-1]["chest"] + rz(a.yaw) @ V((0.22, -0.68, 0.27))
            path = [
                (27, (-2.47, -1.56, 4.45)),
                (29, (-1.69, -1.58, 4.34)),
                (31, (-0.79, -1.24, 3.98)),
                (32, (-0.36, -0.97, 3.91)),
                (34, end),
            ]
            target = V([curve(f, [(k, v[i]) for k, v in path]) for i in range(3)])
            aim(b, -1, target, ramp(f, 27, 31), (-0.93, 0.53, -0.57))
        # Open the silhouette of the leading arm on contact.
        arm(a, 1, (0.53, -0.14, -0.84), (0.26, -0.79, 0.61), beat(f, 22, 32, 34, 41))
        # Match the exact departure heading. Settle the trailing heel within reach.
        if f >= 35:
            for d, shoe in a.feet.items():
                lag = 3 if d == 1 else 0
                t = ramp(f, 34 + lag, 41 + lag)
                shoe.yaw += (9 if d == 1 else -25) * (1 - t)
                shoe.pos.z += 0.105 * beat(f, 34 + lag, 36 + lag, 39 + lag, 44 + lag)
                if d == 1:
                    shoe.pos.x += 0.26 * ramp(f, 67, 84)
                shoe.pos.z -= 0.053 * ramp(f, 68 + lag, 76 + lag)
                if f >= 70:
                    rest = self.heels.setdefault(d, shoe.pos.copy())
                    t = ramp(f, 70, 78)
                    shoe.pos.x += (rest.x - shoe.pos.x) * t
                    shoe.pos.y += (rest.y - shoe.pos.y) * t
        recoil = beat(f, 34, 40, 44, 55)
        a.head = add(a.head, -12 * recoil, -16 * recoil, 6 * recoil)
        a.chest = add(a.chest, -6 * recoil, -9 * recoil)
        for d in (-1, 1):
            t = beat(f, 34, 40 + d, 45 + d, 54)
            arm(a, d, (d * 0.7, -0.3, 0.46 * d), (d * 0.6, -0.61, 0.62), t)
        a.head = add(a.head, 10 * rebound((f - 59) / 30, 2, 6), 12 * ramp(f, 65, 84))

    def aerial(self, f, p):
        rise = beat(f, 21, 34, 37, 55)
        bank = beat(f, 35, 49, 53, 68)
        land = beat(f, 77, 86, 88, 103)
        p.head = add(p.head, -6 * rise, -24 * beat(f, 44, 56, 60, 74), -12 * bank)
        p.chest = add(p.chest, -7 * rise, -12 * bank, 10 * bank)
        for d, foot in p.feet.items():
            delay = 1 - d
            if not foot.supports:
                foot.yaw += (4 if d == 1 else -18) * (1 - ramp(f, 23, 32))
                foot.pos.z += 0.12 * beat(f, 23, 25, 26, 32) + 0.16 * beat(f, 71, 79, 80, 82 + delay)
                tuck = beat(f, 25 + delay, 38 + delay, 46 + delay, 59 + delay)
                foot.pos += rz(p.yaw) @ V(
                    (0.32 * d * tuck, (0.56 if d < 0 else -0.88) * tuck, (0.13 if d < 0 else 0.91) * tuck)
                )
            arm(p, d, (d * 0.52, -0.65, 0.53), (d * 0.2, -0.63, 0.8), rise * (0.92 if d == 1 else 0.13))
            arm(p, d, (d * 0.87, -0.33, 0.24 * d), (d * 0.91, -0.26, 0.24 * d), bank * 0.62)
        p.hip.z -= 0.12 * land
        p.pelvis = add(p.pelvis, 0, 9 * bank, -8 * bank)
        p.chest = add(p.chest, 0, 0, -12 * beat(f, 54, 64, 67, 81))
        p.cloth += 0.31 * rise - 0.29 * land
        p.head = add(p.head, 12 * rebound((f - 86) / 30, 1.9, 6))
