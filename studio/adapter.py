"""The HTTP layer and the background worker share this boundary with Director."""

import hashlib
import json
import re
import subprocess
import tempfile
import wave
from copy import deepcopy
from pathlib import Path

import director as engine

ROOT = engine.ROOT
PROJECTS = ROOT / "projects"
AUDIO = ROOT / "assets/audio"
DEMO = ("tram_v2", "tram_41", "relay", "animation_lab", "tram")
GROUPS = ("actions", "emotions", "cameras", "dialogue", "audio", "effects", "vehicles")
KINDS = ("preview", "board", "build", "render", "audio", "scene")
MEDIA = re.compile(r"(?:film\.mp4|mix\.wav|voice_\d{3,5}\.wav|(?:frames|previews)/\d{6}\.png)\Z")


def inside(base: Path, relative: str):
    """No client-selected roots. Also check existing parent links before creation."""
    if (
        not relative
        or relative.startswith(("/", "\\"))
        or any(
            p in ("", ".", "..") or ":" in p or "\\" in p or p.endswith((" ", "."))
            for p in relative.split("/")
        )
    ):
        raise ValueError("Недопустимый путь")
    path = base / relative
    if path.resolve() != path or not path.is_relative_to(ROOT):
        raise ValueError("Файл за пределами проекта")
    return path


def audio_file(name):
    if not isinstance(name, str) or not name.startswith("assets/audio/"):
        raise ValueError("Выберите звук в assets/audio")
    path = inside(AUDIO, name.removeprefix("assets/audio/"))
    if path.suffix.lower() not in (".wav", ".mp3") or not path.is_file():
        raise ValueError("Нет такого WAV или MP3")
    return path


def import_audio(data):
    # Decode just the requested audio format. Never retain the uploaded container,
    # client filename, attachments, executable bytes or metadata.
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        fmt = "wav"
    elif data[:3] == b"ID3" or (len(data) > 2 and data[0] == 255 and data[1] & 224 == 224):
        fmt = "mp3"
    else:
        raise ValueError("Нужен звук WAV или MP3")
    folder = inside(AUDIO, "studio")
    folder.mkdir(exist_ok=True)
    name = hashlib.sha256(data).hexdigest() + ".wav"
    dst = inside(folder, name)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        src = Path(temp) / ("sound." + fmt)
        src.write_bytes(data)
        out = Path(temp) / "converted.wav"
        try:
            subprocess.run(
                [
                    engine.FF,
                    "-nostdin",
                    "-v",
                    "error",
                    "-xerror",
                    "-protocol_whitelist",
                    "file",
                    "-f",
                    fmt,
                    "-i",
                    src,
                    "-map",
                    "0:a:0",
                    "-map_metadata",
                    "-1",
                    "-t",
                    "601",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s16le",
                    out,
                ],
                timeout=40,
                check=True,
                capture_output=True,
            )
            with wave.open(str(out)) as f:
                if not 0 < f.getnframes() <= 600 * f.getframerate():
                    raise ValueError("Допустим звук до 10 минут")
        except (wave.Error, EOFError, subprocess.SubprocessError) as e:
            raise ValueError("Не удалось декодировать WAV или MP3") from e
        if not dst.exists():
            out.replace(dst)
    return dst.relative_to(ROOT).as_posix()


def demo(name):
    if name not in DEMO:
        raise ValueError("Неизвестный образец")
    return engine.read(inside(ROOT, f"stories/{name}.json"))


def catalog():
    from engine.production.set_assets import ASSETS, STORE
    installed = [key for key,(_,sha) in ASSETS.items() if (STORE/(sha+".glb")).is_file()]
    samples = engine.read(ROOT / "catalog/voice_lab.json")["voices"]
    return dict(
        studio=engine.C,
        cinema=dict(engine.contract.C, props=[k for k in engine.contract.C["props"]
                    if k not in ASSETS or k in installed]),
        voices=list(engine.contract.S["speakers"]),
        samples={
            v["voice"]: f"assets/audio/voice_lab/{k}.wav"
            for k, v in samples.items()
            if (AUDIO / f"voice_lab/{k}.wav").is_file()
        },
        tools={
            k: p.is_file()
            for k, p in dict(
                blender=engine.BLENDER,
                ffmpeg=engine.FF,
                ffprobe=engine.PROBE,
                silero=engine.VOICE,
                model=ROOT / "tools/voice/v5_cis_base_nostress.jit",
                rhubarb=ROOT / "tools/rhubarb/rhubarb.exe",
            ).items()
        },
    )


