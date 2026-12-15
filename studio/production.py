"""Production lives behind Studio's loopback, same-origin and request guards."""

import hashlib
import os
import subprocess
import sys
import threading
import time

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from engine.production import pack, run
from engine.production.review import board, samples
from . import adapter, store, worker

router = APIRouter(prefix="/api/production")
api = pack.api
lock = threading.Lock()
running = {}


class Import(BaseModel):
    source: str = Field(max_length=180)


class Operation(BaseModel):
    revision: str
    task: str
    shot: str = ""
    note: str = Field(default="", max_length=4000)
    distance: float = Field(default=1, ge=0.65, le=1.6)
    elevation: float = Field(default=0, ge=-0.45, le=0.45)


def read_or(path, default=None):
    return api.read(path) if path.is_file() else ({} if default is None else default)


def lookup(key):
    try:
        job = run.current(key)
        return job, api.read(job / "pack.json")
    except FileNotFoundError as e:
        raise LookupError("Импортируйте пакет") from e


@router.get("")
def index():
    sources = [d.relative_to(pack.ROOT).as_posix() for d in pack.discover()]
    keys = [f.parent.name for f in pack.BASE.glob("*/current.json") if f.resolve() == f]
    return {"sources": sorted(sources), "projects": sorted(keys)}


@router.post("/import")
def ingest(data: Import):
    source = next((p for p in pack.discover() if p.relative_to(pack.ROOT).as_posix() == data.source), None)
    pack.check(source is not None, "Перенесите папку пакета в production/")
    with lock:
        try:
            job = pack.ingest(source)
        except (KeyError, TypeError, IndexError, OSError) as exc:
            raise ValueError(f"Проверьте пакет и постановочную карту. {exc}") from exc
    return {"key": job.parent.name}


def hand_report(job, shot):
    """Only show a probe together with the saved scene that produced it."""
    stem = job / ("probe_" + shot)
    scene = stem.with_suffix(".blend")
    report = read_or(stem.with_suffix(".hands.json"))
    if report and scene.is_file() and report.get("scene_mtime_ns") == scene.stat().st_mtime_ns:
        return report["frames"]
    return []


@router.get("/{key}")
def details(key: str):
    job, p = lookup(key)
    status = read_or(job / "status.json")
    if status.get("status") in ("running", "starting") and time.time() - status["updated"] > 5:
        try:
            with worker.lease():
                status["status"] = "interrupted"
        except OSError:
            pass
    ids = p["identities"]
    frames = board(job, p)
    roles = [
        {"id": a, "name": name, "ready": (job / "lab" / name / "Fold.png").exists()}
        for a, name in ids.items()
    ]
    cuts = samples(job, p)
    rows = []
    for row, f in zip(p["shots"], frames):
        item = {
            k: row[k]
            for k in (
                "id",
                "zone",
                "first",
                "last",
                "status",
                "coverage",
                "action_ru",
                "camera_ru",
                "dialogue_ru",
                "audio_ru",
            )
        }
        item["still"] = f if (job / "board" / f"{f:06}.png").is_file() else None
        item["duet"] = (len(p["shots"])==1 and len(roles)==2 and not row["dialogue_ru"]
                        and 150<=row["frames"]<=450)
        item["beats"] = p["direction"].get("shots",{}).get(row["id"],{}).get("beats",[])
        if row["staging"].get("contacts"):
            item["hasContacts"] = True
            item["handReport"] = hand_report(job, row["id"])
        rows.append(item)
    return dict(
        revision=job.name,
        title=p["story"]["title"],
        roles=roles,
        shots=rows,
        images=list(p["images"]),
        status=status,
        notes=read_or(job / "notes.json"),
        changes=read_or(job / "overrides.json"),
        stage=(job / "stage.blend").is_file(),
        mix=(job / "mix.wav").is_file(),
        archive=(job / "scene.zip").is_file(),
        zones=list(p["environment"]["zones"]),
        total=len({f for fs in cuts.values() for f in fs}),
        done=sum((job / "frames" / f"{f:06}.png").is_file() for f in {f for fs in cuts.values() for f in fs}),
        clips=[f.stem for f in sorted((job / "review").glob("*.mp4")) if "." not in f.stem],
        windows={
            name: [row["id"] for row in rows if any(row["first"] <= f <= row["last"] for f in ids)]
            for name, ids in cuts.items()
        },
    )


class CinematicEdit(BaseModel):
    text: str = Field(min_length=1,max_length=4000)
    tempo: float = Field(default=1,ge=.6,le=1.6)
    intensity: float = Field(default=.78,ge=0,le=1)
    pause: int = Field(default=12,ge=0,le=60)
    reverse: bool = False


class SequenceEdit(BaseModel):
    cinematic: CinematicEdit | None = None
    revision: str
    shot: str
    beats: list[dict] = Field(max_length=32)
    facing: bool = False
    save: bool = False


