"""Loopback HTTP surface. No command, executable or arbitrary path parameters."""

import asyncio
import json
import os
import re
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import adapter, store, worker
from .capture import router as capture_router
from .production import router as production_router


class Draft(BaseModel):
    story: dict
    description: str = Field(default="", max_length=4000)
    revision: int = 0


class Note(Draft):
    text: str = Field(min_length=1, max_length=500)
    scene: int = Field(ge=1)
    actor: str
    frame: int = Field(ge=1)


class Script(Draft):
    text: str = Field(min_length=1,max_length=4000)
    scene: int = Field(ge=1)
    actor: str


class Task(BaseModel):
    revision: int = Field(ge=1)
    kind: str
    frame: int = 1
    scene: int = 0
    muted: bool = False


@asynccontextmanager
async def startup(app):
    store.initialize()
    worker.wake()
    yield


app = FastAPI(lifespan=startup, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(req: Request, call_next):
    host = req.headers.get("host", "").lower()
    if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", host):
        return JSONResponse({"detail": "Только локальный доступ"}, 403)
    origin = req.headers.get("origin")
    if (origin and origin != "http://" + host) or req.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Запрос с другого сайта"}, 403)
    if req.method not in ("GET", "HEAD"):
        if req.headers.get("x-toon-studio") != "1":
            return JSONResponse({"detail": "Запрос вне студии"}, 403)
        maximum = 64 * 1024**2 if req.url.path in ("/api/audio", "/api/capture") else 4 * 1024**2
        length = req.headers.get("content-length", "")
        if (
            not length.isdecimal()
            or len(length) > 10
            or int(length) > maximum
            or "transfer-encoding" in req.headers
        ):
            return JSONResponse({"detail": "Проверьте размер файла"}, 413)
    response = await call_next(req)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    if req.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ValueError)
@app.exception_handler(LookupError)
@app.exception_handler(store.Conflict)
async def bad_request(_, exc):
    code = 409 if isinstance(exc, store.Conflict) else 404 if isinstance(exc, LookupError) else 422
    return JSONResponse({"detail": str(exc)}, code)


@app.get("/api/health")
def health():
    return {"app": "toon-factory-studio", "version": 5}


@app.post("/api/stop")
def stop():
    if not hasattr(app.state, "server"):
        raise HTTPException(409, "Остановите сервер, которым запущена Studio")
    app.state.server.should_exit = True
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    return adapter.catalog()


@app.get("/api/projects")
def projects():
    with store.db() as c:
        items = [
            dict(p) for p in c.execute("SELECT * FROM projects ORDER BY modified DESC,rowid DESC")
        ]
        last = c.execute("SELECT value FROM settings WHERE key='last'").fetchone()
    return dict(items=items, last=last[0] if last else None)


def full(c, pid):
    obj = store.project(c, pid)
    obj["history"] = [
        dict(x)
        for x in c.execute(
            "SELECT revision,stamp FROM versions WHERE project=? ORDER BY revision DESC", (pid,)
        )
    ]
    obj["reference"] = obj["story"] == adapter.demo("tram_v2")
    return obj


@app.post("/api/projects")
def create(data: Draft):
    with store.db(True) as c:
        return full(c, store.create(c, data.story, data.description))


@app.post("/api/projects/{pid}/open")
def open_project(pid: str):
    with store.db(True) as c:
        store.select(c, pid)
        return full(c, pid)


@app.get("/api/projects/{pid}/versions/{revision}")
def history(pid: str, revision: int):
    with store.db() as c:
        return store.project(c, pid, revision)


@app.put("/api/projects/{pid}")
def save(pid: str, data: Draft):
    with store.db(True) as c:
        store.update(c, pid, data.revision, data.story, data.description)
        return full(c, pid)


@app.post("/api/projects/{pid}/duplicate")
def duplicate(pid: str):
    with store.db(True) as c:
        old = store.project(c, pid)
        old["story"]["title"] += " · копия"
        new = store.create(c, old["story"], old["description"], old["origin"])
        c.execute("UPDATE projects SET cover=? WHERE id=?", (old["cover"], new))
        return full(c, new)


@app.post("/api/projects/{pid}/trash")
def archive(pid: str, restore: bool = False):
    with store.db(True) as c:
        store.one(c, "SELECT id FROM projects WHERE id=?", pid)
        if c.execute(
            "SELECT 1 FROM jobs WHERE project=? AND state IN ('queued','running')", (pid,)
        ).fetchone():
            raise store.Conflict("Сначала завершите задания проекта")
        c.execute("UPDATE projects SET archived=? WHERE id=?", (int(not restore), pid))
    return {"ok": True}


@app.post("/api/notes")
def propose_note(data: Note):
    from .notes import propose
    return propose(data.story, data.scene, data.actor, data.frame, data.text)


@app.get("/api/motions")
def motions():
    from engine.cinema.motion_bank import inventory
    return inventory()


@app.get("/api/motions/{key}")
def motion_preview(key: str):
    from engine.cinema.motion_bank import PARENTS, load
    record = load(key)
    return dict(preview=record["preview"], parents=PARENTS, seconds=record["clip"]["seconds"])


