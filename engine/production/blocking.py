"""Layer pose and path tracks over the Director's existing mocap and IK solves."""

from skeleton import *
from support import constrained
from effects import insert
from lot import W, M
import acting, wardrobe, portrait


def curve(keys, f, default):
    if not keys:
        return default
    return track(f, keys)


def drive(actors, profiles, keys, cues, sc, row, f, F, walk, continuous):
    rule = row["staging"]
    span = row["frames"]
    t = (f - 1) / max(1, span - 1)
    result = {}
    inputs = {}
    for k, a in actors.items():
        args, face, target, breath, beat = acting.animate(
            k, a, sc, f, profiles[k], cues, F - f, 30, walk.get(k)
        )
        if "acting" in rule or "air" in rule:
            from engine.production import drama
            def perform(d, name, strength):
                l,m,n,r,j,h = poses[name]
                pair = args["arms"][d]
                for i,axis in enumerate(((d*l,m,n),(d*r,j,h))):
                    pair[i] = pair[i].lerp(V(axis).normalized(),strength).normalized()
            drama.apply(rule,k,a,f,args,face,perform)
        if rule.get("beats"):
            from engine.production.sequence import apply
            apply(rule, k, a, f, args)
        x, y, h, yaw = curve(rule.get("paths", {}).get(k), f, row["cast"][k])
        loc, q, pivot, feet, (pitch, twist, nod, look, tilt), stride = args["info"]
        base = row["cast"][k]
        if k not in walk or not any(
            e["actor"] == k and e["do"] in ("walk", "run", "brisk", "sprint") for e in sc["actions"]
        ):
            loc += W((x - base[0], y - base[1], 0))
        q = rz(yaw - base[3]) @ q
        pose = rule.get("poses", {}).get(k, "")

        def arm(d, u, v, g=1.0):
            args["arms"][d] = [p.lerp(V(e).normalized(), g) for p, e in zip(args["arms"][d], (u, v))]

        def gesture(d, name, g=1.0):
            l, m, n, r, j, h = poses[name]
            arm(d, (d * l, m, n), (d * r, j, h), g)

        def reach(d, p, k):
            args.setdefault("soles", {-1: Q(), 1: Q()})
            args.setdefault("contacts", {-1: 1, 1: 1})
            args.setdefault("reaches", {})[d] = (V(p), k)

        if pose in ("hover", "fly"):
            h += 0.052 * sin(F * 0.087) * clamp(h * 2)
            for d in (-1, 1):
                arm(d, (d * 0.29, 0.16, -1), (d * 0.16, -0.18, -1))
                feet[d].z += (0.39 if d == 1 else 0.043) * clamp(h * 1.6)
            nod += 7 if pose == "hover" else -24 * smooth(t * 3)
            if pose == "fly":
                pitch += 16 * sin(pi * t)
                twist += 12 * sin(2 * pi * t)
        if pose in ("guard", "strike", "recoil", "wave", "hood"):
            angle = sin(t * pi * 3.5)
            pitch += 7 + 4 * angle
            for d in (-1, 1):
                gesture(d, "guard", 0.83)
                feet[d] += V((0.15 * d, -d * 0.27, 0))
            if pose == "wave":
                g = smooth((t - 0.05) / 0.245)
                for d in (-1, 1):
                    arm(d, (d * 0.38, -1, 0.13), (d * 0.24, -1, 0.26), g)
                pitch += 16 * g - 23 * exp(-(((t - 0.34) / 0.093) ** 2))
                face["lower.R"] = face["lower.L"] = 1
                face["open"] = 0.6 * g
            if pose == "recoil":
                pitch -= 38 * max(0, sin(pi * t))
                tilt += 18 * sin(pi * t)
            if pose == "strike":
                twist += 23 * angle
        if pose == "cover":
            m = smooth((t - 0.56) * 4) if k in rule.get("paths", {}) else 1
            h -= 0.36 * m
            pitch += m * 20
            look -= m * 11
            for d in (-1, 1):
                gesture(d, "chest", m * 0.77)
        if pose in ("lift", "throw"):
            g = smooth((t - 0.19) / 0.56) if pose == "lift" else 1.0
            release = smooth((t - 0.29) / 0.28) if pose == "throw" else 0
            twist -= 24 * release
            pitch += 20 * (1 - g) + 29 * release
            nod -= 21 * g * (1 - release)
            lift = V((0.34 + 0.32 * (1 - g) - 0.89 * release, -0.085, 0.84 + g * 1.027 - 0.42 * release))
            reach(1, W((x, y, h)) + W(lift), 1)
            arm(-1, (-0.67, 0.04, -1), (-0.26, -0.37, -1))
            face["frown"] = 0.84
        if pose in ("kneel", "whisper", "sink", "down", "slide"):
            drop = 1 if pose == "down" else smooth((t - 0.43) / 0.34) if pose == "sink" else 0.0
            kneel = smooth(t * 1.42) if pose == "slide" else 1.0
            if pose == "kneel" and continuous.get(k) == "down":
                pitch += 26 * (1 - smooth(t * 2.7))
                h -= 0.28 * (1 - smooth(t * 2.7))
            if pose == "kneel" and k in continuous and continuous[k] == "tumble":
                kneel += 0.37 * (1 - smooth(t * 1.33))
            h -= kneel * 0.491
            pitch += kneel * (28 + 4 * sin(F * 0.105))
            nod += 4 * sin(F * 0.107) + 5
            feet[-1] += V((0, 1.52, 0.62)) * kneel
            feet[1] += V((0.11, -0.62, 0.35)) * kneel
            arm(-1, (-0.26, -0.64, -0.73), (-0.27, -0.28, -0.89))
            gesture(1, "chest", 0.66)
            if pose == "whisper":
                look += 24 * smooth(t * 2.7)
                nod += 6 * cos(pi * t)
                face["right"] = 0.94 * smooth(t * 4.8)
                face["worry.L"] = 0.81
            if drop:
                angle = rule.get("fall_angle", -83) * drop
                q = q @ ry(angle)
                h += 0.517 * (1 - cos(radians(angle)))
                face["blink"] = drop
        if pose == "tumble":
            q = q @ rx(-49 * sin(pi * t))
            tilt += 25 * sin(pi * t)
            for d in (-1, 1):
                gesture(d, "reel")
        if pose in ("loom", "finish"):
            g = smooth((t - 0.56) * 2.5) if pose == "loom" else 1 - smooth((t - 0.29) * 5)
            if pose == "finish":
                twist += 47 * pulse(t, 0.19, 0.41, 0.5, 0.75)
                pitch += 19 * pulse(t, 0.36, 0.48, 0.56, 0.79)
            arm(-1, (-0.42, -0.57, 0.51), (-0.066, 0.36, 0.96), g)
            arm(1, (0.4, -1, 0), (0.09, -1, 0.04))
        if pose in ("shock", "silence"):
            g = smooth((t - 0.12) * 4.5)
            look -= 12 * g
            pitch -= 4.6 * g
            nod -= 5 * g
            face["right"] = 0.32 + 0.44 * g
            face["blink"] = 0.87 * exp(-(((t - 0.206) / 0.036) ** 2))
            face["open"] = 0.24 * g if pose == "shock" else 0
            if pose == "silence":
                for d in (-1, 1):
                    reach(d, loc + q @ (V((d * 0.106, -0.749, 5.067)) * a.scale.x), smooth(t * 4))
        # Optional authored performance channels in local shot frames.
        layer = rule.get("performance", {}).get(k, {})
        if layer:
            def value(channel):
                return curve(layer.get(channel), f, [0.0])[0]
            pitch += value("pitch")
            twist += value("twist")
            tilt += value("tilt")
            nod += value("nod")
            look += value("look")
            h += value("rise")
            # Rotate around the pelvis during airborne arcs, keeping the root path continuous.
            if "tumble" in layer:
                x_angle, y_angle, z_angle = track(f, layer["tumble"])
                rot = q @ rz(z_angle) @ ry(y_angle) @ rx(x_angle)
                hip = a.data.bones["hips"].head_local * a.scale.x
                loc += (q @ hip) - (rot @ hip)
                q = rot
            for d, suffix in [(-1, "R"), (1, "L")]:
                if "hand." + suffix in layer:
                    target = track(f, layer["hand." + suffix])
                    reach(d, W(target[:3]), clamp(target[3]))
                if "foot." + suffix in layer:
                    feet[d] += V(track(f, layer["foot." + suffix]))
                if "arm." + suffix in layer:
                    v = track(f, layer["arm." + suffix])
                    arm(d, v[:3], v[3:6], v[6])
            for name, points in layer.get("face", {}).items():
                face[name] = track(f, points)[0]
        for event in rule.get("contacts", []):
            from engine.production import interaction
            sample = interaction.pose(event, k, f)
            if sample:
                d, weight, lean, turn, head = sample
                pitch += lean
                twist += turn
                nod += head
                point, influence = interaction.trajectory(event, row["cast"], k, f, weight)
                reach(d, W(point), influence)
        loc.z += h * M
        args["info"] = loc, q, pivot, feet, (pitch, twist, nod, look, tilt), stride
        inputs[k] = args, face, pose, breath, beat
        result[k] = constrained(a, **args)
    interactions = rule.get("pairs", []) + ([rule["pair"]] if "pair" in rule else [])
    for striker, other, at in interactions:
        u = pulse(f, at - 13, at - 1, at + 2, at + 14)
        if u > 0:
            args = inputs[striker][0]
            args.update(side=-1, punch=u)
            result[striker] = constrained(actors[striker], goal=result[other][1]["face"], **args)
    for k, a in actors.items():
        args, face, pose, breath, beat = inputs[k]
        a.location, q = args["info"][:2]
        if a.rotation_quaternion.dot(q) < 0:
            q.negate()
        a.rotation_quaternion = q
        insert(a, F, "location", "rotation_quaternion")
        for bone, q in result[k][0].items():
            pb = a.pose.bones[bone]
            if pb.rotation_quaternion.dot(q) < 0:
                q.negate()
            pb.rotation_quaternion = q
            insert(pb, F, "rotation_quaternion")
        for side in ["R", "L"]:
            spread = acting.opening(sc, k, side, f)
            for n in range(4):
                b = a.pose.bones["digit" + str(n) + "." + side]
                base_rotation = rz(
                    (1 if side == "L" else -1)
                    * (3 * sin(0.132 * F + n) + (-25 if pose in ("wave", "lift", "throw") else 0))
                )
                b.rotation_quaternion = acting.digit(b, base_rotation, side, n, spread)
                insert(b, F, "rotation_quaternion")
        for name in list(a.keys()):
            if type(a[name]) == float and name != "tf_height":
                a[name] = float(clamp(face.get(name, 0)))
                insert(a, F, '["' + name + '"]')
        portrait.pose(keys[k], a, cues.get(k, {}).get(str(F)), F)
        if a.get("tf_expression_map"):
            from engine.cinema import expression_map
            expression_map.apply(a, face, args["info"][4], breath, beat, F)
        wardrobe.wind(
            a,
            F,
            F,
            0.94 * smooth(t * 2.8)
            if pose == "fly"
            else 0.43
            if pose in ("hover", "recoil", "strike")
            else 0.09,
            pulse(t, 0.21, 0.38, 0.48, 0.68) if pose == "hood" else 0,
        )
    return {k: v[1] for k, v in result.items()}


