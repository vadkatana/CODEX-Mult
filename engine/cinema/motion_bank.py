"""Private, content-addressed motion records shared by Studio, Director and Blender."""
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile


ROOT = Path(__file__).resolve().parents[2]
BANK = ROOT / "projects/.production/motions"
PARENTS = json.loads((ROOT / "catalog/strides.json").read_text(encoding="utf-8"))["parents"]
GAITS = ("walk", "brisk", "run", "sprint")
UPPER = ("gesture", "emotion", "daily", "talk", "point")
OVERLAYS = ("idle", "fear", "talk", "surprise", "anger", "point")
CATEGORIES = GAITS + ("idle", "accelerate", "brake", "turn", "jump", "land", "fall",
                      "stance", "strike", "dodge", "block", "react", "gesture", "emotion",
                      "interact", "daily", "rise", "sit", "stand", "talk", "point", "reach",
                      "walk_style", "run_style", "roll")
LIMIT = 8 * 1024**2
CMU = "https://github.com/una-dinosauria/cmu-mocap/blob/09a07f54f3bbb58797325f009282d0b2048a2871/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_manifest(m):
    if not isinstance(m, dict) or m.get("category") not in CATEGORIES:
        raise ValueError("Неизвестный тип движения")
    for key in ("name", "source", "rights", "license", "sha256"):
        if not isinstance(m.get(key), str) or not 1 <= len(m[key].strip()) <= 500:
            raise ValueError("Заполните " + key)
    if not re.fullmatch("[0-9a-f]{64}", m["sha256"]):
        raise ValueError("Нужен SHA-256 исходника")
    if m["license"] not in ("CC0-1.0", "original", "CMU-BVH-2010") or m.get("commercial") is not True:
        raise ValueError("Нет подтверждения прав для коммерческого проекта")
    if m["license"] == "CMU-BVH-2010" and m["rights"] != CMU + "READMEFIRST.txt":
        raise ValueError("Проверьте редакцию CMU")
    for k in ("start", "end", "fps", "reference"):
        if type(m.get(k)) is not int or m[k] < 0:
            raise ValueError("Ожидается номер кадра или частота " + k)
    if not 1 <= m["fps"] <= 240 or not 0 < m["end"]-m["start"] <= m["fps"] * 30:
        raise ValueError("Укажите фрагмент до 30 секунд")
    if m["category"] in GAITS:
        if (type(m.get("middle")) is not int or not m["start"] < m["middle"] < m["end"]
                or m.get("lead") not in ("L", "R")):
            raise ValueError("Укажите три опоры цикла и первую стопу")
    for c in m.get("contacts", []):
        if (c.get("joint") not in PARENTS or type(c.get("frame")) is not int
                or not m["start"] <= c["frame"] <= m["end"]):
            raise ValueError("Проверьте кадр и кость контакта")


def check(record):
    if record.get("schema") != 1 or record.get("bones") != list(PARENTS):
        raise ValueError("Несовместимый скелет")
    m, clip = record["metadata"], record["clip"]
    validate_manifest(m)
    if (not .001 < clip["seconds"] <= 30.01 or not 0 <= clip["stride"] <= 500
            or (m["category"] in GAITS and clip["stride"] < .01)):
        raise ValueError("Некорректное перемещение корня")
    rows = clip["knots"]
    if m["category"] in GAITS and (len(rows) < 4 or len(rows) % 2):
        raise ValueError("Слишком короткий цикл")
    if not 2 <= len(rows) <= 901 or len(rows) != len(record["preview"]):
        raise ValueError("Неверная длина записи")
    for row, points in zip(rows, record["preview"]):
        if (len(row) != 3+4*len(PARENTS) or len(points) != 3*len(PARENTS)
                or not all(math.isfinite(x) and abs(x) < 1000 for x in row+points)
                or any(abs(sum(x*x for x in row[k:k+4])-1) > .005 for k in range(3, len(row), 4))):
            raise ValueError("Некорректная поза")


def location(key):
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("Недопустимый ID движения")
    path = BANK / (key + ".json")
    if path.resolve() != path:
        raise ValueError("Ссылка за пределы библиотеки")
    return path


def load(key, gait=None):
    path = location(key)
    try:
        with path.open("rb") as f:
            data = f.read(LIMIT+1)
        if len(data) > LIMIT or digest(data) != key:
            raise ValueError("Повреждён клип " + key[:10])
        record = json.loads(data)
        check(record)
        if gait is not None and record["metadata"]["category"] != gait:
            raise ValueError("Неверная категория для " + gait)
        return record
    except (OSError, KeyError, TypeError, AttributeError) as e:
        raise ValueError("Не удалось прочитать клип " + key[:10]) from e


def save(record):
    check(record)
    raw = json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False,
                     separators=(",", ":")).encode("utf-8")
    if len(raw) > LIMIT:
        raise ValueError("Сократите длительность клипа")
    key = digest(raw)
    path = location(key)
    BANK.mkdir(parents=True, exist_ok=True)
    if path.exists():
        load(key)
        return key
    with tempfile.NamedTemporaryFile(dir=BANK, delete=False) as f:
        f.write(raw)
    Path(f.name).replace(path)
    return key


@lru_cache(maxsize=2048)
def _summary(path, size, written, changed):
    # Cache only the summary, never keep hundreds of normalized tracks in RAM.
    r = load(path.stem)
    return dict(key=path.stem, metadata=r["metadata"], quality=r.get("quality"),
                seconds=r["clip"]["seconds"], stride=r["clip"]["stride"])


def inventory():
    items, errors = [], []
    for path in sorted(BANK.glob("*.json")):
        try:
            location(path.stem)
            stat = path.stat()
            items.append(_summary(path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
        except (ValueError, OSError) as exc:
            errors.append(str(exc))
    return dict(items=items, errors=errors, categories=CATEGORIES,
                gaits=GAITS, upper=UPPER, overlays=OVERLAYS)
