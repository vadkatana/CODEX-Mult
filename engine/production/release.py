"""Build a self-contained, private render job. Never copy a whole project or source directory."""
import argparse
from pathlib import Path
import json
import re
import shutil
import tempfile

from . import deliver, quality


def package(source, mix, dest, name, vram=0):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", name) or not 0 <= vram <= 131072:
        raise ValueError("Invalid release settings")
    if dest.exists():
        raise FileExistsError("Choose a new release folder")
    pack = json.loads((source / "pack.json").read_text(encoding="utf-8-sig"))
    shots, style = pack["shots"], pack["direction"]
    if style.get("voices") is not False:
        raise ValueError("Expected an instrumental timeline")
    first = 1
    for shot in shots:
        if shot["first"] != first or first + shot["frames"] - 1 != shot["last"] or shot["frames"] < 1:
            raise ValueError("Shot discontinuity")
        first = shot["last"] + 1
    manifest = dict(name=name, fps=30, samples=16, resolution=[1280, 720], frames=first-1,
                    vram_mib=vram, reels=[])
    dest.parent.mkdir(exist_ok=True, parents=True)
    scripts = Path(__file__).resolve().parents[2] / "scripts/production_release"
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "release"
        runtime = folder / "runtime"
        runtime.mkdir(parents=True)
        for file in ("quality.py", "telemetry.py", "deliver.py"):
            shutil.copyfile(Path(__file__).with_name(file), runtime / file)
        shutil.copyfile(scripts / "start.ps1", runtime / "start.ps1")
        for stem in ("RENDER", "STOP", "CHECK"):
            shutil.copyfile(scripts / (stem + ".cmd"), folder / f"{stem}_{name.split('_')[0]}.cmd")
        start = 1
        for i, (low, high) in enumerate(style["reels"], 1):
            if not start == low <= high <= len(shots):
                raise ValueError("Shot range missing or repeated")
            file = folder / f"reel_{i:02}.blend"
            shutil.copyfile(source / file.name, file)
            manifest["reels"].append(dict(first=shots[low-1]["first"], last=shots[high-1]["last"],
                                          sha256=quality.digest(file)))
            start = high + 1
        for leaf in ("mix.wav", "subtitles.srt", "subtitles.ass"):
            file = folder / leaf
            shutil.copyfile(mix if leaf == "mix.wav" else source / leaf, file)
            manifest[leaf] = quality.digest(file)
        deliver.write(folder / "release.json", manifest)
        deliver.verify(folder)
        folder.rename(dest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("mix", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("name")
    parser.add_argument("--vram", type=int, default=0, help="known VRAM capacity, MiB")
    print(package(**vars(parser.parse_args())))