def aim(cam, row, f, F, marks, notes):
    r = row["staging"]
    t = (f - 1) / max(1, row["frames"] - 1)
    g = smooth(t)
    lead = r.get("lead", next(iter(marks)))
    target = marks[lead]["face"]
    if r.get("cuts"):
        from engine.production.drama import camera
        r = camera(r["cuts"],f)

    def move(field, fallback):
        if field + "_track" in r:
            return W(track(f, r[field + "_track"]))
        a = W(r[field]) if field in r else fallback
        return a.lerp(W(r[field + "2"]), g) if field + "2" in r else a

    focus = move("aim", target)
    pos = move("eye", focus + V((0, -13, 1)))
    if r.get("locked"):
        focus = target + W(r["locked"])
    if r.get("portrait"):
        # Look at the animated face, including crouches and head turns.
        off = W(r["portrait"])
        focus = target - W((0, 0, 0.016))
        pos = focus + off
    if "follow" in r:
        focus.z = marks[r["follow"]]["face"].z - M * 0.368
    if r.get("insert") and f >= r["insert"][0]:
        pos, focus = map(W, r["insert"][1:])
    if "shake" in r:
        j = f - r["shake"]
        if 0 <= j < 15:
            focus += V((0.19 * sin(f * 2.6), 0, 0.22 * cos(f * 1.65))) * (1 - j / 15)
    note = notes.get(row["id"], {})
    pos = focus + (pos - focus) * note.get("distance", 1)
    focus.z += note.get("elevation", 0) * M
    cam.location = pos
    cam.rotation_mode = "QUATERNION"
    q = (focus - pos).to_track_quat("-Z", "Y")
    if cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.rotation_quaternion = q
    cam.data.lens = r.get("lens", 45)
    cam.data.dof.focus_distance = max(0.05, (focus - pos).length)
    cam.data.dof.aperture_fstop = 0.58 if cam.data.lens >= 60 else 5.2
    insert(cam, F, "location", "rotation_quaternion")
    insert(cam.data, F, "lens")
    insert(cam.data.dof, F, "focus_distance", "aperture_fstop")
    return pos, focus
