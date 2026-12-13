"""Opt-in: exercise HTTP/worker lifetime with a short real FAST render."""

import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(os.environ, TOON_STUDIO_LIBRARY="restart_" + secrets.token_hex(5))
URL = "http://127.0.0.1:7867/api/"
session = httpx.Client(base_url=URL, headers={"X-Toon-Studio": "1"}, trust_env=False)


def start():
    try:
        session.get("health")
    except httpx.ConnectError:
        pass
    else:
        raise RuntimeError("Test port 7867 already in use")
    server = subprocess.Popen(
        [sys.executable, "-B", "-m", "studio", "--no-browser", "--port", "7867"],
        env=ENV,
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
    )
    for _ in range(100):
        if server.poll() is not None:
            raise RuntimeError("Studio failed to start")
        try:
            if session.get("health").raise_for_status().json()["app"] == "toon-factory-studio":
                return server
        except httpx.ConnectError:
            time.sleep(0.1)
    raise RuntimeError("Studio timeout")


def post(path, **values):
    return session.post(path, json=values).raise_for_status().json()


def stop(server):
    if server.poll() is None:
        post("stop")
        server.wait(timeout=12)


def wait(key, condition):
    last = None
    for _ in range(1200):
        rows = session.get("jobs").raise_for_status().json()
        assert sum(r["state"] == "running" for r in rows) <= 1
        row = next(r for r in rows if r["id"] == key)
        current = row["state"], row.get("stage"), row.get("done")
        if last != current:
            print(current, flush=True)
            last = current
        if condition(row):
            return row
        assert row["state"] in ("queued", "running"), row
        time.sleep(0.4)
    raise RuntimeError("Worker timeout")


if __name__ == "__main__":
    server = start()
    try:
        count = 9
        s = dict(
            id="recovery",
            version=2,
            title="Проверка очереди",
            duration=count / 30,
            fps=30,
            profile="fast",
            characters={"max": {"preset": "hero"}},
            scenes=[
                dict(
                    location="empty",
                    cast={"max": [0, 0, 0]},
                    length=count,
                    auto=True,
                    locomotion={},
                )
            ],
        )
        p = post("projects", story=s)
        route = f"projects/{p['id']}/jobs"
        key = post(route, kind="render", revision=1)["id"]
        r = wait(key, lambda j: j.get("done", 0) > 0)
        folder = ROOT / "projects" / r["folder"]
        pid = (folder / "worker.lock").read_text()
        stop(server)
        server = start()
        r = wait(key, lambda j: j["state"] == "running")
        assert pid == (folder / "worker.lock").read_text()
        assert session.post(route, json={"kind": "render", "revision": 1}).status_code == 409
        post(f"jobs/{key}/cancel")
        r = wait(key, lambda j: j["state"] == "cancelled")
        assert 0 < r["done"] < count
        first = folder / "frames/000001.png"
        mtime = first.stat().st_mtime_ns
        resumed = post(f"jobs/{key}/retry")["id"]
        result = wait(resumed, lambda j: j["state"] == "done")
        assert r["folder"] == result["folder"] and mtime == first.stat().st_mtime_ns
        assert result["done"] == count and result["film"]
        stream = session.get(f"jobs/{resumed}/media/film.mp4", headers={"Range": "bytes=0-31"})
        assert stream.status_code == 206 and len(stream.content) == 32
        print("Restart, duplicate suppression, cancel, resume, MP4 range: OK")
    finally:
        stop(server)
        session.close()
