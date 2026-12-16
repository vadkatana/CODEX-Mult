"""Private, resumable inspection and targeted rendering using the existing Production drivers."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from . import inspection, quality

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False, allow_nan=False)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


@contextmanager
def lock(job):
    # OS locks are released even if the agent or Blender process is interrupted.
    with (job / ".lock").open("a+b") as fp:
        fp.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def source_info():
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=ROOT, encoding="utf-8", errors="replace"
        ).strip()

    return dict(
        head=git("rev-parse", "HEAD"),
        branch=git("branch", "--show-current"),
        index_sha256=hashlib.sha256(git("ls-files", "--stage", "-z").encode("utf-8")).hexdigest(),
        changes=git("status", "--short", "--untracked-files=normal").splitlines(),
    )


def record(job, stage, **fields):
    events = job / "events"
    events.mkdir(exist_ok=True)
    number = max((int(p.stem) for p in events.glob("*.json")), default=0) + 1
    entry = dict(number=number, utc=datetime.now(UTC).isoformat(), stage=stage, **fields)
    write(events / f"{number:08}.json", entry)
    return entry


def checkpoint(job, done, next_action, files):
    """Snapshot only explicitly selected private files. Reuse unchanged content."""
    copies = {}
    dest = job / "snapshots"
    dest.mkdir(exist_ok=True)
    for file in files:
        file = file.resolve(strict=True)
        if not file.is_file() or file.is_relative_to(dest):
            raise ValueError("Select an ordinary production file outside the snapshot store")
        key = quality.digest(file)
        copy = dest / key
        if not copy.exists():
            if shutil.disk_usage(job).free < file.stat().st_size + 2 * 1024**3:
                raise OSError("Insufficient snapshot space")
            with tempfile.NamedTemporaryFile(dir=dest, delete=False) as tmp:
                with file.open("rb") as src:
                    shutil.copyfileobj(src, tmp, length=1024**2)
                tmp.flush()
                os.fsync(tmp.fileno())
            if quality.digest(Path(tmp.name)) != key:
                raise ValueError("Source changed during copy")
            os.replace(tmp.name, copy)
        if quality.digest(copy) != key:
            raise ValueError("Corrupt snapshot, retained original")
        copies[str(file)] = key
    return record(job, "checkpoint", done=done, next_action=next_action, files=copies, git=source_info())


def changed_drivers(state):
    return [
        name for name, sha in state["drivers"].items()
        if not (HERE / name).is_file() or quality.digest(HERE / name) != sha
    ]


def status(job):
    history = sorted((job / "events").glob("*.json"))
    if not history:
        raise ValueError("No checkpoint events")
    last = read(history[-1])
    note = None
    for p in reversed(history):
        event = read(p)
        if event["stage"] == "checkpoint":
            note = event
            break
    state = read(job / "session.json")
    changed = [
        name
        for name in ("scene", "contract")
        if not Path(state[name]).is_file() or quality.digest(Path(state[name])) != state[name + "_sha256"]
    ]
    changed.extend(changed_drivers(state))
    if note:
        for key in set(note["files"].values()):
            if quality.digest(job / "snapshots" / key) != key:
                raise ValueError("Snapshot hash mismatch")
    return dict(session=state, last=last, checkpoint=note, changed=changed, current_git=source_info())


def initialize(job, scene, contract, profile, budget, padding):
    scene = scene.resolve(strict=True)
    contract = contract.resolve(strict=True)
    if scene.suffix.lower() != ".blend" or not isinstance(read(contract), dict):
        raise ValueError("Expected a Blender scene and JSON contract")
    if not 1 <= budget <= 900 or not 0 <= padding <= 90:
        raise ValueError("Invalid budget or padding")
    state = dict(
        drivers={
            p.name: quality.digest(p)
            for p in (HERE / "ensemble_review.py", HERE / "inspection.py", HERE / "quality.py")
        },
        scene=str(scene),
        contract=str(contract),
        scene_sha256=quality.digest(scene),
        contract_sha256=quality.digest(contract),
        git=source_info(),
        profile=profile,
        budget=budget,
        padding=padding,
    )
    job.mkdir(parents=True, exist_ok=False)
    write(job / "session.json", state)
    record(job, "initialized", next_action="inspect")


def run(job, blender, render=False):
    state = read(job / "session.json")
    scene = Path(state["scene"])
    contract = Path(state["contract"])
    cache = job / "preview"
    report = job / "inspection.json"

    def verify():
        if changed_drivers(state):
            raise ValueError("Production drivers changed. Use a new job")
        if (
            quality.digest(scene) != state["scene_sha256"]
            or quality.digest(contract) != state["contract_sha256"]
        ):
            raise ValueError("Scene or inspection contract changed. Use a new job")
        if (job / "STOP").exists():
            raise InterruptedError("STOP requested")

    def child(stage, script, args):
        log = job / f"{stage}-{time.time_ns()}.log"
        record(job, stage, log=log.name, next_action="resume")
        quality.guard(job)
        verify()
        command = [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "-P",
            HERE / script,
            "--",
            *args,
        ]
        with log.open("xb") as stream:
            subprocess.run(command, check=True, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        if stage == "inspecting":
            verify()

    def selection():
        return inspection.plan(data, cache, state["profile"], state["padding"], state["budget"])

    def summary(plan):
        rows = cache / state["profile"] / "times.jsonl"
        elapsed = []
        if rows.exists():
            for line in rows.read_text(encoding="utf-8").splitlines():
                try:
                    elapsed.append(json.loads(line)["seconds"])
                except json.JSONDecodeError:
                    continue
        write(
            job / "report.json",
            dict(
                scene_sha256=state["scene_sha256"],
                issues=dict(Counter(i["kind"] for i in data["issues"])),
                contacts=data["contacts"],
                selected=len(plan["frames"]),
                pending=len(plan["pending"]),
                missed=plan["missed"],
                attempts_logged=len(elapsed),
                seconds_logged=sum(elapsed),
                mean_seconds=sum(elapsed) / len(elapsed) if elapsed else None,
                render_requested=render,
                space_ok=plan["space_ok"],
                art_review="pending",
            ),
        )
        write(job / "selection.json", plan)

    try:
        verify()
        if not report.exists():
            pending = job / f"inspection-{time.time_ns()}.pending"
            child("inspecting", "ensemble_review.py", [scene, contract, pending])
            data = read(pending)
        else:
            data = read(report)
            if (job / "inspection.sha256").read_text(encoding="ascii") != quality.digest(report):
                raise ValueError("Inspection report changed. Use a new job")
        if data["scene_sha256"] != state["scene_sha256"] or data["contract"] != read(contract):
            raise ValueError("Mismatched inspection report")
        if not report.exists():
            (job / "inspection.sha256").write_text(quality.digest(pending), encoding="ascii")
            os.replace(pending, report)
        plan = selection()
        summary(plan)
        if render and plan["frames"]:
            if not plan["space_ok"]:
                raise OSError("Insufficient space for the selected window")
            if plan["pending"]:
                child(
                    "rendering",
                    "quality.py",
                    [scene, cache, state["profile"], plan["frame_spec"], "--cancel", job / "STOP"],
                )
                plan = selection()
                summary(plan)
                verify()
                if plan["pending"]:
                    raise ValueError("Incomplete render")
        verify()
        return record(
            job,
            "no_windows" if not plan["frames"] else "review" if not plan["pending"] else "planned",
            selected=len(plan["frames"]),
            pending=len(plan["pending"]),
            issues=len(data["issues"]),
            next_action="check contract and add windows in a new job"
            if not plan["frames"]
            else "resume --render"
            if plan["pending"]
            else "review movement and uncovered frames",
        )
    except Exception as exc:
        record(job, "blocked", reason=str(exc), next_action="check inputs, STOP and logs before resume")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start")
    start.add_argument(
        "--init-only", action="store_true", help="Create checkpoint metadata without opening Blender"
    )
    start.add_argument("scene", type=Path)
    start.add_argument("contract", type=Path)
    start.add_argument("--profile", choices=list(quality.PROFILES), default="standard")
    start.add_argument("--budget", type=int, default=180)
    start.add_argument("--padding", type=int, default=6)
    for sub in (start, actions.add_parser("resume")):
        sub.add_argument("--blender", default=os.getenv("TOON_BLENDER", "blender"))
        sub.add_argument("--render", action="store_true")
    mark = actions.add_parser("mark")
    mark.add_argument("--done", required=True)
    mark.add_argument("--next", required=True)
    mark.add_argument("--snapshot", type=Path, action="append", default=[])
    actions.add_parser("status")
    args = parser.parse_args()
    job = args.job.resolve()
    if job.is_relative_to(ROOT) and not job.is_relative_to(ROOT / "temp"):
        raise ValueError("Use private temp/ or an external directory")
    if args.action == "start":
        if args.init_only and args.render:
            parser.error("--init-only conflicts with --render")
        initialize(job, args.scene, args.contract, args.profile, args.budget, args.padding)
    elif not (job / "session.json").is_file():
        raise ValueError("Unknown job")
    with lock(job):
        if args.action == "start" and args.init_only:
            result = status(job)
        elif args.action == "mark":
            result = checkpoint(job, args.done, args.next, args.snapshot)
        elif args.action == "status":
            result = status(job)
        else:
            result = run(job, args.blender, args.render)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if result.get("changed"):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
