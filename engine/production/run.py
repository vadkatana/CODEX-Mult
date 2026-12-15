"""One local Production worker. Use the same render lease and child environment as Studio."""

import argparse, os, time, zipfile, shutil
from pathlib import Path
from .pack import ROOT, BASE, api, local, check, valid_id, ingest, discover
from .review import board, samples, encode, sheet
from .captions import music_only, overlay
from studio import store, worker

HERE = Path(__file__).parent
TASKS = ("hands", "lab", "build", "board", "samples", "rebuild", "export", "fullhd")


def current(key):
    api.slug(key, "production")
    folder = local(BASE, key)
    meta = api.read(local(folder, "current.json"))
    job = local(folder, meta["revision"])
    check(job.is_dir() and len(job.name) == 16, "Unknown revision")
    return job


def render(job, blend, folder, frames):
    check(0 < len(frames) <= 900 and valid_id.fullmatch(folder), "Short windows only")
    api.child(
        [
            api.BLENDER,
            "-b",
            job / (blend + ".blend"),
            "-t",
            3,
            "--python-exit-code",
            1,
            "-P",
            HERE / "frames.py",
            "--",
            folder,
            ",".join(map(str, frames)),
        ],
        job,
        folder + ".log",
    )
    check(not (job / "cancel").exists(), "Остановлено")


def make(job, script, *args):
    api.child(
        [
            api.BLENDER,
            "-b",
            "-t",
            3,
            "--factory-startup",
            "--python-exit-code",
            1,
            "-P",
            HERE / (script + ".py"),
            "--",
            job,
            *args,
        ],
        job,
        script + ".log",
    )
    check(not (job / "cancel").exists(), "Остановлено")


def archive(job):
    files = [
        "story.json",
        "plan.json",
        "shots.json",
        "pack.json",
        "mix.wav",
        "visemes.json",
        "stage.blend",
        "delivery.json",
        "designs.json",
        "stage.checks.json",
        "timings.json",
        "review.json",
        "overrides.json",
        "notes.json",
        "report.md",
        "quality.json",
        "alignment.json",
    ]
    check(all((job / name).is_file() for name in files[:7]), "Сначала соберите сцену")
    with zipfile.ZipFile(job / "scene.pending.zip", "w", allowZip64=True) as z:

        def add(f):
            if f.is_file() and f.resolve() == f:
                z.write(f, f.relative_to(job).as_posix())

        for name in files:
            add(job / name)
        for mask in [
            "lab/*/*.blend",
            "lab/*/*.png",
            "board/*.png",
            "review/*.mp4",
            "review/*.json",
            "take_*.blend",
            "*.csv",
            "audit.md",
            "*.html",
        ]:
            for f in job.glob(mask):
                add(f)
    os.replace(job / "scene.pending.zip", job / "scene.zip")


def render_shot(job, pack, shot):
    """Render a bounded native shot to a resumable, isolated ULTRA directory."""
    from .quality import digest, valid
    row = next((item for item in pack["shots"] if item["id"] == shot), None)
    check(row and valid_id.fullmatch(shot) and row["frames"] <= 900, "Unknown or long shot")
    scene = job / ("take_" + shot + ".blend")
    if not scene.exists():
        scene = job / "stage.blend"
    check(scene.is_file() and (job / "mix.wav").is_file(), "Build the shot first")
    out = job / ("quality_" + shot + "_" + digest(scene)[:16])
    ids = list(range(row["first"], row["last"] + 1))
    api.child(
        [api.BLENDER, "-b", "-t", "0", "--factory-startup", "--disable-autoexec",
         "--python-exit-code", 1, "-P", HERE / "quality.py", "--", scene, out, "ultra",
         f"{ids[0]}-{ids[-1]}", "--cancel", job / "cancel"],
        job, "quality.log",
    )
    check(not (job / "cancel").exists(), "Остановлено")
    check(all(valid(out / "ultra" / f"{i:06}.png") for i in ids), "Incomplete quality shot")
    encode(job, out.name + "/ultra", "ultra_" + shot, ids)


