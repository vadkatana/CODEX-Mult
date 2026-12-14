"""Time-warped CMU cycles and world-space footfalls for Story V2.

Coordinates in this module are rig units, +Z up and -Y forward. The horizontal
path belongs to the director. Only the residual of captured root motion is
added to it. Phase counts *steps*, with a left strike on even integers.
"""
from bisect import bisect_right
from math import ceil, cos, pi, radians, sin
from pathlib import Path
import json

from skeleton import E, Q, V, X, Z, clamp, rx, rz, smooth

DATA = json.loads((Path(__file__).resolve().parents[2] / "catalog/strides.json").read_text(encoding="utf8"))
GAITS = ("walk", "brisk", "run", "sprint")
TRAVEL = (*GAITS, "turn")
SIDES = ((1, ".L"), (-1, ".R"))


def mix(a, b, t):
    return a + (b - a) * t


def capture(kind, phase, clips=None):
    """Sample relative rotations on the short arc and compose in target order."""
    rows = (clips[kind] if clips and kind in clips else DATA["walk" if kind == "brisk" else kind])["knots"]
    return sample(rows, phase % 2 * len(rows) / 2)


def sample(rows, x):
    i = int(x)
    a, b = rows[i % len(rows)], rows[(i + 1) % len(rows)]
    pose = {}
    for j, (name, parent) in enumerate(DATA["parents"].items()):
        k = 3 + j * 4
        rotation = Q(a[k:k+4]).slerp(Q(b[k:k+4]), x - i)
        pose[name] = pose[parent] @ rotation if parent else rotation
    return V(a[:3]).lerp(V(b[:3]), x - i), pose


# Lower convex profile (y,z) measured from the ankle on the evaluated
# level-2 Sole mesh, including the ink shell. Cast.shape scales y only.
SOLE = ((.334, -.3025), (.3126, -.314), (.278, -.3184), (.2075, -.3208),
        (-.171, -.3236), (-.5491, -.3208), (-.6192, -.3184),
        (-.6537, -.314), (-.6755, -.3025))


def roll(angle, build):
    """Roll without slip. Integrate the current contact radius, not a fixed ankle."""
    a = radians(angle)

    def height(t):
        c, s = cos(t), sin(t) * build
        return -min(y * s + z * c for y, z in SOLE)

    n = 1 + int(abs(angle) / 2)
    dy = -a * sum(height(a * (i + .5) / n) for i in range(n)) / n
    return V((0, dy, height(a)))


def travel(t, duration, incoming, outgoing, start, brake):
    """Integral of a trapezoidal speed profile. Endpoint slopes in path units."""
    a, b = min(start, duration / 2), min(brake, duration / 2)
    speed = (1 - (a * incoming + b * outgoing) / 2) / (duration - (a + b) / 2)
    if t >= duration:
        return 1 + outgoing * (t - duration)
    if t < a:
        return t * mix(incoming, speed, t / (2 * a))
    if t > duration - b:
        u = duration - t
        return 1 - u * mix(outgoing, speed, u / (2 * b))
    return speed * (t - a / 2) + incoming * a / 2


