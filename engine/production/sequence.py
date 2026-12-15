"""Non-destructive, paired clip windows inside a Production shot."""
from functools import lru_cache
import math
from engine.cinema import motion_bank as bank
from engine.movement.timing import ramp
from . import interaction


def window(beat):
    at, pre, hold, post = interaction.timing(beat)
    if not all(type(v) is int for v in (at,pre,hold,post)) or not (
            6 <= pre <= 90 and 1 <= hold <= 12 and 6 <= post <= 90):
        raise ValueError("Проверьте подготовку, удержание и выход из движения")
    return at-pre, at+hold-1+post


def phase(beat, f, track):
    """Match two different source accents exactly, without wrapping either take."""
    lo, hi = window(beat)
    at, pre, hold, post = interaction.timing(beat)
    end = at + hold - 1
    if not lo <= f <= hi:
        return None
    peak = track["sample"]
    # Decelerate into the held sample. The recovery can be timed independently.
    t = min(0, f-at)/pre if f<at else max(0,f-end)/post
    span = track["before"] if t<0 else track["after"]
    position = peak + span*t*abs(t)*(2-abs(t))
    return position, ramp(f,lo,lo+pre*.55)*ramp(hi-f,0,post*.6)


def prepare(rule, cast, length):
    """Resolve and pin clip IDs on compile. Never mutate the author's direction."""
    if not rule.get("beats"):
        return rule
    beats = rule["beats"]
    if not isinstance(beats,list) or len(beats)>32:
        raise ValueError("До 32 парных движений на план")
    contacts = list(rule.get("contacts",[]))
    used = {}
    for c in contacts:
        at,pre,hold,post = interaction.timing(c)
        for actor in c["hands"]:
            used.setdefault(actor,[]).append((at-pre,at+hold-1+post))
    result = []
    for beat in beats:
        if not isinstance(beat,dict) or set(beat)-{
            "kind","at","prepare","hold","release","lead","reply","point","intensity","sound","spacing_mm","arc_mm"
        } or beat.get("kind") not in ("block","dodge","react"):
            raise ValueError("Нужен блок, уклонение или реакция")
        lo,hi = window(beat)
        if lo<1 or hi>length:
            raise ValueError("Действие выходит за границы плана")
        item = beat.copy()
        for role, expected in (("lead","strike"),("reply",beat["kind"])):
            track = item.get(role)
            if not isinstance(track,dict) or set(track)-{"actor","key","sample","side","before","after","step_mm","foot"}:
                raise ValueError("Проверьте дорожки участников")
            actor = track.get("actor")
            if not isinstance(actor,str) or actor not in cast or track.get("side") not in ("L","R"):
                raise ValueError("Выберите роли и стороны")
            if (actor in rule.get("paths",{}) or actor in rule.get("poses",{})
                    or any(actor in pair[:2] for pair in rule.get("pairs",[])+[rule.get("pair",[])])
                    or any(a.get("actor")==actor and a.get("do")!="idle" and a.get("at",1)<=hi
                           and lo<=a.get("end",length) for a in rule.get("actions",[]))
                    or any(lo<=b and hi>=a for a,b in used.get(actor,[]))):
                raise ValueError("Конфликт позы, перемещения или контактов роли "+actor)
            step = track.get("step_mm", 0)
            if type(step) is not int or abs(step)>180 or track.get("foot","L") not in ("L","R"):
                raise ValueError("Шаг от −180 до 180 мм, стопа L или R")
            if step:
                if beat["kind"] != "block" or min(beat.get("prepare",10),beat.get("release",12)) < 12:
                    raise ValueError("Для шага в блоке нужны подготовка и возврат от 12 кадров")
                layer = rule.get("performance",{}).get(actor,{})
                if any(k in layer for k in ("foot.L","foot.R","rise","tumble")):
                    raise ValueError("Шаг конфликтует с ключами опоры " + actor)
            used.setdefault(actor,[]).append((lo,hi))
            clip = bank.load(track.get("key"),expected)["clip"]
            count = len(clip["knots"])
            sample = track.get("sample")
            if type(sample)!=int or not 4<=sample<count-4:
                raise ValueError("Выберите опорный отсчёт внутри записи")
            resolved = {"before":min(sample,beat.get("prepare",10)),
                        "after":min(count-1-sample,beat.get("release",12)),**track}
            if any(type(resolved[k])!=int or not 3<=resolved[k]<=n for k,n in
                   (("before",sample),("after",count-sample-1))):
                raise ValueError("Не хватает материала для перехода")
            item[role] = resolved
        a,b = (cast[item[r]["actor"]] for r in ("lead","reply"))
        distance = math.dist(a[:2],b[:2])
        if not .65<=distance<=1.35 or abs(a[2]-b[2])>.25:
            raise ValueError("Для этой связки нужна общая опора и дистанция 0.65–1.35 м")
        advance = sum(max(0,item[r].get("step_mm",0)) for r in ("lead","reply"))
        if advance > 1000*distance-650:
            raise ValueError("Для шага оставьте между участниками минимум 650 мм")
        for p,q in ((a,b),(b,a)):
            yaw = math.radians(p[3])
            if ((q[0]-p[0])*math.sin(yaw)-(q[1]-p[1])*math.cos(yaw))/distance < .8:
                raise ValueError("Разверните роли друг к другу")
        if beat["kind"]=="block":
            hands = {item[r]["actor"]:item[r]["side"] for r in ("lead","reply")}
            c = {k:v for k,v in beat.items() if k not in ("lead","reply","kind")}
            arm = .18 if item["lead"]["side"]=="L" else -.18
            c.setdefault("point",[(a[0]+b[0])/2-arm*(b[1]-a[1])/distance,
                                  (a[1]+b[1])/2+arm*(b[0]-a[0])/distance,1.24+a[2]])
            for key, default in (("spacing_mm", 111), ("arc_mm", 65)):
                item[key] = c.setdefault(key, default)
            contacts.append(dict(c,hands=hands))
        elif any(k in beat for k in ("point","intensity","sound","spacing_mm","arc_mm")):
            raise ValueError("Цель и звук контакта доступны для блока ладоней")
        result.append(item)
    out = dict(rule,beats=result,contacts=contacts)
    interaction.validate(out,cast,length)
    return out


