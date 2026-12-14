"""Small-bank phase-aware retrieval. Only run when the author requests a proposal."""
from math import dist, log
from . import motion_bank as bank

# Feet, hands and head, in normalized rig units from the measured capture.
POINTS = ("foot.L", "foot.R", "hand.L", "hand.R", "head")


def signature(record):
    points = record["preview"]
    n = len(points)
    dt = record["clip"]["seconds"]/n
    result = []
    for i in (0, n//2):
        for name in POINTS:
            j = 3*record["bones"].index(name)
            xyz = points[i][j:j+3]
            v = [(points[i+1][j+k]-points[i-1][j+k])/(2*dt) for k in range(3)]
            result.extend(xyz + [.08*x for x in v])
    return result


def choose(chain, choices):
    """Minimum total speed error and mismatch at both foot exchanges. Lexical tie break."""
    previous = {}
    back = []
    for event, speed in chain:
        cost, parent = {}, {}
        locked = event.get("capture")
        allowed = [locked] if locked else sorted(choices[event["do"]])
        if locked and locked not in choices[event["do"]]:
            raise ValueError("Назначенный цикл недоступен")
        for key in allowed:
            natural, pose = choices[event["do"]][key]
            error = log(speed/natural)**2
            jump, pred = min(((value + .002*dist(pose, old)**2, k)
                              for k,(value,old) in previous.items()), default=(0.,None))
            cost[key] = (error+jump, pose)
            parent[key] = pred
        if not cost:
            raise ValueError("Нет местных записей для " + event["do"])
        previous = cost
        back.append(parent)
    best = min(previous, key=lambda k:(previous[k][0],k))
    selected = []
    for parent in reversed(back):
        selected.append(best)
        best = parent[best]
    return selected[::-1]


def suggest(sc, actor, profile, fps):
    """Return indices in the original action list. No scene changes or downloads."""
    positions = sc["cast"][actor][:2]
    leg = 2.184 * profile.get("legs", 1) * profile.get("height", 1)
    chains = []
    for index, event in enumerate(sc.get("actions", [])):
        if event["actor"] != actor or event["do"] not in bank.GAITS:
            continue
        length = dist(positions, event["to"])
        positions = event["to"]
        if length < .001:
            continue
        if not chains or event["at"] != chains[-1][-1][0]["end"]+1:
            chains.append([])
        dt = event["end"]-event["at"]+(1 if chains[-1] else 0)
        chains[-1].append((event, length*fps/(dt*leg), index))
    if not chains:
        raise ValueError("У выбранной роли нет перемещений")
    choices = {k:{} for k in bank.GAITS}
    names = {}
    for item in bank.inventory()["items"]:
        kind = item["metadata"]["category"]
        if kind in choices:
            key = item["key"]
            record = bank.load(key, kind)
            choices[kind][key] = item["stride"]/item["seconds"], signature(record)
            names[key] = item["metadata"]["name"]
    results = []
    for group in chains:
        keys = choose([(e,s) for e,s,_ in group], choices)
        for (event,speed,index),key in zip(group, keys):
            if "capture" not in event:
                nominal = choices[event["do"]][key][0]
                results.append(dict(index=index, key=key, name=names[key], speed=speed, nominal=nominal))
    if not results:
        raise ValueError("Все циклы уже назначены. Снимите назначение в инспекторе")
    return results