class Strides:
    """One uninterrupted chain, possibly crossing shots and changing gait."""
    def __init__(self, actions, start, yaw, size, fps, options, length):
        self.yaw, self.size = yaw, size
        self.first, self.last = actions[0]["at"], actions[-1]["end"]
        self.through = self.last == length and options.get("through", actions[-1]["do"] in ("run", "sprint"))
        self.frames = [self.first] + [e["end"] for e in actions]
        self.points = [start] + [V((*e["to"], 0)) for e in actions]
        self.kinds = [e["do"] for e in actions]
        # Per chain, never mutate DATA across actors, jobs or episodes.
        self.clips = {k: DATA["walk" if k == "brisk" else k] for k in GAITS}
        if options.get("clips"):
            from engine.cinema.motion_bank import load
            for gait, key in options["clips"].items():
                if gait in self.kinds:
                    self.clips[gait] = load(key, gait)["clip"]
        self.takes = []
        for action in actions:
            kind = action["do"]
            if "capture" in action:
                from engine.cinema.motion_bank import load
                self.takes.append(load(action["capture"], kind)["clip"])
            else:
                self.takes.append(self.clips[kind])
        self.phase = [0.]
        self.rates = []
        velocities = []
        scale, leg, _ = size
        for i, kind in enumerate(self.kinds):
            clip = self.takes[i]
            dt = self.frames[i+1] - self.frames[i]
            v = (self.points[i+1] - self.points[i]) / dt
            velocities.append(v)
            speed = v.length * fps / scale
            nominal = clip["stride"] * leg / clip["seconds"]
            # Cadence changes less than stride length. Brisk is a faster walk.
            tempo = min(1.34, max(.83, (speed / nominal)**.3)) * (1.14 if kind == "brisk" else 1)
            if kind in GAITS[2:]:
                # A short run-up still needs a quick first exchange, not slow motion.
                tempo = max(tempo, 1.06 if kind == "run" else 1.12)
            rate = max(2 * tempo / (fps * clip["seconds"]), v.length / (scale * leg * (.94 if kind in GAITS[:2] else 1.64)))
            # A short shuffle should not spawn many in-place cycles.
            rate = min(rate, max(1. / dt, v.length / (scale * leg * .28)))
            self.rates.append(rate)
            self.phase.append(self.phase[-1] + dt * rate)
        # Truncate through a cut, otherwise include a final collecting step.
        self.skip = .38 if self.kinds[0] in GAITS[:2] else .15
        goal = self.phase[-1] + self.skip if self.through else max(2, round(self.phase[-1] + .92))
        self.factor = (goal - self.skip) / self.phase[-1]
        self.slopes = [0.]
        for prev, v in zip(velocities, velocities[1:]):
            # A reversal must first decelerate. Turns have separate planted steps.
            self.slopes.append(min(prev.length, v.length) if prev.dot(v) > 0 else 0.)
        self.slopes.append(velocities[-1].length if self.through else 0.)
        self.start = options.get("start", max(1, round(fps * .23)))
        self.brake = options.get("brake", max(1, round(fps * .3)))
        self.change = options.get("change", max(1, round(fps * .34)))
        # Leave only a short collecting step after the last strike. In a fast
        # stop, forcing both feet to the destination a full stride before the
        # end would put the next heel beyond leg reach.
        self.goal = goal
        self.delay = 0.
        if not self.through:
            while self.delay < .55 and (self.points[-1]-self.position(self.time(goal-1))).length > .32*leg*scale:
                self.delay += .05
        self.contacts = [self.contact(i, goal) for i in range(ceil(goal) + 3)]

    def segment(self, f):
        return min(len(self.kinds)-1, max(0, bisect_right(self.frames, f)-1))

    def position(self, f):
        i = self.segment(f)
        dt = self.frames[i+1] - self.frames[i]
        delta = self.points[i+1] - self.points[i]
        length = max(delta.length, 1e-8)
        return self.points[i] + delta * travel(f-self.frames[i], dt, self.slopes[i]/length,
                                               self.slopes[i+1]/length, self.start, self.brake)

    def time(self, step):
        if not self.through:
            step += self.delay * max(0, 1-abs(step-self.goal+1))
        p = (step - self.skip) / self.factor
        i = min(len(self.kinds)-1, max(0, bisect_right(self.phase, p)-1))
        return self.frames[i] + (p - self.phase[i]) / self.rates[i]

    def blend(self, f):
        i = self.segment(f)
        if i and f < self.frames[i] + self.change / 2:
            i -= 1
        if i + 1 == len(self.kinds):
            return i, i, 0.
        center = self.frames[i+1]
        return i, i+1, E(f, center-self.change/2, center+self.change/2)

    def gait(self, f):
        i, j, weight = self.blend(f)
        return self.kinds[i], self.kinds[j], weight

    def contact(self, i, goal):
        scale, leg, width = self.size
        d = 1 if i % 2 == 0 else -1
        f = self.time(i)
        a, b, w = self.gait(f)
        run, sprint = (mix(float(a in group), float(b in group), w)
                       for group in (("run", "sprint"), ("sprint",)))
        hold = 1.19 - .50 * run - .12 * sprint
        final = not self.through and i >= goal - 1
        if i == 0 or final:
            pos = self.points[0 if i == 0 else -1]
            spread = .47
        else:
            # At impact the planted foot leads the hip. Leave room for push-off.
            pos = self.position(self.time(i + hold * (.45 - .1 * run)))
            spread = .37 - .065 * run
        anchor = pos + rz(self.yaw) @ X * (spread * d * width * scale)
        heel = 0 if i == 0 or (final and i >= goal) else -14 + 9 * run + 7 * sprint
        toe = 0 if final else 23 + 12 * run + 7 * sprint
        return anchor, (2. if final else hold), heel, toe

    def foot(self, d, suffix, step, fk, hip, run, sprint, weight):
        scale, leg, build = self.size
        i = int(step)
        if (i % 2 == 0) != (d == 1):
            i -= 1
        if i < 0:
            anchor = self.points[0] - rz(self.yaw) @ X * (.47 * build * scale)
            hold, heel, toe = 1. + self.skip, 0., 0.
        else:
            anchor, hold, heel, toe = self.contacts[i]
        t = step - i
        q = rz(self.yaw)
        if t <= hold:
            u = t / hold
            angle = heel * (1-E(u, 0, .28)) + toe * E(u, .61, 1)
            state = "heel" if angle < -.01 else "toe" if angle > .01 else "flat"
            return anchor + q @ roll(angle, build) * scale, angle, state
        goal, _, land, _ = self.contacts[i+2]
        u = clamp((t-hold)/(2-hold))
        # Late knee extension: heel trails, gathers under the hip, then reaches.
        swing = sin(pi*u)**2
        k = smooth(u)
        if not self.through and i+2 >= self.goal-1:
            # Reach the braking mark late. Avoid kicking out in front.
            k *= .58 + .42*k
        angle = mix(toe, land, k)
        angle += (max(0., min(80., fk["foot"+suffix].to_euler().x*180/pi)) - angle) * swing * weight
        ankle = anchor.lerp(goal, k) + q @ roll(angle, build) * scale
        ankle.z += (.14 + .26 * run + .17 * sprint) * swing * scale
        # FK reference in T-pose space. Use the character leg lengths, damp
        # cross-over on this wide stylised rig and fade to exact IK at contact.
        swing_leg = (fk["thigh"+suffix] @ -Z + fk["shin"+suffix] @ -Z) * (leg / 2)
        swing_leg.x = d * (.12 * build + min(.09, abs(swing_leg.x) * .3))
        follow = hip + q @ swing_leg * scale
        follow.z = max(ankle.z, follow.z)
        ankle = ankle.lerp(follow, swing * weight * (.64 + .22 * run))
        # Swing targets are free. Clear the ground without tugging the pelvis
        # down towards a future foothold, especially on the last braking step.
        v = (hip - ankle) / scale
        ankle.z = max(ankle.z, hip.z-scale*(max(.04, (leg-.04)**2-v.xy.length_squared)**.5))
        return ankle, angle, "swing"

    def pose(self, f, args):
        _, _, pivot, _, angles, _ = args["info"]
        pitch, twist, nod, look, tilt = angles
        scale, leg, build = self.size
        pos, q = self.position(f), rz(self.yaw)
        i = self.segment(f)
        step = round(self.skip + (self.phase[i] + (f-self.frames[i]) * self.rates[i]) * self.factor, 9)
        if not self.through and step > self.goal-2:
            remaining = self.goal-step
            if remaining < 1-self.delay:
                step = self.goal-remaining/(1-self.delay)
            else:
                step = self.goal-2+(2-remaining)/(1+self.delay)
        left, right, w = self.blend(f)
        a, b = self.kinds[left], self.kinds[right]
        rows = self.takes[left]["knots"]
        root, fk = sample(rows, step % 2 * len(rows) / 2)
        if w:
            rows = self.takes[right]["knots"]
            other, pose = sample(rows, step % 2 * len(rows) / 2)
            root = root.lerp(other, w)
            fk = {k: v.slerp(pose[k], w) for k, v in fk.items()}
        run = mix(float(a in GAITS[2:]), float(b in GAITS[2:]), w)
        sprint = mix(float(a == "sprint"), float(b == "sprint"), w)
        lead = E(f, self.first, self.first+self.start)
        stop = 0 if self.through else E(f, self.last-self.brake, self.last)
        weight = lead * (1-stop)
        impulse = 4*(lead*(1-lead)-stop*(1-stop))
        # COM: over the supporting shoe, low under load, highest in flight.
        offset = root * leg
        offset.x = offset.x*.58 + (.12 - .052*run)*sin(pi*(step+.1))
        offset.y = .36*offset.y - .095*impulse
        offset.z = offset.z * .83 - .04 - .09*run - .07*abs(impulse)
        shift = offset * weight
        pelvis = fk["hips"].to_euler()
        chest = fk["chest"].to_euler()
        yaw = 180/pi * pelvis.z
        counter = 180/pi * chest.z
        pitch += (chest.x*180/pi*.56 + run*13 + sprint*5 + impulse*(6+6*run))*weight
        twist += (.62*counter + (5+6*run)*cos(pi*(step-.06)))*weight
        nod += (fk["head"].to_euler().x*8 + 5*run)*weight
        tilt += chest.y*24*weight
        args["pelvis"] = (weight*yaw, weight*pelvis.y*38)
        args["wrists"] = {}
        for d, suffix in SIDES:
            # The source arms point out in T; the hero rests with arms down.
            upper, lower = (fk[k+suffix] @ (d*X) for k in ("upper_arm","forearm"))
            upper.x = d * max(.21, min(.42, upper.x*d))
            lower = rx(-run*(6+6*max(0.,-upper.y))) @ lower
            lower.x = max(-.4, min(.4, lower.x))
            for j, direction in enumerate((upper, lower)):
                arm = args["arms"][d][j]
                args["arms"][d][j] = arm.lerp(direction.normalized(), weight).normalized()
            args["wrists"][d] = weight * (fk["hand"+suffix].rotation_difference(fk["forearm"+suffix]).x * -38
                                           + 5*d*sin(pi*(step-.24)))
        angles = pitch, twist, nod, look, tilt
        hip = pos + q @ (pivot + shift) * scale
        targets = {d:self.foot(d, suffix, step, fk, hip + q @ V((d*.252*build, 0, .16))*scale,
                               run, sprint, weight) for d, suffix in SIDES}
        return pos, q, shift, angles, targets


