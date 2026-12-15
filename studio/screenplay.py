"""Constrained screenplay proposals. Parsing providers supply intents, never raw Story commands."""
from copy import deepcopy
from dataclasses import dataclass
import math
import re
from typing import Protocol
from engine.cinema import matching, motion_bank as bank
from . import adapter

PLACES = {"в лесу":"forest_path","на тропе":"forest_path","у дороги":"traffic","на складе":"warehouse", "в переулке":"night_street","ночной переулок":"night_street",
          "на улице":"day_street","в офисе":"office","в гостиной":"living_room"}
WORDS = {
    "walk":r"идет|пошел|пошла|шагает", "brisk":r"быстро идет|ускоряет шаг",
    "run":r"бежит|побежал[аи]?|срывается на бег", "sprint":r"мчится|бежит изо всех сил",
    "wave":r"машет(?: рукой)?|приветствует", "fear":r"пугается|испугал(?:ся|ась)|вздрагивает",
    "laugh":r"смеется", "sad":r"грустит", "look":r"замечает|смотрит на|видит",
    "turn":r"оборачивается|разворачивается", "pause":r"пауза|замирает|ждет",
}
TAKES = {"wave":("113_27",None),"fear":("79_73","fear"),"laugh":("79_70","smile"),
         "sad":("79_71","sad")}
ALIASES = {"max":("макс","макса"),"nika":("ника","нику"),"adam":("адам","адама"),
           "echo":("эхо",),"absolute":("абсолют","абсолюта")}


@dataclass(frozen=True)
class Intent:
    actor: str
    kind: str
    detail: str = ""


class Reader(Protocol):
    def parse(self,text: str,cast: tuple[str,...],lead: str) -> list[Intent]: ...


class Russian:
    words = WORDS
    def parse(self,text,cast,lead):
        aliases = {token:k for k in cast for token in (*ALIASES.get(k,()),k.lower())}
        aliases["герой"] = lead
        aliases["персонаж"] = lead
        result = []
        actor = lead
        parts = re.split(r"[.!?,;\n]+|\s+(?:и|затем|потом)\s+",text.casefold().replace("ё","е"))
        for part in parts:
            phrase = re.sub(r"^(?:(?:и|затем|потом)\s+)+",""," ".join(part.split()))
            if not phrase:
                continue
            for place,key in PLACES.items():
                if phrase==place or phrase.startswith(place+" "):
                    result.append(Intent(actor,"place",key))
                    phrase = phrase[len(place):].strip()
                    break
            if not phrase:
                continue
            who,_,rest = phrase.partition(" ")
            if who in aliases:
                actor,phrase = aliases[who],rest
            for kind,words in self.words.items():
                match = re.fullmatch("(?:"+words+r")(?: (.+))?",phrase)
                if match:
                    detail = match[1] or ""
                    if kind=="look":
                        detail = aliases.get(detail,"")
                        if not detail:
                            raise ValueError("Укажите вторую роль для взгляда · "+part)
                    result.append(Intent(actor,kind,detail))
                    break
            else:
                raise ValueError("Нет постановки для «"+part.strip()+"». Уточните роль или действие")
        return result


def route(location,positions,actor,yaw,speed):
    """Truncate an open-ended move at a stage edge. Test nearby headings for clearance."""
    x,y,_ = positions[actor]
    set_data = adapter.engine.C["locations"].get(location,{})
    bounds = {"industrial":(9,6),"room":(7,6)}.get(set_data.get("kit"),(16,7))
    obstacles = [(a,b,1.55) for k,(a,b,_) in positions.items() if k!=actor]
    radii = {"barrel":1.5,"crates":2.4,"table":2.5,"desk":2.5,"sofa":3.1,"stairs":2.1,"chair":1.6}
    obstacles.extend((a,b,radii[k]) for k,a,b,_ in set_data.get("props",[]) if k in radii)
    candidates = []
    for offset in (0,-14,14,-28,28):
        dx,dy = math.sin(math.radians(yaw+offset)),-math.cos(math.radians(yaw+offset))
        for i in range(1,91):
            seconds = i*.02
            u,v = x+speed*seconds*dx, y+speed*seconds*dy
            if (abs(u)>bounds[0] or abs(v)>bounds[1] or
                    any(math.hypot(u-a,v-b)<r for a,b,r in obstacles)):
                break
            if seconds>=.65:
                candidates.append((seconds-.01*abs(offset),[round(u,3),round(v,3)],seconds,yaw+offset))
    if not candidates:
        raise ValueError("Нет свободной траектории для "+actor+". Измените старт или направление")
    return max(candidates,key=lambda v:v[0])[1:]


