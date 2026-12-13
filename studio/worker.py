"""Server-independent Director queue. One OS lease survives HTTP restarts."""

import json
import os
import subprocess
import sys
import time
import traceback
from contextlib import contextmanager

from . import adapter, store


@contextmanager
def lease():
    with (store.STATE / "renderer.lock").open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def wake():
    with store.db() as c:
        if not c.execute("SELECT 1 FROM jobs WHERE state IN ('queued','running')").fetchone():
            return
    opts = (
        {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with (store.STATE / "worker.log").open("ab") as log:
        subprocess.Popen(
            [sys.executable, "-B", "-m", "studio.worker"],
            cwd=adapter.ROOT,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            **opts,
        )


def perform(row):
    key = row["id"]
    folder = None
    frames = json.loads(row["frames"])
    state = "failed"
    metrics = {}
    error = None
    try:
        with store.db() as c:
            story = store.project(c, row["project"], row["revision"])["story"]
        if any(adapter.PROJECTS.glob("tf_*/*/worker.lock")):
            raise RuntimeError(
                "Осталась блокировка Director. Проверьте незавершённый процесс перед повтором."
            )
        folder = adapter.prepare(story, row["namespace"], row["muted"])
        with store.db(True) as c:
            path = adapter.revision(folder)
            if (path / "worker.lock").exists():
                raise RuntimeError(
                    "Ревизия занята Director. Проверьте worker.lock и завершение Blender."
                )
            if store.job(c, key)["cancel"]:
                state = "cancelled"
                return
            (path / "cancel").unlink(missing_ok=True)
            c.execute("UPDATE jobs SET folder=? WHERE id=?", (folder, key))
        state = adapter.run(folder, row["kind"], frames)
        metrics = adapter.info(folder, row["kind"], frames, False)
        if frames:
            metrics["shots"] = adapter.job_shots(folder)
    except Exception as e:
        traceback.print_exc()
        error = str(e).replace(str(adapter.ROOT), ".")[-1500:]
        if folder:
            try:
                metrics = adapter.info(folder, row["kind"], frames, False)
            except Exception:
                traceback.print_exc()
    finally:
        with store.db(True) as c:
            c.execute(
                "UPDATE jobs SET state=?,metrics=?,error=? WHERE id=?",
                (state, store.dump(metrics), error, key),
            )


def drain():
    # Acquiring the OS lock proves no Studio worker owns these rows. Never
    # break a Director lock: an orphaned Blender process may still be alive.
    with store.db(True) as c:
        c.execute("""UPDATE jobs SET state='interrupted', error='Процесс остановлен. Проверьте журнал и возобновите.'
                     WHERE state='running'""")
    while True:
        with store.db(True) as c:
            item = c.execute(
                "SELECT * FROM jobs WHERE state='queued' ORDER BY created LIMIT 1"
            ).fetchone()
            if not item:
                break
            c.execute("UPDATE jobs SET state='running' WHERE id=?", (item["id"],))
        perform(dict(item))


if __name__ == "__main__":
    try:
        with lease():
            drain()
    except (BlockingIOError, PermissionError, OSError) as exc:
        # Windows reports lock contention as EACCES. Other errors must surface.
        if exc.errno not in (11, 13, 35):
            raise
        time.sleep(0.15)
    else:
        # Cover the enqueue/exit race without keeping a background daemon idle.
        wake()
