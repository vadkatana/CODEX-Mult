"""Frame-local acting, flight and shot design for the Production driver."""

from math import pi, sin

from .interaction import smooth

# pitch, head, cant, eyes, pose, gain, attack time, face channels
STATES = {
    "fear": (-11, -9, 5, 0.45, "shock", 0.86, 5, {"wide": 1, "open": 0.56, "worry.L": 1, "worry.R": 1}),
    "surprise": (-9, -15, -4, 0.18, "shock", 0.67, 8, {"wide": 1, "open": 0.76, "raise.L": 1, "raise.R": 1}),
    "anger": (13, 9, 0, 0, "guard", 0.88, 11, {"lower.L": 1, "lower.R": 1, "frown": 0.95}),
    "confusion": (4, -4, 14, -0.55, "mouth", 0.64, 10, {"raise.L": 1, "lower.R": 0.8, "open": 0.28}),
    "confidence": (-5, -8, -6, 0.18, "chest", 0.54, 15, {"smirk": 0.98, "raise.R": 0.8}),
    "fatigue": (18, 19, 7, -0.2, "rest", 0.8, 21, {"blink": 0.53, "open": 0.36, "worry.R": 0.52}),
    "pain": (24, 14, -11, 0, "chest", 0.94, 4, {"blink": 0.94, "frown": 1, "open": 0.56}),
    "tension": (7, 4, -3, 0.15, "guard", 0.63, 10, {"lower.L": 0.66, "lower.R": 0.77}),
    "calm": (1, 3, 0, 0.05, "rest", 0.94, 20, {"smile": 0.66}),
}


def apply(rule, actor, rig, f, args, face, gesture):
    """Envelopes overlap at a change of intention. Leave active IK hands alone."""
    from lot import M
    from skeleton import V

    loc, q, pivot, feet, angles, stride = args["info"]
    pitch, twist, nod, look, tilt = angles
    for cue in rule.get("acting", {}).get(actor, []):
        start, end = cue["at"], cue["end"]
        if not start <= f <= end:
            continue
        p, n, t, g, pose, gain, rise, keys = STATES[cue["state"]]
        w = smooth((f - start) / rise) * smooth((end - f) / 12) * cue["strength"]
        pitch += p * w
        nod += n * w
        tilt += t * w
        look += cue["look"] * w
        twist += w * t * 0.6
        for key, value in keys.items():
            face[key] = max(face.get(key, 0), w * value)
        gaze = g + cue["look"] / 38
        face["left" if gaze > 0 else "right"] = min(1, abs(gaze)) * w
        for d in (-1, 1):
            gesture(d, pose, w * gain * (0.83 if d < 0 else 1))
    for cue in rule.get("air", []):
        if cue["actor"] != actor or not cue["at"] <= f <= cue["end"]:
            continue
        u = (f - cue["at"]) / (cue["end"] - cue["at"])
        time = min(1, max(0, (u - 0.16) / 0.64))
        arc = 4 * time * (1 - time)
        if cue["kind"] == "fly":
            arc = smooth(time * 4) * smooth((1 - time) * 4)
        compress = sin(pi * min(1, u / 0.22)) ** 2 + sin(pi * max(0, (u - 0.78) / 0.22)) ** 2
        # Apply translation to the entire rig, then compress legs against planted feet.
        loc += q @ V((0, -cue["drift"] * arc, cue["height"] * arc)) * M
        settle = 0.12 * M * compress
        pivot.z -= settle / rig.scale.x
        loc.z -= settle
        pitch += compress * 17 + (-25 if cue["kind"] == "recoil" else 10) * arc
        for d in (-1, 1):
            feet[d].z += (0.31 + 0.09 * d) * arc
            gesture(d, "reel" if cue["kind"] == "recoil" else "air", arc * 0.85)
    args["info"] = loc, q, pivot, feet, (pitch, twist, nod, look, tilt), stride


def camera(cuts, f):
    """Independent shots, with no interpolation across an editorial boundary."""
    shot = next(c for c in cuts if c["at"] <= f <= c["end"])
    w = smooth((f - shot["at"]) / max(1, shot["end"] - shot["at"]))
    eye = [a + w * (b - a) for a, b in zip(shot["eye"], shot["to"])]
    return dict(eye=eye, aim=shot["aim"], lens=shot["lens"])


def validate(rule, cast, length):
    import math

    def check(ok):
        if not ok:
            raise ValueError("Проверьте интервалы, актёров и параметры режиссёрской карты")

    def scalar(n, a, b):
        return type(n) in (float, int) and math.isfinite(n) and a <= n <= b

    def window(c):
        check(type(c.get("at")) is int and type(c.get("end")) is int and 1 <= c["at"] <= c["end"] <= length)

    for k, cues in rule.get("acting", {}).items():
        check(k in cast and len(cues) <= 64)
        for c in cues:
            window(c)
            check(
                c.get("state") in STATES
                and scalar(c.get("strength"), 0, 1)
                and scalar(c.get("look"), -45, 45)
            )
    for c in rule.get("air", []):
        window(c)
        check(
            c["actor"] in cast
            and c["kind"] in ("jump", "fly", "recoil")
            and c["end"] - c["at"] >= 12
            and scalar(c.get("height"), 0.05, 4)
            and scalar(c.get("drift"), -3, 3)
        )
    start = 1
    for c in rule.get("cuts", []):
        window(c)
        check(c.get("type") in ("wide", "medium", "close") and c.get("actor") in cast)
        check(c["at"] == start and scalar(c["lens"], 18, 110))
        for key in ("eye", "aim", "to"):
            check(
                isinstance(c.get(key), list)
                and len(c[key]) == 3
                and all(scalar(n, -100, 100) for n in c[key])
            )
        check(math.dist(c["eye"], c["aim"]) > 0.01 and math.dist(c["to"], c["aim"]) > 0.01)
        start = c["end"] + 1
    if "cuts" in rule:
        check(start == length + 1)


def layers(scene, actors, job, captures):
    """Separate bone and expression channels on independent editable NLA tracks."""
    import bpy

    from engine.cinema.action_layer import layer

    for name, rig in actors.items():
        anim = rig.animation_data
        body, slot = anim.action, anim.action_slot
        face = body.copy()
        anim.action = None
        for action, label, facial in [(body, "Blocking", False), (face, "Acting", True)]:
            active = action.slots[slot.identifier]
            bag = action.layers[0].strips[0].channelbag(active)
            for curve in list(bag.fcurves):
                if curve.data_path.startswith('["') != facial:
                    bag.fcurves.remove(curve)
            if not bag.fcurves:
                continue
            action.name = name + " · " + label
            track = anim.nla_tracks.new()
            track.name = label
            strip = track.strips.new(action.name, 1, action)
            strip.action_slot = active
        if name in captures:
            layer(rig, captures[name], 1)
            anim.nla_tracks[-1].mute = True
    wav = job / "sound/mix.wav"
    if wav.exists():
        strip = scene.sequence_editor_create().strips.new_sound("Foley", str(wav), 1, 1)
        bpy.ops.file.pack_all()
        strip.sound.filepath = str(wav)