def propose(raw, scene, actor, text, reader: Reader | None=None):
    base,_ = adapter.validate(raw)
    if base["version"]!=2 or not 1<=scene<=len(base["scenes"]):
        raise ValueError("Выберите сцену Story V2")
    ref = base["scenes"][scene-1]
    if actor not in ref["cast"]:
        raise ValueError("Выберите исполнителя")
    fps = base["fps"]
    moves = (reader or Russian()).parse(text,tuple(ref["cast"]),actor)
    if not 1<=len(moves)<=48:
        raise ValueError("Нужно от 1 до 48 событий")
    sc = dict(cast=deepcopy(ref["cast"]),location=ref["location"],auto=False,
              actions=[],emotions=[],cameras=[],audio=[dict(type="ambience",at=1)],locomotion={})
    pos = deepcopy(sc["cast"])
    at = 1
    changes = []
    takes = {r["metadata"]["take"]:r for r in bank.inventory()["items"] if "take" in r["metadata"]}
    gait_roles = set()
    place = None
    for move in moves:
        who,kind,detail = move.actor,move.kind,move.detail
        if who not in pos or kind not in (*WORDS,"place"):
            raise ValueError("Неизвестная роль или действие")
        if kind=="place":
            if at!=1 or detail not in PLACES.values():
                raise ValueError("Одна локация в начале сцены")
            place = detail
            sc["location"] = "day_street" if place=="traffic" else place
            continue
        x,y,yaw = pos[who]
        cut = at
        seconds = 1.
        opts = {}
        sound = emotion = None
        note = action = kind
        camera = "medium"
        if kind in bank.GAITS:
            if detail not in ("","вперед","влево","вправо","назад"):
                raise ValueError("Не определена траектория · "+detail)
            yaw = {"влево":-90,"вправо":90,"назад":yaw+180}.get(detail,yaw)
            speed = {"walk":4.1,"brisk":5.5,"run":8.4,"sprint":11.2}[kind]
            to,seconds,yaw = route(sc["location"],pos,who,yaw,speed)
            # Short indoor routes need room in time for acceleration and settling.
            seconds += .24*max(0,min(1,(1.6-seconds)/.6))
            delta = round((yaw-pos[who][2]+180)%360-180,3)
            if abs(delta)>.5:
                # Director holds the rig yaw along a straight stride. Turn before translating.
                stop = at+max(6,round(fps*(.18+abs(delta)/238)))-1
                sc["actions"].append(dict(actor=who,do="turn",at=at,end=stop,angle=delta))
                changes.append(f"{at}–{stop} · {who} · поворот Director на {delta}° перед перемещением")
                at = stop+1
            opts.update(to=to)
            pos[who] = [*to,yaw]
            note += " → "+str(to)
            gait_roles.add(who)
            sound,camera = "steps","track"
        elif kind=="look":
            if detail not in pos or detail==who:
                raise ValueError("Для взгляда нужна другая роль")
            u,v,_ = pos[detail]
            delta = (math.degrees(math.atan2(u-x,y-v))-yaw+180)%360-180
            if abs(delta)>100:
                raise ValueError("Сначала разверните "+who+" к "+detail)
            opts.update(angle=round(delta,2))
            note = "взгляд → "+detail
            camera = "mcu"
        elif detail:
            raise ValueError("Не удалось поставить уточнение · "+detail)
        elif kind in TAKES:
            take,emotion = TAKES[kind]
            if take not in takes or takes[take]["metadata"]["category"] not in bank.UPPER:
                raise ValueError("Нет совместимого клипа CMU "+take)
            item = takes[take]
            seconds = item["seconds"]
            opts.update(capture=item["key"])
            note = item["metadata"]["name"]
            camera = "push" if emotion else "medium"
            if kind=="wave":
                opts["palm"] = .9
            action = "idle"
        elif kind=="turn":
            seconds = .84
            opts.update(angle=180)
            pos[who][2] += 180
            note = "разворот · штатный поворот Director, без записи"
            sound,camera = "swish","full"
        elif kind=="pause":
            action,note = "idle","пауза · дыхание Director"
        end = at + max(3,round(seconds*fps))-1
        sc["actions"].append(dict(actor=who,do=action,at=at,end=end,blend=4,**opts))
        if emotion:
            sc["emotions"].append(dict(actor=who,name=emotion,at=at,end=end,blend=6,strength=.86))
        if sound:
            sc["audio"].append(dict(type=sound,at=at,end=end))
        if not sc["cameras"] or (cut-sc["cameras"][-1]["at"]>=.8*fps and
                (who!=sc["cameras"][-1]["actor"] or camera!=sc["cameras"][-1]["type"])):
            side = 1 if opts.get("angle",0)>0 else -1
            close = camera in ("push","mcu")
            sc["cameras"].append(dict(type=camera,actor=who,at=cut,lens=58 if close else 36,
                focus=who,place=[.5-side*.08 if kind=="look" else
                    (.59 if to[0]<x else .41) if camera=="track" else .5,.5],aperture=1.6 if close else 4))
        changes.append(f"{at}–{end} · {who} · {note}")
        at=end+1
    if not sc["actions"]:
        raise ValueError("Укажите действие")
    sc["length"] = at-1
    if place:
        sc["lighting"] = dict(scheme={"night_street":"night","day_street":"day","office":"cool",
                             "living_room":"sunset","warehouse":"dramatic","forest_path":"sunset","traffic":"day"}[place])
        if place=="traffic":
            if any(y>2.6 for _,y,_ in [*sc["cast"].values(),*pos.values()]) or any(
                    a.get("to",[0,0])[1]>2.6 for a in sc["actions"]):
                raise ValueError("Перенесите участников с полосы движения машины")
            frames = min(sc["length"],fps*3)
            reach = 9*frames/fps
            sc["vehicles"] = [{"type":"car","at":1,"end":frames,
                               "from":[-reach,4.95,0],"to":[reach,4.95,0]}]
        if place=="night_street":
            sc["props"] = [["wires",0,3,0]]
    for who in sorted(gait_roles):
        role = base["characters"][who]
        profile = {**adapter.engine.C["characters"][role["preset"]],**role}
        for d in matching.suggest(sc,who,profile,fps):
            a = sc["actions"][d["index"]]
            a["capture"] = d["key"]
            changes.append(f'{who} · {a["at"]} · {d["name"]} · темп {d["speed"]/d["nominal"]:.2f}×')
    draft = deepcopy(raw)
    draft["scenes"].append(sc)
    draft["duration"] = sum(s["length"] for s in draft["scenes"])/fps
    adapter.validate(draft)
    changes.insert(0,f'Новая сцена · {sc["location"]} · {sc["length"]} к · планов {len(sc["cameras"])}')
    return dict(story=draft,changes=changes)
