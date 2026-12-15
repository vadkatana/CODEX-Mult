"""Plan a continuous duet inside one Production shot. No inference or network on import."""

from typing import ClassVar

from engine.cinema import motion_bank
from engine.production import drama, set_assets

from .screenplay import Reader, Russian


class DuetReader(Russian):
    words: ClassVar[dict[str, str]] = {
        **Russian.words,
        "attack": "атакует",
        "block": "блокирует|защищается",
        "dodge": "уклоняется",
        "anger": "злится|хмурится",
        "confusion": "недоумевает",
        "tension": "напрягается",
        "confidence": "усмехается",
        "pain": "морщится",
        "fatigue": "устает",
        "calm": "успокаивается",
        "surprise": "удивляется",
        "jump": "прыгает",
        "fly": "взлетает",
        "recoil": "отлетает|отскакивает",
        "drop": "падает фонарь|фонарь падает",
    }


def street():
    """Night courtyard, metres. Keep the centre clear for both players."""
    rows = [
        ("BuildingGarage", -3, 5.6, 3.7, 180),
        ("BuildingSmallC", 3.9, 5.6, 6.1, 180),
        ("BuildingSmallB", 8, 5, 6, 180),
        ("BuildingSmallA", -8, 6, 7, 180),
        ("GrassTreesTall", 3.7, 3.3, 3.15, 50),
        ("GrassTreesTall", -5, 2.4, 3.3, 25),
        ("VehicleTruckRed", -2.5, 2.2, 1.32, -84),
        ("VehicleMotorcycle", 1.94, 1.4, 1.16, 25),
        ("Lantern", -1.62, 0.16, 0.4, 0),
        ("Lantern", 1.52, 0.62, 0.39, 25),
    ]
    return {
        f"Street{i}": dict(asset=name, point=[x, y, 0], height=h, yaw=yaw, tint=[0.37, 0.43, 0.69])
        for i, (name, x, y, h, yaw) in enumerate(rows)
    }