def foot_phase(beat, f):
    """Shift weight, swing, land before the accent, then reverse after the hold."""
    at, pre, hold, post = interaction.timing(beat)
    end = at + hold - 1
    t = min(1., (f-at+pre)/pre, (end+post-f)/post)
    swing = min(1., max(0., (t-.18)/.60))
    travel = ramp(swing, 0, 1)
    lift = math.sin(math.pi*swing)**2
    load = ramp(t, 0, .28)*(1-ramp(t, .68, 1))
    return travel, lift, load


@lru_cache(maxsize=12)
def samples(key):
    return bank.load(key)["clip"]["knots"]


def apply(rule, actor, rig, f, args):
    """Blend captured rotations before directed overrides and final support/hand IK."""
    from stride import sample, SIDES
    from skeleton import X, V, Q, rz
    for beat in rule["beats"]:
        for role in ("lead","reply"):
            clip = beat[role]
            state = phase(beat,f,clip) if clip["actor"]==actor else None
            if not state or not state[1]:
                continue
            index,w = state
            rows = samples(clip["key"])
            root,fk = sample(rows,index)
            loc,q,pivot,feet,angles,stride = args["info"]
            pitch,twist,nod,look,tilt = angles
            def limit(value, extent):
                return max(-extent,min(extent,value))
            chest = fk["chest"].to_euler()
            hip = fk["hips"].to_euler()
            pitch += w*limit(math.degrees(chest.x),32)
            twist += w*limit(math.degrees(chest.z),52)
            nod += w*limit(math.degrees(fk["head"].to_euler().x-chest.x),18)
            tilt += w*limit(math.degrees(chest.y),23)
            args["pelvis"] = (w*limit(math.degrees(hip.z),32),w*limit(math.degrees(hip.y),14))
            length = sum(rig.data.bones[name+".L"].length for name in ("thigh","shin"))
            delta = root - V(rows[clip["sample"]-clip["before"]][:3])
            # Move the pelvis within the support polygon. The planted targets stay in world space.
            shift = V([limit(v,cap) for v,cap in zip(delta,(.12,.13,.14))])*length*w
            if clip.get("step_mm"):
                from lot import M
                side = 1 if clip.get("foot",clip["side"]) == "L" else -1
                travel,lift,load = foot_phase(beat,f)
                distance = clip["step_mm"] * M / (1000*rig.scale.x)
                # Feet live in the stationary Track frame, forward along -Y.
                # Move only the unloaded ankle. The support solver handles leg length.
                feet[side].y -= distance*travel
                feet[side].z += min(.07*length, .45*abs(distance))*lift
                args["contacts"][side] = "swing" if lift > 1e-6 else "flat"
                shift.x = shift.x*(1-load) - side*.10*length*load
                shift.y = shift.y*(1-.75*w) - .42*distance*travel*(1-load)
                shift.z -= .025*length*load
            pivot += shift
            loc += q @ shift * rig.scale.x
            for d, suffix in SIDES:
                if "spacing_mm" in beat and suffix == "." + clip["side"]:
                    continue  # Contact IK owns this arm. Retain the captured counter-swing.
                dst = args["arms"][d]
                for i,bone in enumerate(("upper_arm","forearm")):
                    goal = rz(-twist*.58) @ (fk[bone+suffix] @ (d*X))
                    dst[i] = Q().slerp(dst[i].rotation_difference(goal),w) @ dst[i]
            args["info"] = loc,q,pivot,feet,(pitch,twist,nod,look,tilt),stride
            return
