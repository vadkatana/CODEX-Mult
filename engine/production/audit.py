"""Local-only authoring audit and an edit decision table with exact cut boundaries."""

import csv, io
from .pack import api, FPS, check


def timecode(f, rate):
    sec, frame = divmod(f, rate)
    return f"{sec // 3600:02}:{sec // 60 % 60:02}:{sec % 60:02}:{frame:02}"


def table(p):
    rows = p["shots"]
    src = p["source"]
    rate = src["fps"]
    check(len(rows) == len(src["shots"]) == len(p["story"]["scenes"]), "Shot count")
    output = io.StringIO()
    t = csv.writer(output, delimiter=";")
    t.writerow(
        [
            "Shot",
            "Source FPS",
            "In (0)",
            "Out exclusive",
            "Delivery FPS",
            "In (0)",
            "Out exclusive",
            "Blender first",
            "Blender last",
            "Frames",
            "In TC",
            "Out TC exclusive",
            "Duration s",
        ]
    )
    last = 0
    for old, row, sc in zip(src["shots"], rows, p["story"]["scenes"]):
        a, b = row["first"] - 1, row["last"]
        check(last == a and b - a == sc["length"] == row["frames"], "Cut continuity")
        check(all(row[k] == v for k, v in old.items()), "Source changed")
        check(
            a * rate == old["frame_start"] * FPS and b * rate == old["frame_end_exclusive"] * FPS,
            "Frame conversion",
        )
        for i, words in enumerate(old["dialogue_ru"]):
            entries = [
                x for x in sc["dialogue"] + sc["audio"] if x.get("id") == row["id"].lower() + "_" + str(i)
            ]
            check(
                len(entries) == 1 and entries[0]["text"] == words.partition(":")[2].strip(),
                "Dialogue changed",
            )
        t.writerow(
            [
                row["id"],
                rate,
                old["frame_start"],
                old["frame_end_exclusive"],
                FPS,
                a,
                b,
                a + 1,
                b,
                b - a,
                timecode(a, FPS),
                timecode(b, FPS),
                (b - a) / FPS,
            ]
        )
        last = b
    check(last == api.validate(p["story"]), "Story duration")
    return output.getvalue()


def audit(job, p):
    (job / "edit.csv").write_text(table(p), encoding="utf-8-sig", newline="")
    title = p["story"]["title"]
    text = [
        f"# {title}",
        "",
        "Локальная карта постановки",
        "",
        "В edit.csv номера входа начинаются с нуля, выход не входит в интервал. В Blender нумерация с единицы, оба конца включены.",
        "Входной сценарий хранится в pack.json (source). Время отдельных реплик внутри плана задаёт постановочная карта.",
        "Статус PROXY означает предварительную постановку, требующую просмотра.",
        "",
        "## Состав",
        "",
    ]
    for k, item in p["actors"].items():
        text.append(
            f"- {p['identities'][k]} · {item['height_m']} м · {p['direction'].get('roles', {}).get(k, {}).get('costume', 'base')} · {item['reference']}"
        )
    for row, sc in zip(p["shots"], p["story"]["scenes"]):
        r = row["staging"]
        text += [
            "",
            f"## {row['id']}  ·  {row['first']}–{row['last']}  ·  {row['zone']}  ·  {row['status']}",
            "",
            row["action_ru"],
            "",
            row["camera_ru"],
            "",
            row["audio_ru"],
            "",
            *row["dialogue_ru"],
            "",
            f"**Постановка**  {row['coverage']}",
            "",
        ]
        motion = [x["do"] for x in sc["actions"]]
        if motion:
            text += ["- Действия Director — " + ", ".join(motion)]
        if sc.get("dialogue"):
            text += ["- Речь и виземы Director"]
        if r.get("gait"):
            text += ["- Походка из библиотеки захвата движения"]
        if r.get("poses"):
            text += [
                "- Постановочные позы — " + ", ".join(a + " / " + pose for a, pose in r["poses"].items())
            ]
        if r.get("pair"):
            text += ["- Парное движение IK, контакт требует проверки"]
        if r.get("paths"):
            text += ["- Траектории — " + ", ".join(r["paths"])]
        if r.get("shadow"):
            text += ["- Проекция теней Eevee"]
        for e in r.get("events", []):
            text += [f"- {e['object']} → {e['state']} на кадре {row['first'] + e['at'] - 1}"]
        if row["end_state"]:
            text += [
                "- Состояния на выходе — "
                + ", ".join(obj + " / " + state for obj, state in row["end_state"].items())
            ]
        if r.get("audio"):
            text += ["- Звуковые метки — " + ", ".join(x["type"] for x in r["audio"])]
    (job / "audit.md").write_text("\n".join(text) + "\n", encoding="utf8")