def direct(
    text, actors, length, *, tempo=1.0, intensity=0.78, pause=12, reverse=False, reader: Reader | None = None
):
    """Plug in a Reader returning typed intents. Never execute provider-supplied paths."""
    if (
        type(length) is not int
        or type(pause) is not int
        or len(actors) != 2
        or not 150 <= length <= 450
        or not 0.6 <= tempo <= 1.6
        or not 0 <= intensity <= 1
        or not 0 <= pause <= 60
    ):
        raise ValueError("Нужны две роли, 150–450 кадров, темп 0.6–1.6, сила 0–1, пауза до 60 кадров")
    left, right = list(actors)[::-1] if reverse else list(actors)
    intents = (reader or DuetReader()).parse(text, tuple(actors), left)
    if not 1 <= len(intents) <= 32:
        raise ValueError("Нужно от 1 до 32 намерений")
    events = []
    waiting = None
    for m in intents:
        if m.actor not in actors or (m.detail and m.kind != "look"):
            raise ValueError("Проверьте роль и описание действия")
        if waiting:
            if m.kind not in ("block", "dodge") or waiting == m.actor:
                raise ValueError("После атаки укажите блок или уклонение второй роли")
            events.append((waiting, m.kind, m.actor))
            waiting = None
        elif m.kind == "attack":
            waiting = m.actor
        elif m.kind in (*drama.STATES, "look", "pause", "drop", "fly", "jump", "recoil"):
            if m.kind == "look" and (m.detail not in actors or m.detail == m.actor):
                raise ValueError("Укажите партнёра для взгляда")
            events.append((m.actor, m.kind, m.detail))
        else:
            raise ValueError("Нет связанного движения для " + m.kind)
    if waiting:
        raise ValueError("Не задана реакция партнёра")
    inventory = {r["metadata"].get("take"): r["key"] for r in motion_bank.inventory()["items"]}

    def clip(actor, take, side, sample, **options):
        if take not in inventory:
            raise ValueError("Установите CMU " + take)
        return dict(actor=actor, key=inventory[take], sample=sample, side=side, **options)

    if pause == 0:
        events = [e for e in events if e[1] != "pause"]
    if not events:
        raise ValueError("Добавьте действие или задайте длину паузы")

    def duration(kind):
        if kind == "pause":
            return pause
        if kind == "drop":
            # The physical flight and first bounce need 27 frames even at high tempo.
            return max(27, round(29 / tempo))
        return round((48 if kind in ("block", "dodge", "fly", "recoil", "jump") else 32) / tempo)

    weights = [duration(k) for _, k, _ in events]
    if sum(weights) > length:
        raise ValueError(f"Недостаточно времени. Нужно {sum(weights)} кадров")
    props = street()
    heights = {k: a["height_m"] for k, a in actors.items()}
    if any(not 1.3 <= h <= 2.15 for h in heights.values()):
        raise ValueError("Для двора нужны роли ростом от 1,30 до 2,15 м")
    size = min(heights.values()) / 1.69
    clearance = max(0.0, round(max(heights.values()) - min(heights.values()) - 0.08, 6))
    span = min(1.13, max(0.86, 0.94 * size + clearance))
    x = {left: -span / 2, right: span / 2}
    h = min(heights.values())
    cuts, beats, air, cues = [], [], [], []
    acting = {k: [] for k in actors}

    def feel(k, state, first, look=0):
        if acting[k]:
            acting[k][-1]["end"] = min(length, first + 11)
        acting[k].append(dict(at=first, end=length, state=state, strength=intensity, look=look))

    def sound(bus, kind, f, n, hz, gain, pan=0):
        cues.append([bus, kind, f, min(length - f + 1, n), hz, gain, pan])

    sound("wind", "air", 1, length, 70, 0.15)
    sound("music", "bow", 1, length, 110, 0.14)
    at = 1
    for i, ((actor, kind, reply), duration) in enumerate(zip(events, weights)):
        end = at + duration - 1 if i + 1 < len(events) else length
        other = right if actor == left else left
        sign = -1 if actor == left else 1
        face = heights[actor] * 0.865
        aim = [0, 0, h * 0.56]
        eye = [sign * 0.28, -4.2, 1.28]
        lens = 38
        if kind in ("block", "dodge"):
            pre = max(12, round(19 / tempo))
            hit = at + pre + 1
            block = kind == "block"
            pair = dict(
                kind=kind,
                at=hit,
                prepare=pre,
                hold=4,
                release=max(12, round(16 / tempo)),
                lead=clip(actor, "135_09", "R", 76),
                reply=clip(reply, "144_07", "L", 354) if block else clip(reply, "76_03", "L", 37),
            )
            if block:
                pair.update(
                    sound="cloth",
                    intensity=intensity,
                    spacing_mm=round(102 * size + 14 * clearance),
                    arc_mm=52,
                    point=[0, sign * 0.18 * size, round(h * 0.734, 3)],
                )
                pair["lead"].update(foot="L", step_mm=min(180, round(120 * size)))
                pair["reply"].update(foot="R", step_mm=-round(100 * size))
                sound("steps", "shoe", hit - 4, 9, 90, 0.52, sign * 0.4)
            else:
                sound("impacts", "rush", hit - 6, 13, 170, 0.62)
            beats.append(pair)
            feel(actor, "anger", at)
            feel(other, "tension", at)
            sound("heartbeat", "heart", hit - 10, 15, 67, 0.4)
            eye = [-0.56 * sign, -3.29 if len(beats) == 1 else -3.64, 0.94]
            aim[2] = h * 0.63
            lens = 32
        elif kind in ("fly", "jump", "recoil"):
            strength = {"jump": 0.48, "fly": 1.1, "recoil": 0.58}[kind]
            air.append(
                dict(
                    actor=actor,
                    kind=kind,
                    at=at,
                    end=at + duration - 1,
                    height=strength * size,
                    drift=-0.79 * size if kind != "jump" else 0,
                )
            )
            feel(actor, "pain" if kind == "recoil" else "surprise", at)
            feel(other, "surprise", at + 6, 10 * sign)
            eye = [sign * 0.66, -6.24, 0.67]
            aim[2] = (max(heights.values()) + strength * size) * 0.53
            sound("impacts", "rush", at + 4, 18, 170, 0.45)
            sound("steps", "shoe", at + round(duration * 0.8), 10, 70, 0.87)
        elif kind == "drop":
            if "Signal" in props:
                raise ValueError("Для второго падения нужен ещё один предмет")
            props["Signal"] = dict(
                asset="Lantern",
                point=[0, -0.52, 1.83],
                height=0.38,
                detached=True,
                drop=dict(at=at, floor=0, bounce=0.21, mass=0.85, sound="steel"),
            )
            eye = [0.43, -2.22, 0.19]
            aim = [0, -0.52, 0.33]
            lens = 39
            for who in actors:
                feel(who, "surprise", at + 6, 25 if who == right else -25)
        elif kind == "pause":
            sound("heartbeat", "heart", at, duration, 64, 0.28)
            if cuts:
                cuts[-1]["end"] = end
                at = end + 1
                continue
        else:
            state = "tension" if kind == "look" else kind
            feel(actor, state, at, sign * 17 if state != "calm" else sign * 7)
            if kind != "look" and i + 1 < len(events):
                # Stay on the near side of the line of action, leave space for the gaze.
                eye = [-sign * 0.63, -1.23, face + 0.09]
                aim = [x[actor] - sign * 0.11, 0, face - 0.03]
                lens = 46
            sound(
                "music",
                "felt",
                at,
                min(72, length - at + 1),
                (220, 261.63, 329.63, 293.66)[i % 4],
                0.44,
                sign * 0.3,
            )
        # Pull back when the tallest performer exceeds the calibrated framing.
        if kind != "drop":
            eye[1] *= max(1, max(heights.values()) / 1.77)
        to = [eye[0] + 0.13 * sign, eye[1] * (1.21 if i + 1 == len(events) else 0.89), eye[2] + 0.06]
        framing = "close" if lens == 46 else "medium" if kind in ("block", "dodge", "drop") else "wide"
        cuts.append(
            dict(
                type=framing,
                actor=actor,
                at=at,
                end=end,
                reason=actor + " · " + kind,
                eye=eye,
                to=to,
                aim=aim,
                lens=lens,
            )
        )
        at = end + 1
    for name in {p["asset"] for p in props.values()}:
        set_assets.source(name)
    rule = dict(
        cast={left: [x[left], 0, 0, 90], right: [x[right], 0, 0, -90]},
        beats=beats,
        acting=acting,
        cuts=cuts,
        air=air,
        axis=[left, right],
        coverage=text,
        locomotion={},
    )
    drama.validate(rule, actors, length)
    return dict(rule=rule, props=props, score=dict(frames=length, cues=cues))


def stage(plan, shot, roles=None):
    """Use the same Production direction in Studio and in the local CLI."""
    return dict(
        acting_layers=True,
        reveal_drops=True,
        voices=False,
        roles=roles or {},
        shots={shot: plan["rule"]},
        stage=dict(props=plan["props"], barriers=[]),
        score=plan["score"],
    )
