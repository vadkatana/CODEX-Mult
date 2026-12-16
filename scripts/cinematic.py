"""Generate an isolated, editable Production rehearsal using the installed Studio bank."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.production import arrange, pack
from studio.cinematic import direct, stage

TEXT = (
    "Макс замечает Нику. Ника хмурится. Макс атакует, Ника блокирует. Пауза. "
    "Ника атакует, Макс блокирует. Макс отскакивает. Фонарь падает. Ника пугается. Макс успокаивается."
)


def create(
    job, text=TEXT, frames=330, capture=None, local=False, identities=None, heights=(1.77, 1.69), **options
):
    source = job / "Signal"
    refs = source / "references"
    refs.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(ROOT / "assets/characters/character_v2.png", refs / "test.png")
    actors = {
        k: dict(id=k, name=name, height_m=h, reference="references/test.png")
        for k, name, h in (("max", "Макс", heights[0]), ("nika", "Ника", heights[1]))
    }
    plan = direct(text, actors, frames, **options)

    def write(path, data):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    shot = dict(
        id="Signal",
        zone="court",
        action_ru=text,
        camera_ru="Двор",
        audio_ru="Фонарь",
        dialogue_ru=[],
        frame_start=0,
        frame_end_exclusive=frames,
        start_s=0,
        end_s=f"{frames}/30",
    )
    write(
        source / "scene.json",
        dict(
            schema_version="1.0-draft",
            project="Signal",
            episode=1,
            scene=1,
            fps=30,
            frame_range=dict(start=0, end_exclusive=frames),
            duration_seconds=frames / 30,
            shots=[shot],
            title_ru="Сигнал",
        ),
    )
    write(
        source / "environment.json",
        dict(zones=dict(court=dict(bounds_xy=[-4, -4, 4, 4])), anchors=dict(entry=[0, 0, 0])),
    )
    write(source / "characters.json", dict(characters=list(actors.values())))
    direction = stage(plan, "Signal", dict(nika=dict(costume="field", shirt="e47744", accent="ffc76c")))
    if capture:
        direction["captures"] = {"max": capture}
    write(job / "direction.json", direction)
    data = pack.compile_pack(source, direction)
    if identities:
        from engine.production.library import storage

        if not local or len(identities) != 2 or identities[0] == identities[1]:
            raise ValueError("Укажите две разные записи библиотеки в режиме --local")
        for role, identity in zip(("max", "nika"), identities, strict=True):
            storage(identity)
            data["identities"][role] = identity
    if local:
        designs = pack.load_designs(data["identities"])
        for actor, identity in data["identities"].items():
            if not designs.get(actor, {}).get("approved_model"):
                raise ValueError("Нет утверждённой модели для " + identity)
        write(job / "designs.json", designs)
    write(job / "pack.json", data)
    write(job / "story.json", data["story"])
    score = arrange.with_contacts(plan["score"], data)
    write(
        job / "map.json",
        dict(
            fps=30,
            script=text,
            direction=direction,
            score=score,
            contacts=data["shots"][0]["staging"].get("contacts", []),
            assets=data["asset_hashes"],
        ),
    )
    arrange.arrange(score, job / "sound")
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--text", default=TEXT)
    cli.add_argument("--seconds", type=int, default=11, choices=range(5, 16))
    cli.add_argument("--tempo", type=float, default=1.0)
    cli.add_argument("--intensity", type=float, default=0.78)
    cli.add_argument("--pause", type=int, default=12)
    cli.add_argument(
        "--local", action="store_true", help="Require both approved Signal.Max and Signal.Nika rigs"
    )
    cli.add_argument(
        "--identities",
        nargs=2,
        metavar=("FIRST", "SECOND"),
        help="Use two existing Production library identities with --local",
    )
    cli.add_argument("--heights", type=float, nargs=2, default=(1.77, 1.69), metavar=("MAX", "NIKA"))
    cli.add_argument("--capture", help="Optional Studio bank key for a muted upper body layer")
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--audit", action="store_true", help="Review evaluated surfaces and bone rotations")
    cli.add_argument("--movie", action="store_true", help="Render a CPU preview with sound using FFmpeg")
    args = cli.parse_args()
    job = args.folder.resolve()
    job.mkdir(parents=True, exist_ok=False)
    create(
        job,
        args.text,
        args.seconds * 30,
        local=args.local,
        identities=args.identities,
        heights=args.heights,
        capture=args.capture,
        tempo=args.tempo,
        intensity=args.intensity,
        pause=args.pause,
        reverse=args.reverse,
    )
    subprocess.run(
        [
            pack.api.BLENDER,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "-P",
            ROOT / "engine/production/build.py",
            "--",
            job,
        ],
        cwd=ROOT,
        check=True,
    )

    def reopen(script, *args):
        subprocess.run(
            [
                pack.api.BLENDER,
                "-b",
                job / "stage.blend",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "-P",
                ROOT / "engine/production" / script,
                "--",
                *args,
            ],
            cwd=ROOT,
            check=True,
        )

    if args.audit:
        reopen("ensemble_review.py")
    if args.movie:
        reopen("playblast.py", job / "frames")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-framerate",
                "30",
                "-start_number",
                "1",
                "-i",
                job / "frames/%04d.png",
                "-i",
                job / "sound/mix.wav",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "16",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                job / "Signal.mp4",
            ],
            check=True,
        )