def turn(event, pos, yaw, size, f, args, window):
    """Step around a planted foot. The loaded shoe never spins with the root."""
    start, end, angle = event["at"], event["end"], event["angle"]
    scale, _, build = size
    u = clamp((f-start)/(end-start))
    n = 1 + ceil(abs(angle) / 64)
    t = n * u
    first = 1 if angle > 0 else -1
    # Ease the body across the foot exchanges, not at every little step.
    ease = min(.5, window/(end-start))
    theta = yaw + angle * travel(f-start, end-start, 0, 0, ease*(end-start), ease*(end-start))
    pitch, twist, nod, look, tilt = args["info"][4]
    lean = first * sin(pi*u)**2
    angles = pitch + 4*abs(lean), twist + 10*lean, nod, look + 18*lean, tilt + 2*lean
    shift = V((-.135*first*sin(pi*t), 0, -.085*abs(lean)))
    targets = {}
    for d, _ in SIDES:
        facing, lift = yaw, 0.
        for j in range(int(d != first), n, 2):
            v = clamp(t-j)
            facing = mix(facing, yaw + angle*min(1, (j+1)/max(1,n-1)), smooth(v))
            lift += .19*sin(pi*v)**2
        q = rz(facing)
        foot = pos + q @ V((d*.47*build, 0, .3236+lift)) * scale
        targets[d] = foot, 0., "swing" if lift > .0001 else "flat", q
    return pos, rz(theta), shift, angles, targets