def envelope(raw):
    """Drafts retain all extensions. Check structure and files before calling Director."""
    if not isinstance(raw, dict) or raw.get("version") not in (1, 2):
        raise ValueError("Нужна история Story V1 или V2")
    if not isinstance(raw.get("characters"), dict) or not isinstance(raw.get("scenes"), list):
        raise ValueError("Нужны characters и scenes")
    if not isinstance(raw.get("title"), str) or not raw["title"].strip():
        raise ValueError("Введите название")
    if (
        len(raw["title"]) > 200
        or len(raw["scenes"]) > 1000
        or len(json.dumps(raw, allow_nan=False)) > 4_000_000
    ):
        raise ValueError("Слишком большая история")
    engine.slug(raw.get("id"), "id")
    engine.num(raw.get("fps", 30), "fps", 1, 60, True)
    engine.num(raw.get("duration"), "duration", 0.1, 600)
    if "resolution" in raw:
        engine.vec(raw["resolution"], 2, "resolution")
    if not raw["scenes"] or not 1 <= len(raw["characters"]) <= 12:
        raise ValueError("Нужны хотя бы одна сцена и 1–12 ролей")
    for actor, profile in raw["characters"].items():
        if not isinstance(profile, dict):
            raise ValueError("У роли должен быть preset")
        engine.slug(actor, "characters")
        engine.member(profile.get("preset"), engine.C["characters"], actor)
        for name in (
            "voice",
            "skin",
            "shirt",
            "pants",
            "shoes",
            "accent",
            "accessory",
            "clothes",
            "expression",
        ):
            if name in profile and not isinstance(profile[name], str):
                raise ValueError(f"{actor}.{name}: нужна строка")
    for i, sc in enumerate(raw["scenes"]):
        where = f"scenes[{i}]"
        if not isinstance(sc, dict) or not isinstance(sc.get("cast"), dict) or not sc["cast"]:
            raise ValueError(f"{where}.cast: добавьте персонажа")
        engine.num(sc.get("length"), where + ".length", 2, 36000, True)
        if not isinstance(sc.get("location"), str):
            raise ValueError(f"{where}.location: выберите локацию")
        for k, pos in sc["cast"].items():
            engine.member(k, raw["characters"], where + ".cast")
            engine.vec(pos, 3, where + ".cast." + k)
        for k in ("lighting", "locomotion"):
            if k in sc and not isinstance(sc[k], dict):
                raise ValueError(f"{where}.{k}: нужен объект")
        if not isinstance(sc.get("lighting", {}).get("color", ""), str):
            raise ValueError(f"{where}.lighting.color: нужна строка")
        props = sc.get("props", [])
        if not isinstance(props, list):
            raise ValueError(f"{where}.props: нужен список")
        for prop in props:
            if not isinstance(prop, list) or len(prop) != 4 or not isinstance(prop[0], str):
                raise ValueError(f"{where}.props: нужен объект [тип, x, y, z]")
            engine.vec(prop[1:], 3, where + ".props")
        for key in GROUPS:
            if not isinstance(sc.get(key, []), list) or not all(
                isinstance(v, dict) for v in sc.get(key, [])
            ):
                raise ValueError(f"{where}.{key}: нужен список событий")
            for j, e in enumerate(sc.get(key, [])):
                loc = f"{where}.{key}[{j}]"
                engine.num(e.get("at"), loc + ".at", 1, 36000, True)
                if "end" in e:
                    engine.num(e["end"], loc + ".end", 1, 36000, True)
                for k in ("actor", "text", "name", "type", "do", "voice", "color"):
                    if k in e and not isinstance(e[k], str):
                        raise ValueError(f"{loc}.{k}: нужна строка")
                for k, n in [
                    ("position", 3),
                    ("to", 3 if key == "vehicles" else 2),
                    ("point", 3),
                    ("center", 3),
                    ("place", 2),
                ]:
                    if k in e:
                        engine.vec(e[k], n, loc + "." + k)
                if "file" in e:
                    audio_file(e["file"])
    if sum(s["length"] for s in raw["scenes"]) > 36000:
        raise ValueError("Слишком много кадров для одной истории")
    return raw


def validate(raw):
    story = deepcopy(envelope(raw))
    for i, sc in enumerate(story["scenes"]):
        for key in ("dialogue", "audio"):
            for j, line in enumerate(sc.get(key, [])):
                if "file" in line and key == "audio" and line.get("type") == "wav":
                    engine.wav(line["file"], f"scenes[{i}].{key}[{j}]")
    try:
        count = engine.validate(story)
    except (KeyError, IndexError, TypeError, AttributeError, ZeroDivisionError, OverflowError) as e:
        raise ValueError("Проверьте поля и типы значений Story: " + str(e)) from e
    return story, count


def shots(story):
    plan = engine.contract.compile_story(story) if story["version"] == 2 else story
    rows = engine.planner.listing(plan)
    # List the authored event behind each planned shot. Split edits may shift
    # its actual picture boundary while keeping the original audio cue.
    indices = {}
    for r in rows:
        if story["version"] == 1 or r.get("reason") == "ручной план":
            i = r["scene"]
            r["source"] = indices.get(i, 0)
            indices[i] = r["source"] + 1
    return rows