@router.post("/{key}/beats")
def sequence(key: str, edit: SequenceEdit):
    """Derive a new local revision. The source direction file is never written."""
    from copy import deepcopy
    from engine.production.sequence import prepare
    with lock:
        job,p = lookup(key)
        if job.name!=edit.revision:
            raise store.Conflict("Пакет изменился. Обновите план")
        row = next((r for r in p["shots"] if r["id"]==edit.shot),None)
        pack.check(row is not None, "Выберите план")
        style = deepcopy(p["direction"])
        rule = style.setdefault("shots",{}).setdefault(edit.shot,{})
        rule["beats"] = edit.beats
        cast = deepcopy(row["cast"])
        try:
            if edit.cinematic:
                from .cinematic import direct, stage
                pack.check(len(p["shots"])==1 and not row["dialogue_ru"] and not edit.beats
                           and not edit.facing, "Нужен одиночный план без диалога и ручных движений")
                options = edit.cinematic.model_dump()
                text = options.pop("text")
                plan = direct(text,p["actors"],row["frames"],**options)
                style = stage(plan,edit.shot,style.get("roles"))
                rule = plan["rule"]
                cast = rule["cast"]
            if edit.facing:
                first = edit.beats[0]
                a,b = (first[r]["actor"] for r in ("lead","reply"))
                x,y = [(cast[a][i]+cast[b][i])/2 for i in range(2)]
                for actor,d in ((a,-1),(b,1)):
                    pos = [x+.47*d,y,cast[actor][2],-90*d]
                    cast[actor] = rule.setdefault("cast",{})[actor] = pos
            preview = prepare(rule,cast,row["frames"])
        except (KeyError,IndexError,AttributeError,TypeError) as exc:
            raise ValueError("Проверьте роли и записи") from exc
        revision = job.name
        if edit.save:
            path = api.read(job.parent/"current.json")["path"]
            source = next((d for d in pack.discover() if d.relative_to(pack.ROOT).as_posix()==path),None)
            pack.check(source is not None,"Исходный пакет недоступен")
            check_key,src,actors,_,_ = pack.load(source)
            pack.check(check_key==key and src==p["source"] and actors==p["actors"],
                       "Источник изменён. Повторите импорт")
            try:
                with worker.lease():
                    revision = pack.ingest(source,direction=style).name
            except (PermissionError,BlockingIOError) as exc:
                raise store.Conflict("Дождитесь окончания обработки") from exc
            finally:
                worker.wake()
        return dict(revision=revision,direction=style,contacts=preview.get("contacts",[]),cast=cast)


@router.post("/{key}")
def action(key: str, op: Operation):
    with lock:
        job, p = lookup(key)
        if job.name != op.revision:
            raise store.Conflict("Версия изменилась. Откройте пакет заново.")
        if op.task == "cancel":
            (job / "cancel").touch()
            return {"status": "stopping"}
        if op.task == "hands":
            pack.check(any(s["id"] == op.shot and s["staging"].get("contacts") for s in p["shots"]),
                       "Выберите план с контактом кистей")
        if op.task in ("note", "rebuild"):
            pack.check(op.shot in {s["id"] for s in p["shots"]}, "Выберите план")
            notes = read_or(job / "notes.json")
            notes[op.shot] = op.note
            api.save(job / "notes.json", notes)
            if op.task == "note":
                return {"status": "saved"}
        pack.check(op.task in run.TASKS and op.task != "fullhd", "Неизвестный режим")
        if any(child.poll() is None for child in running.values()):
            raise store.Conflict("Рендер уже запущен")
        try:
            with worker.lease():
                if op.task == "rebuild":
                    changes = read_or(job / "overrides.json")
                    changes[op.shot] = dict(distance=op.distance, elevation=op.elevation)
                    api.save(job / "overrides.json", changes)
                api.save(job / "status.json", dict(task=op.task, status="starting", updated=time.time()))
        except OSError as e:
            raise store.Conflict("Рендер занят. Дождитесь окончания задания.") from e
        with (job / "logs" / "production.log").open("ab") as log:
            running[key] = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "engine.production.run",
                    key,
                    op.task,
                    op.shot if op.task in ("rebuild", "hands") else "",
                    "--revision",
                    job.name,
                ],
                cwd=pack.ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
    return {"status": "starting"}


@router.get("/{key}/media/{kind}/{name}")
def media(key: str, kind: str, name: str):
    job, p = lookup(key)
    file = None
    if kind == "ref" and name.isdecimal() and int(name) < len(p["images"]):
        source = adapter.inside(pack.ROOT, api.read(job.parent / "current.json")["path"])
        ref = list(p["images"])[int(name)]
        file = adapter.inside(source, ref)
        pack.check(
            file.stat().st_size < 32 * 1024**2
            and hashlib.sha256(file.read_bytes()).hexdigest() == p["images"][ref],
            "Изменился референс, повторите импорт",
        )
    if kind == "board" and name.isdecimal() and int(name) in board(job, p):
        file = adapter.inside(job, f"board/{int(name):06}.png")
    if kind == "clip" and name in ["all_tests", *samples(job, p), *("take_" + s["id"] for s in p["shots"])]:
        file = adapter.inside(job, "review/" + name + ".mp4")
    if kind == "export" and name in (
        "scene.zip",
        "stage.blend",
        "story.json",
        "shots.json",
        "mix.wav",
        "edit.csv",
        "audit.md",
        "delivery.json",
    ):
        file = adapter.inside(job, name)
    if kind in p["identities"] and name in (
        "Front",
        "Three quarter",
        "Side",
        "Rear",
        "Doubt",
        "Anger",
        "Fear",
        "Smile",
        "Walk",
        "Fold",
        "Sheet",
        "model",
    ):
        x = p["identities"][kind]
        file = adapter.inside(job, "lab/" + x + "/" + (x + ".blend" if name == "model" else name + ".png"))
    if file is None or not file.is_file():
        raise LookupError("Нет такого ресурса")
    return FileResponse(
        file, filename=file.name if file.suffix in (".zip", ".blend", ".json", ".csv", ".md") else None
    )