class Track:
    def __init__(self, sc, actor, rig, profile, fps):
        self.options = sc.get("locomotion", {})
        self.origin = V((*sc["cast"][actor][:2], 0))
        self.yaw = sc["cast"][actor][2]
        leg = sum(rig.data.bones[n+".L"].length for n in ("thigh", "shin"))
        self.size = (rig.scale.x, leg, profile.get("build", 1))
        self.parts = []
        self.overlays = []
        for event in sc.get("actions", []):
            if event["actor"] == actor and "capture" in event and event["do"] not in GAITS:
                from engine.cinema.motion_bank import load
                self.overlays.append((event, load(event["capture"])["clip"]["knots"]))
        events = [e for e in sc.get("actions", []) if e["actor"] == actor and e["do"] in TRAVEL]
        pos, yaw = self.origin, self.yaw
        i = 0
        while i < len(events):
            event = events[i]
            i += 1
            if event["do"] in GAITS and (V((*event["to"], 0))-pos).length < .001:
                continue
            if event["do"] == "turn":
                if not event["angle"]:
                    continue
                yaw += event["angle"]
                self.parts.append((event["at"], event["end"], event, pos, yaw))
            else:
                chain = [event]
                while i < len(events) and events[i]["do"] in GAITS and events[i]["at"] == chain[-1]["end"]+1:
                    if events[i]["to"] == chain[-1]["to"]:
                        break
                    chain.append(events[i])
                    i += 1
                path = Strides(chain, pos, yaw, self.size, fps, self.options, sc["length"])
                pos = path.points[-1]
                self.parts.append((path.first, path.last, path, pos, yaw))

    def overlay(self, f, args, envelope):
        # Keep the gait's root and contacts. The final IK pass owns reach targets.
        for event, rows in self.overlays:
            weight = envelope(event, f)
            if not weight:
                continue
            u = (f-event["at"])/(event["end"]-event["at"])
            _, pose = sample(rows, clamp(u)*(len(rows)-1))
            loc, q, pivot, feet, angles, walk = args["info"]
            pitch, twist, nod, look, tilt = angles
            chest = pose["chest"].to_euler()
            pitch += weight * max(-20, min(20, chest.x*45))
            twist += weight * max(-26, min(26, chest.z*50))
            nod += weight * max(-14, min(14, (pose["head"].to_euler().x-chest.x)*45))
            for d, suffix in SIDES:
                if event.get("capture_side", "both") not in ("both", suffix[1]):
                    continue
                dst = args["arms"][d]
                # Transport the elbow in the shoulder's moving basis. Blending
                # forearms independently can take the opposite arc through a wave.
                shoulder, elbow = (v.normalized() for v in dst)
                target, tip = (rz(-twist*.58) @ (pose[part+suffix] @ (d*X))
                               for part in ("upper_arm", "forearm"))
                lift = shoulder.rotation_difference(target)
                rot = Q().slerp(lift, weight)
                bend = shoulder.rotation_difference(elbow)
                desired = shoulder.rotation_difference(lift.inverted() @ tip)
                dst[0] = rot @ shoulder
                dst[1] = rot @ (bend.slerp(desired, weight) @ shoulder)
                wrists = args.setdefault("wrists", {-1:0., 1:0.})
                bend = pose["forearm"+suffix].rotation_difference(pose["hand"+suffix]).to_euler().x
                wrists[d] = mix(wrists[d], max(-42, min(42, bend*57.3)), weight)
            args["info"] = loc, q, pivot, feet, (pitch, twist, nod, look, tilt), walk

    def apply(self, f, args):
        loc, old, pivot, feet, angles, walk = args["info"]
        pos, yaw = self.origin, self.yaw
        shift, targets = V(), None
        scale, _, build = self.size
        for start, end, path, dest, facing in self.parts:
            if f < start:
                break
            if f <= end:
                if isinstance(path, Strides):
                    pos, q, shift, angles, targets = path.pose(f, args)
                else:
                    pos, q, shift, angles, targets = turn(path, pos, yaw, self.size, f, args,
                                                          self.options.get("turn", 5))
                break
            pos, yaw = dest, facing
        if targets is None:
            q = rz(yaw)
            targets = {}
            for d, p in feet.items():
                angle = args["rock"] if d == -1 else 0
                foot = p.copy()
                if d == 1 and args["rock"]:
                    foot.y = 0.  # lead shoe remains planted during fall/rise
                ground = roll(angle, build).z
                foot.z = max(ground, foot.z - .0124)
                state = "flat" if foot.z < .324 else "swing"
                if angle:
                    # Studio's kneel goes from 0 to 49 degrees of rear foot pitch.
                    # Lift the toe before retracting the shoe, then load it while
                    # the knee is down. Reverse the same arc when getting up.
                    down = clamp(angle / 49)
                    foot.y *= down * (3 - 2*down)
                    foot.z = ground + .24 * 4*down*(1-down)
                    state = "toe" if down == 1 else "swing"
                targets[d] = pos + q @ foot * scale, angle, state
        if args["plant"]:
            goal, k = args["plant"]
            args["plant"] = pos + q @ old.inverted() @ (goal - self.origin), k
        pivot += shift
        loc = pos + q @ (old.inverted() @ (loc - self.origin) + shift*scale)
        contacts, rotations = {}, {}
        for d, (world, angle, state, *facing) in targets.items():
            feet[d] = q.inverted() @ (world - pos) / scale
            rotations[d] = q.inverted() @ (facing[0] if facing else q) @ rx(angle)
            contacts[d] = state
        args.update(info=(loc, q, pivot, feet, angles, walk), soles=rotations, contacts=contacts)
