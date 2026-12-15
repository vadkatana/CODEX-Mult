"""Loopback-only motion imports. No user paths, commands or raw reference retention."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from threading import Lock

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from engine.cinema import motion_bank as bank
from . import adapter, worker, store

router = APIRouter()
ROOT = adapter.ROOT
PY = ROOT / ".local/vision" / ("Scripts/python.exe" if os.name=="nt" else "bin/python")
drafts = {}
lock = Lock()


class Fix(BaseModel):
    frame: int
    joint: str
    shift: tuple[float,float,float]
    radius: int = 4


class Edit(BaseModel):
    ticket: str
    name: str = Field(min_length=1,max_length=100)
    category: str = "gesture"
    changes: list[Fix] = Field(default_factory=list,max_length=128)
    original: bool = False
    save: bool = False


def execute(command,timeout=150):
    env = dict(os.environ,PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",
               MPLCONFIGDIR=str(ROOT/"temp"/"mpl"),OPENBLAS_NUM_THREADS="1")
    try:
        job = subprocess.run(command, cwd=ROOT, timeout=timeout, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError("Проверьте установку или выберите более короткий клип") from exc
    if job.returncode:
        last = job.stderr.decode("utf8","replace").strip().splitlines()[-1:]
        if last and last[0].startswith(("ValueError: Перекрытие","ValueError: Сустав")):
            raise ValueError(last[0][12:])
        raise ValueError("Не удалось обработать клип. Проверьте кодек, длительность и видимость тела")


def exclusive(task,*args):
    try:
        with worker.lease():
            return task(*args)
    except (BlockingIOError,PermissionError) as exc:
        raise store.Conflict("Дождитесь окончания обработки") from exc
    finally:
        worker.wake()


def scan(data,depth,passes):
    if not PY.is_file():
        raise ValueError("Сначала установите локальный модуль видео через setup/vision.ps1")
    if len(data)<16 or data[4:8]!=b"ftyp" or not -5<=depth<=5 or passes not in range(4):
        raise ValueError("Ожидается MP4 или MOV, глубина от −5 до 5")
    (ROOT/"temp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"temp") as work:
        source, result = Path(work)/"input.mp4",Path(work)/"review.json"
        source.write_bytes(data)
        execute([PY,"-I","-B",ROOT/"scripts/detect_pose.py",source,result,"--depth",str(depth),
                 "--passes",str(passes),"--ffmpeg",adapter.engine.FF])
        draft = json.loads(result.read_text(encoding="utf-8"))
    ticket = secrets.token_hex(16)
    with lock:
        while len(drafts)>=8:
            drafts.pop(next(iter(drafts)))
        drafts[ticket] = draft
    return dict(ticket=ticket,parents=bank.PARENTS,seconds=(len(draft["preview"])-1)/30,**draft)


@router.post("/api/capture")
async def upload(req: Request, depth: float=0., passes: int=1, original: bool=False):
    if not original:
        raise ValueError("Подтвердите права на запись и согласие исполнителя")
    return await run_in_threadpool(exclusive,scan,await req.body(),depth,passes)


@router.post("/api/capture/review")
def edit(data: Edit):
    from engine.cinema.video_motion import build
    with lock:
        draft = drafts.get(data.ticket)
    if not draft or not data.original:
        raise ValueError("Заново загрузите свою запись")
    record = build(draft,[c.model_dump() for c in data.changes],data.category,data.name)
    key = bank.save(record) if data.save else None
    return dict(key=key,quality=record["quality"],contacts=record["metadata"]["contacts"],
                preview=record["preview"],seconds=record["clip"]["seconds"],parents=bank.PARENTS)


def export_action(key):
    bank.load(key)
    (ROOT/"temp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"temp") as work:
        output = Path(work)/"capture.blend"
        execute([adapter.engine.BLENDER,"-b","--factory-startup","--disable-autoexec",
                 "--python-exit-code","1","-P",ROOT/"scripts/export_motion.py","--",key,output])
        return output.read_bytes()


@router.post("/api/motions/{key}/action")
def download(key: str):
    return Response(exclusive(export_action,key),media_type="application/octet-stream",
                    headers={"Content-Disposition":f'attachment; filename="motion-{key[:12]}.blend"'})
