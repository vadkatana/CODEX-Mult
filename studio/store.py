"""One local SQLite library. Draft revisions are immutable, trash is reversible."""

import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager

from . import adapter

LIB = os.environ.get("TOON_STUDIO_LIBRARY", "library")
if not re.fullmatch("[a-z0-9_]{1,32}", LIB):
    raise ValueError("Некорректное имя библиотеки")
STATE = adapter.inside(adapter.PROJECTS, ".studio")
DB = STATE / (LIB + ".sqlite3")


def uid():
    return secrets.token_hex(8)


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


@contextmanager
def db(write=False):
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()


def initialize():
    STATE.mkdir(parents=True, exist_ok=True)
    (adapter.ROOT / "temp").mkdir(exist_ok=True)
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT, revision INTEGER,
            modified REAL, cover TEXT, origin TEXT, archived INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS versions(
            project TEXT REFERENCES projects, revision INTEGER, stamp REAL, story TEXT,
            description TEXT, PRIMARY KEY(project,revision));
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, project TEXT, revision INTEGER, namespace TEXT, kind TEXT,
            state TEXT, muted INTEGER, frames TEXT, total INTEGER, created REAL, folder TEXT,
            error TEXT, metrics TEXT, cancel INTEGER DEFAULT 0,
            FOREIGN KEY(project,revision) REFERENCES versions(project,revision));
        CREATE INDEX IF NOT EXISTS waiting ON jobs(state,created);
        """)
    with db(True) as c:
        if c.execute("SELECT 1 FROM projects LIMIT 1").fetchone() is None:
            for name in reversed(adapter.DEMO):
                create(c, adapter.demo(name), "", name)


def one(c, sql, *args):
    row = c.execute(sql, args).fetchone()
    if not row:
        raise LookupError("Запись не найдена")
    return dict(row)


def select(c, pid):
    c.execute("INSERT OR REPLACE INTO settings VALUES ('last',?)", (pid,))


def create(c, story, description="", origin=None):
    adapter.envelope(story)
    now = time.time()
    pid = uid()
    c.execute(
        "INSERT INTO projects(id,title,description,revision,modified,origin) VALUES(?,?,?,1,?,?)",
        (pid, story["title"], description, now, origin),
    )
    c.execute("INSERT INTO versions VALUES(?,1,?,?,?)", (pid, now, dump(story), description))
    select(c, pid)
    return pid


def project(c, pid, revision=None):
    row = one(c, "SELECT * FROM projects WHERE id=?", pid)
    v = one(
        c, "SELECT * FROM versions WHERE project=? AND revision=?", pid, revision or row["revision"]
    )
    row.update(story=json.loads(v["story"]), description=v["description"])
    return row


class Conflict(Exception):
    pass


def update(c, pid, expected, story, description):
    adapter.envelope(story)
    current = project(c, pid)
    if current["revision"] != expected or current["archived"]:
        raise Conflict(
            "Версия изменилась в другой вкладке. Скачайте свою копию и откройте проект заново."
        )
    if current["story"] == story and current["description"] == description:
        return current
    now = time.time()
    c.execute(
        "INSERT INTO versions VALUES(?,?,?,?,?)", (pid, expected + 1, now, dump(story), description)
    )
    c.execute(
        "UPDATE projects SET title=?,description=?,revision=?,modified=? WHERE id=?",
        (story["title"], description, expected + 1, now, pid),
    )
    return project(c, pid)


def enqueue(c, pid, rev, kind, muted, frame=1, scene=0, namespace=None, frames=None):
    obj = project(c, pid, rev)
    if kind not in adapter.KINDS or obj["archived"]:
        raise ValueError("Недоступная операция")
    namespace = namespace or "tf_" + pid
    story, total = adapter.for_job(obj["story"], namespace, muted)
    if frames is None:
        frames = adapter.targets(story, kind, frame, scene)
    if kind != "render":
        total = len(frames)
    if len(frames) > 500:
        raise ValueError("До 500 кадров в предпросмотре. Выберите кадр или полный рендер.")
    if c.execute(
        """SELECT 1 FROM jobs WHERE project=? AND revision=? AND kind=? AND muted=?
                    AND frames=? AND state IN ('queued','running')""",
        (pid, rev, kind, muted, dump(frames)),
    ).fetchone():
        raise Conflict("Такое задание уже выполняется или ожидает запуска")
    key = uid()
    c.execute(
        """INSERT INTO jobs(id,project,revision,namespace,kind,state,muted,frames,total,created)
                 VALUES(?,?,?,?,?,'queued',?,?,?,?)""",
        (key, pid, rev, namespace, kind, int(muted), dump(frames), total, time.time()),
    )
    return key


def job(c, key):
    return one(c, "SELECT * FROM jobs WHERE id=?", key)


def status(j):
    j["frames"] = json.loads(j["frames"])
    j.update(json.loads(j.pop("metrics") or "{}"))
    if j["state"] == "running" and j["folder"]:
        try:
            j.update(adapter.info(j["folder"], j["kind"], j["frames"], True))
        except (OSError, ValueError):
            pass
    if j.get("average") and j["state"] == "running":
        j["eta"] = round(j["average"] * max(0, j["total"] - j.get("done", 0)))
    j.pop("namespace")
    return j


def jobs():
    with db() as c:
        rows = c.execute("""SELECT j.*, p.title FROM jobs j JOIN projects p ON j.project=p.id
                     ORDER BY j.created DESC""").fetchall()
    return [status(dict(j)) for j in rows]