def for_job(raw, namespace, muted):
    story, _ = validate(raw)
    # User identifiers never address on-disk revisions. Existing demos are read only.
    story["id"] = namespace
    if muted:
        for sc in story["scenes"]:
            # Freeze automatic coverage *before* removing dialogue cues. Retain
            # original manual event times so J/L cuts are applied exactly once.
            if (
                story["version"] == 2
                and sc.get("dialogue")
                and sc.get("auto", story.get("auto", not sc.get("cameras")))
            ):
                planned = engine.planner.plan(sc, story["fps"], True)
                manual = sc.get("cameras", [])
                generated = [
                    {k: v for k, v in sh.items() if k not in ("reason", "whip_in", "whip_out")}
                    for sh in planned
                    if sh["reason"] != "ручной план"
                ]
                sc.update(auto=False, cameras=sorted(manual + generated, key=lambda sh: sh["at"]))
            sc.pop("dialogue", None)
            sc["audio"] = [v for v in sc.get("audio", []) if v["type"] != "narrator"]
    return validate(story)


def revision(folder):
    if not re.fullmatch(r"tf_[a-f0-9]{16}/[a-f0-9]{12}", folder):
        raise ValueError("Некорректная ревизия")
    return inside(PROJECTS, folder)


def prepare(raw, namespace, muted):
    if not re.fullmatch(r"tf_[a-f0-9]{16}", namespace):
        raise ValueError("Некорректный проект")
    story, _ = for_job(raw, namespace, muted)
    parent = inside(PROJECTS, namespace)
    # Do not let a link inside an old render redirect writes.
    if parent.exists():
        for path in parent.rglob("*"):
            if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
                raise ValueError("Ссылка в папке рендера")
    folder = engine.create_project(story)
    return folder.relative_to(PROJECTS).as_posix()


def targets(story, kind, frame, scene):
    if kind == "board":
        return [(s["first"] + s["last"]) // 2 for s in shots(story)]
    if kind == "preview":
        if not 1 <= frame <= sum(sc["length"] for sc in story["scenes"]):
            raise ValueError("Кадр вне истории")
        return [frame]
    if kind == "scene":
        if not 0 <= scene < len(story["scenes"]):
            raise ValueError("Сцена вне истории")
        a = sum(s["length"] for s in story["scenes"][:scene]) + 1
        return list(range(a, a + story["scenes"][scene]["length"]))
    return []


def cancel(folder):
    engine.cancel(revision(folder))


def job_shots(folder):
    return shots(engine.read(inside(revision(folder), "story.json")))


def run(folder, kind, frames):
    job = revision(folder)
    if kind not in KINDS:
        raise ValueError("Неизвестная операция")
    action = "preview" if frames else kind
    # In-process API behind director.py board: same plan + real preview frames.
    # The browser lays these out instead of requiring a PowerShell contact sheet.
    if action == "preview" and len(frames) > 500:
        raise ValueError("Более 500 пробных кадров. Разделите сцену или запустите полный рендер.")
    engine.execute(job, action, ",".join(map(str, frames)), background=True)
    state = engine.progress(job)["state"]
    if state == "cancelled":
        return "cancelled"
    if state not in ("complete", "preview_ready", "audio_ready", "built"):
        raise ValueError("Director остановился на этапе " + state)
    return "done"


def media(folder, name):
    if not MEDIA.fullmatch(name):
        raise ValueError("Неизвестный результат")
    return inside(revision(folder), name)


def info(folder, kind, frames, active):
    path = revision(folder)
    status_file = inside(path, "status.json")
    status = engine.read(status_file) if status_file.is_file() else {}
    result = dict(stage=status.get("state", "created"), locked=(path / "worker.lock").exists())
    if frames:
        found = [i for i in frames if (path / f"previews/{i:06d}.png").is_file()]
        result.update(done=len(found), previews=found)
    elif kind == "render":
        result["done"] = sum(1 for _ in (path / "frames").glob("??????.png"))
    if frames or kind == "render":
        csv = path / "logs" / ("preview.csv" if frames else "frames.csv")
        if csv.is_file():
            lines = inside(path, csv.relative_to(path).as_posix()).read_text().splitlines()
            durations = [float(x.split(",")[1]) for x in lines if re.fullmatch(r"\d+,\d+\.\d+", x)]
            if durations:
                result["average"] = sum(durations) / len(durations)
    if not active:
        result["film"] = kind == "render" and (path / "film.mp4").is_file()
        result["mix"] = kind in ("audio", "render") and (path / "mix.wav").is_file()
        if inside(path, "checks.json").is_file():
            result["warnings"] = engine.read(path / "checks.json").get("framing", [])[:60]
        if inside(path, "speech.json").is_file():
            result["voices"] = [
                {"id": v.get("id"), "frame": v["frame"], "wav": v["wav"]}
                for v in engine.read(path / "speech.json")
                if MEDIA.fullmatch(v.get("wav", "")) and inside(path, v["wav"]).is_file()
            ]
    return result


def logs(folder):
    path = revision(folder)
    body = []
    for name in ["voice", "audio", "build", "preview", "render", "encode"]:
        p = inside(path, f"logs/{name}.log")
        if p.is_file():
            with p.open("rb") as f:
                f.seek(max(0, p.stat().st_size - 4096))
                body.append(name + "\n" + f.read().decode("utf8", errors="replace"))
    return "\n".join(body).replace(str(ROOT), ".")