@app.post("/api/editorial")
def editorial_plan(data: Draft, otio: bool = False):
    from engine.production import editorial
    story, _ = adapter.validate(data.story)
    plan = editorial.timeline(story, adapter.shots(story))
    if not otio:
        return plan
    try:
        return {"content": editorial.export(plan)}
    except (RuntimeError, ImportError) as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/validate")
def validate(data: Draft):
    try:
        story, n = adapter.validate(data.story)
        return {"valid": True, "frames": n, "shots": adapter.shots(story)}
    except ValueError as exc:
        try:
            adapter.envelope(data.story)
        except ValueError:
            return {"valid": False, "error": str(exc), "draftable": False, "shots": []}
        return {"valid": False, "error": str(exc), "draftable": True, "shots": []}


@app.post("/api/audio")
async def upload(req: Request):
    data = await req.body()
    return {"file": await run_in_threadpool(adapter.import_audio, data)}


def send(path: Path, download=False):
    if not path.is_file():
        raise HTTPException(404, "Файл не готов")
    return FileResponse(path, filename=path.name if download else None)


@app.get("/api/audio")
def listen(file: str):
    return send(adapter.audio_file(file))


@app.get("/api/reference")
def reference():
    return send(adapter.inside(adapter.ROOT, "docs/media/tram_v2.mp4"))


@app.get("/api/jobs")
def jobs():
    return store.jobs()


@app.get("/api/events")
async def events(req: Request):
    async def stream():
        prev = None
        cycles = 0
        while not getattr(getattr(app.state, "server", None), "should_exit", False):
            if await req.is_disconnected():
                break
            value = store.dump(await run_in_threadpool(store.jobs))
            if value != prev:
                yield f"data: {value}\n\n"
                prev = value
            elif cycles % 15 == 0:
                yield ": keepalive\n\n"
            cycles += 1
            await asyncio.sleep(0.8)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/api/projects/{pid}/jobs")
def enqueue(pid: str, data: Task):
    with store.db(True) as c:
        if (
            store.one(c, "SELECT revision FROM projects WHERE id=?", pid)["revision"]
            != data.revision
        ):
            raise store.Conflict("Проект уже изменён. Откройте свежую версию.")
        key = store.enqueue(c, pid, data.revision, data.kind, data.muted, data.frame, data.scene)
    worker.wake()
    return {"id": key}


@app.post("/api/jobs/{key}/cancel")
def cancel(key: str):
    with store.db(True) as c:
        row = store.job(c, key)
        if row["state"] == "queued":
            c.execute("UPDATE jobs SET state='cancelled' WHERE id=?", (key,))
        elif row["state"] == "running":
            c.execute("UPDATE jobs SET cancel=1 WHERE id=?", (key,))
            if row["folder"]:
                adapter.cancel(row["folder"])
    return {"ok": True}


@app.post("/api/jobs/{key}/retry")
def retry(key: str, fresh: bool = False):
    with store.db(True) as c:
        row = store.job(c, key)
        if row["state"] in ("queued", "running"):
            raise store.Conflict("Задание ещё активно")
        new = store.enqueue(
            c,
            row["project"],
            row["revision"],
            row["kind"],
            bool(row["muted"]),
            namespace="tf_" + store.uid() if fresh else row["namespace"],
            frames=json.loads(row["frames"]),
        )
    worker.wake()
    return {"id": new}


def folder(key):
    with store.db() as c:
        v = store.job(c, key)["folder"]
        if not v:
            raise HTTPException(404, "Папка ещё не создана")
        return v


@app.get("/api/jobs/{key}/media/{name:path}")
def media(key: str, name: str, download: bool = False):
    return send(adapter.media(folder(key), name), download)


@app.get("/api/jobs/{key}/log")
def logs(key: str):
    return {"log": adapter.logs(folder(key))}


@app.post("/api/jobs/{key}/folder")
def reveal(key: str):
    path = adapter.revision(folder(key))
    if os.name == "nt":
        os.startfile(path)
    elif os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"):
        try:
            subprocess.run(["xdg-open", str(path)], check=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Не удалось открыть папку. Скачайте MP4.") from exc
    else:
        raise ValueError("Нет рабочего стола. Скачайте MP4.")
    return {"ok": True}


@app.post("/api/jobs/{key}/cover")
def cover(key: str, frame: int):
    with store.db(True) as c:
        row = store.job(c, key)
        if not row["folder"]:
            raise ValueError("Кадр ещё не готов")
        for where in ("frames", "previews"):
            name = f"{where}/{frame:06d}.png"
            if adapter.media(row["folder"], name).is_file():
                url = f"/api/jobs/{key}/media/{name}"
                c.execute("UPDATE projects SET cover=? WHERE id=?", (url, row["project"]))
                return {"cover": url}
        raise ValueError("Сначала отрендерите этот кадр")


app.include_router(production_router)
@app.post("/api/screenplay")
def propose_screenplay(data: Script):
    from .screenplay import propose
    return propose(data.story,data.scene,data.actor,data.text)


app.include_router(capture_router)

DIST = Path(__file__).parent / "ui/dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="studio")
