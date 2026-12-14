"""A small, local vocabulary of review notes. Produces a draft, never schedules work."""
from copy import deepcopy
from math import cos, radians, sin
import re

from . import adapter

TRAVEL = ("walk", "brisk", "run", "sprint", "turn")


def propose(raw, scene, actor, frame, text):
    adapter.validate(raw)
    if raw["version"] != 2 or not 1 <= scene <= len(raw["scenes"]):
        raise ValueError("Выберите сцену Story V2")
    draft = deepcopy(raw)
    sc = draft["scenes"][scene-1]
    if actor not in sc["cast"] or not 1 <= frame <= sc["length"]:
        raise ValueError("Проверьте роль и локальный кадр")
    note = " ".join(text.lower().replace("ё","е").split()).rstrip(".!")
    actions = sc.get("actions", [])
    own = [a for a in actions if a["actor"] == actor]
    now = [a for a in own if a["at"] <= frame <= a["end"]]
    changes = []

    def choose(kinds):
        items = [a for a in now if a["do"] in kinds]
        if len(items) != 1:
            raise ValueError("Поставьте курсор на одно подходящее действие выбранного героя")
        return items[0]

    def emotion(kind, at, end):
        items = sc.setdefault("emotions", [])
        if any(e["actor"] == actor and e["at"] <= end and at <= e["end"] for e in items):
            raise ValueError("У роли уже есть эмоция в этом интервале")
        items.append(dict(actor=actor, name=kind, at=at, end=end, blend=4, strength=.85))
        changes.append(f"{actor} · {kind} · {at}–{end} · плавность 4 к")

    tempo = re.fullmatch(r"(?:сделай (?:движения |движение |шаг |бег )?)?(быстрее|медленнее)(?: на (\d{1,2})%)?", note)
    if note in ("подбери движения", "подбери циклы"):
        from engine.cinema.matching import suggest
        role = draft["characters"][actor]
        profile = {**adapter.engine.C["characters"][role["preset"]], **role}
        decisions = suggest(sc, actor, profile, draft.get("fps",30))
        sc.setdefault("locomotion", {})
        for d in decisions:
            action = actions[d["index"]]
            action["capture"] = d["key"]
            ratio = d["speed"]/d["nominal"]
            warning = " · проверьте темп и длину шага" if not .72 <= ratio <= 1.35 else ""
            changes.append(f'{actor} · {action["at"]}–{action["end"]} к · {d["name"]} · '
                           f'скорость пути к записи {ratio:.2f}×{warning}')
    elif tempo:
        move = choose(TRAVEL)
        pct = int(tempo[2] or 20)
        if not 1 <= pct <= 50:
            raise ValueError("Укажите изменение скорости в пределах 1–50%")
        rate = 1 + (.01 if tempo[1] == "быстрее" else -.01)*pct
        stop = move["at"] + max(1, round((move["end"]-move["at"])/rate))
        if stop > sc["length"] or stop == move["end"]:
            raise ValueError("Изменение не помещается в сцену или меньше кадра")
        if any(other["do"] in TRAVEL and move["end"] < other["at"] <= stop for other in own):
            raise ValueError("Новая длительность перекрывает следующее движение")
        changes.append(f'{actor} · {move["do"]} · конец {move["end"]} → {stop} к, старт и цель сохранены')
        move["end"] = stop
    elif note in ("добавь эмоциональную реакцию", "добавь удивление", "добавь испуг", "добавь страх"):
        if sc["length"] - frame < 8:
            raise ValueError("Оставьте хотя бы 9 кадров для реакции")
        emotion("fear" if note.endswith(("испуг","страх")) else "surprise", frame, min(frame+23, sc["length"]))
    elif note in ("персонаж не должен скользить по земле", "зафиксируй стопы"):
        choose(TRAVEL)
        settings = sc.setdefault("locomotion", {})
        if "locomotion" in raw["scenes"][scene-1] and settings.get("through") is False:
            raise ValueError("Остановка уже включена. Проверьте опоры в Blender")
        settings["through"] = False
        changes.append("Вся сцена · IK и фазы опоры включены, на границе сцены остановка. Проверьте стык.")
    elif note in ("удар выглядит слишком слабым", "усиль реакцию"):
        action = choose(("punch",))
        who = action["target"]
        at = action["at"] + round(.52*(action["end"]-action["at"]))
        end = min(sc["length"], at+13)
        if end-at < 6:
            raise ValueError("Нужно место для реакции второго актёра")
        hits = [a for a in actions if a["actor"] == who and a["do"] == "hit"
                and a["at"] <= end and at <= a["end"]]
        if hits:
            if len(hits) != 1 or hits[0].get("strength",1) >= 1:
                raise ValueError("Проверьте существующую реакцию вручную")
            hits[0]["strength"] = 1
            changes.append(f"{who} · усилена существующая реакция до 1")
        else:
            actions.append(dict(actor=who, do="hit", at=at, end=end, strength=.9, blend=2))
            changes.append(f"{who} · реакция hit {at}–{end} к, сила 0,9")
    elif note in ("обернись, испугайся и беги", "резко оборачивается, замечает опасность и бежит"):
        if frame+89 > sc["length"] or any(a["do"] in TRAVEL and a["end"] >= frame for a in own):
            raise ValueError("Нужны 90 свободных кадров и свободный путь до конца сцены")
        x, y, yaw = sc["cast"][actor]
        for a in own:
            if a["do"] == "turn":
                yaw += a["angle"]
            elif a["do"] in TRAVEL:
                x,y = a["to"]
        target = [round(x+7*sin(radians(yaw+180)),3), round(y-7*cos(radians(yaw+180)),3)]
        sc.setdefault("locomotion", {})
        sc.setdefault("actions", []).extend([
            dict(actor=actor, do="turn", at=frame, end=frame+23, angle=180),
            dict(actor=actor, do="look", at=frame, end=frame+18, angle=32, blend=5),
            dict(actor=actor, do="run", at=frame+40, end=frame+89, to=target),
        ])
        changes.append(f"{actor} · взгляд и разворот на 180° · {frame}–{frame+23} к")
        emotion("fear", frame+18, frame+64)
        changes.append(f"Бег {frame+40}–{frame+89} к до {target}. Проверьте свободный путь на схеме.")
    else:
        raise ValueError("Не удалось распознать правку. Выберите пример и уточните кадр")
    adapter.validate(draft)
    return dict(story=draft, changes=changes)