def execute(job, task, shot=""):
    p = api.read(job / "pack.json")
    if task == "hands":
        row = next((r for r in p["shots"] if r["id"] == shot), None)
        check(row and valid_id.fullmatch(shot) and row["staging"].get("contacts"),
              "Выберите план с контактом кистей")
        make(job, "build", "--probe", shot)
        return
    if task == "ultra":
        return render_shot(job, p, shot)
    if task == "export":
        return archive(job)
    if task in ("standard", "master"):
        # CLI-only. Even a master is opt-in and resumable one bounded window at a time.
        import re

        m = re.fullmatch(r"(\d+)-(\d+)", shot)
        check(m is not None, "Explicit frame interval required, e.g. 1-30")
        lo, hi = map(int, m.groups())
        check(1 <= lo <= hi <= p["shots"][-1]["last"] and hi - lo < 900, "Invalid master range")
        if task == "standard":
            return render(job, "stage", "frames", list(range(lo, hi + 1)))
        check((job / "master_1080.blend").is_file(), "Prepare the master with fullhd first")
        render(job, "master_1080", "master", list(range(lo, hi + 1)))
        return
    if task == "encode_final":
        check(shot in ("720", "1080"), "Select 720 or 1080 for local MP4")
        folder = job / ("frames" if shot == "720" else "master")
        check(
            all((folder / f"{i:06}.png").is_file() for i in range(1, p["shots"][-1]["last"] + 1)),
            "Incomplete PNG sequence",
        )
        out = job / ("final_" + shot)
        out.mkdir(exist_ok=True)
        (out / "logs").mkdir(exist_ok=True)
        story = p["story"].copy()
        if shot == "1080":
            story.update(profile="cinematic", resolution=[1920, 1080])
        api.save(out / "story.json", story)
        api.save(out / "plan.json", api.contract.compile_story(story))
        shutil.copy2(job / "mix.wav", out / "mix.wav")
        captions = overlay(ROOT, p, range(1, p["shots"][-1]["last"] + 1), out / "captions")
        return api.export_mp4(out, frame_dir=folder, caption_filter=captions)
    if task == "lab":
        missing = [a for a, x in p["identities"].items() if not (job / "lab" / x / "Fold.png").is_file()]
        if missing:
            make(job, "lab", *missing)
        for a, x in p["identities"].items():
            if not (job / "lab" / x / "Sheet.png").is_file():
                sheet(job, x)
            dest = local(ROOT / "production/library", x)
            dest.mkdir(exist_ok=True, parents=True)
            file = dest / (job.name + ".blend")
            if not file.exists():
                shutil.copy2(job / "lab" / x / (x + ".blend"), file)
            api.save(
                dest / (job.name + ".json"),
                dict(
                    identity=x,
                    role=p["direction"].get("roles", {}).get(a, {}),
                    model=file.name,
                    status="PROXY",
                    height=p["actors"][a]["height_m"],
                ),
            )
        return
    if task in ("build", "fullhd", "rebuild"):
        check(all(s["staging"] for s in p["shots"]), "Нужна постановочная карта для каждого плана")
        if not (job / "mix.wav").exists():
            if "score" in p["direction"] and not p["direction"].get("voices",True):
                from . import arrange
                config = arrange.with_contacts(p["direction"]["score"], p)
                arrange.arrange(config, job/"sound")
                shutil.copyfile(job/"sound/mix.wav",job/"mix.wav")
            else:
                sound = p["story"] if p["direction"].get("voices", True) else music_only(p["story"])
                api.validate_project(sound)
                api.audio(job, sound)
        if task == "fullhd":
            if not (job / "master_1080.blend").exists():
                make(job, "build", "--full-hd")
            return
        if task == "rebuild":
            row = next((x for x in p["shots"] if x["id"] == shot), None)
            check(row is not None, "Unknown shot")
            key = "take_" + shot
            check(row["frames"] <= 900, "Select a shorter shot")
            previous = job / (key + ".blend")
            if previous.exists():
                dest = job / "history" / str(time.time_ns())
                dest.mkdir(parents=True)
                for f in [previous, job / "review" / (key + ".mp4"), job / "review" / (key + ".json")]:
                    if f.is_file():
                        shutil.copy2(f, dest / f.name)
            make(job, "build", shot)
            series = "cut_" + str(time.time_ns())
            frames = list(range(row["first"], row["last"] + 1))
            check(len(frames) <= 900, "Select a shorter shot")
            render(job, key, series, frames)
            encode(job, series, key, frames)
            return
        if not (job / "stage.blend").exists():
            make(job, "build")
    check((job / "stage.blend").is_file(), "Сначала соберите сцену")
    if task in ("build", "board"):
        render(job, "stage", "board", board(job, p))
    if task == "samples":
        check(
            all((job / "board" / f"{f:06}.png").is_file() for f in board(job, p)),
            "Сначала проверьте раскадровку",
        )
        cuts = samples(job, p)
        check(cuts, "Задайте окна для тестов")
        frames = sorted(set(f for cut in cuts.values() for f in cut))
        render(job, "stage", "frames", frames)
        for name, ids in cuts.items():
            previous = job / "review" / (name + ".json")
            if (
                previous.exists()
                and previous.with_suffix(".mp4").exists()
                and api.read(previous)["frames"] == ids
            ):
                continue
            encode(job, "frames", name, ids)
        if len(cuts) > 1:
            encode(job, "frames", "all_tests", [f for cut in cuts.values() for f in cut])


def work(job, task, shot=""):
    store.initialize()

    def state(status, error=""):
        api.save(
            job / "status.json",
            dict(task=task, shot=shot, status=status, error=error, pid=os.getpid(), updated=time.time()),
        )

    try:
        with worker.lease():
            if (job / "cancel").exists():
                os.replace(job / "cancel", job / "last.cancel")
            state("running")
            try:
                execute(job, task, shot)
            except Exception as e:
                if (job / "cancel").exists():
                    state("stopped")
                    return
                state("failed", str(e)[-800:])
                raise
            state("done")
    finally:
        worker.wake()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("key")
    cli.add_argument("task", choices=("import", "standard", "ultra", "master", "encode_final", *TASKS))
    cli.add_argument("shot", nargs="?", default="")
    cli.add_argument("--revision", default=None)
    args = cli.parse_args()
    if args.task == "import":
        folder = next((d for d in discover() if d.relative_to(ROOT).as_posix() == args.key), None)
        check(folder is not None, "Unknown pack")
        print(ingest(folder))
    else:
        job = current(args.key)
        check(args.revision in (None, job.name), "Revision changed")
        work(job, args.task, args.shot)
