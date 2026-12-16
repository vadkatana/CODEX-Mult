"""Offline timed boards and shot exports from ONE continuous short rehearsal."""

from pathlib import Path
import argparse
import json
import wave
from .delivery import validate
from .review import run, probe
from .preview import valid


def boundaries(cuts, total):
    """Validate inclusive local frame windows. Never round a fractional cut."""
    expected = 1
    if type(total) is not int or not 1 <= total <= 900:
        raise ValueError("Expected 1..900 frames")
    for first, last in cuts:
        if type(first) is not int or type(last) is not int or first != expected or last < first:
            raise ValueError("Shot ranges must be contiguous")
        expected = last + 1
    if expected != total + 1:
        raise ValueError("Shot ranges must cover the whole timeline")
    return cuts


def shots(frames, mix, output, cuts):
    n, width, height = validate(frames, mix)
    boundaries(cuts, n)
    output.mkdir(exist_ok=True, parents=True)
    records = []
    for i, (first, last) in enumerate(cuts, 1):
        count = last - first + 1
        path = output / f"{i:02}.mp4"
        run(
            "-framerate",
            "30",
            "-start_number",
            str(first),
            "-i",
            frames / "%04d.png",
            "-ss",
            str((first - 1) / 30),
            "-i",
            mix,
            "-t",
            str(count / 30),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            path,
        )
        records.append(
            dict(path=path.name, first=first, last=last, sha256=probe(path, count, width, height))
        )
    return records


def boards(folder, mix, out):
    info = json.loads((folder / "source.json").read_text())
    width, height = info["width"], info["height"]
    n = info["last"]
    if (info["first"], width, height, info["samples"]) != (1, 640, 360, 1) or not 1 <= n <= 900:
        raise ValueError("Expected boards")
    with wave.open(str(mix), "rb") as stream:
        if (stream.getnframes(), stream.getframerate(), stream.getnchannels()) != (1600 * n, 48000, 2):
            raise ValueError("Mix does not match the boards")
    for f in range(1, n + 1, 5):
        if not valid(folder / f"{f:04d}.png", width, height):
            raise ValueError(f"Bad board at {f}")
    # One held drawing per five ticks. The preview is a separate, unsampled source.
    import tempfile, shutil

    with tempfile.TemporaryDirectory(dir=folder) as temp:
        for i, f in enumerate(range(1, n + 1, 5), 1):
            shutil.copyfile(folder / f"{f:04d}.png", Path(temp) / f"{i:04d}.png")
        run(
            "-framerate",
            "6",
            "-start_number",
            "1",
            "-i",
            Path(temp) / "%04d.png",
            "-i",
            mix,
            "-vf",
            "fps=30,tpad=stop_mode=clone:stop=5",
            "-t",
            str(n / 30),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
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
            out,
        )
    return probe(out, n, width, height)


def exposures(cuts, selected, total):
    """Return (source frame, held frames). Never carry a pose over a cut."""
    boundaries(cuts, total)
    if any(type(f) is not int or not 1 <= f <= total for f in selected):
        raise ValueError("Invalid source frame")
    ids = sorted(set(selected))
    if not {first for first, _ in cuts}.issubset(ids):
        raise ValueError("Require a fresh pose at every cut")
    return [(f, stop - f) for f, stop in zip(ids, ids[1:] + [total + 1])]


def animatic(folder, mix, out, cuts, selected):
    """Timed held poses from a single six-digit Production quality cache. No interpolation."""
    import tempfile

    source = json.loads((folder / "source.json").read_text())
    if source["fps"] != 30 or source["size"] != [1280, 720] or not source["source"]:
        raise ValueError("Expected 720p30 production cache")
    if not cuts:
        raise ValueError("Missing timeline")
    total = cuts[-1][1]
    holds = exposures(cuts, selected, total)
    with wave.open(str(mix), "rb") as stream:
        if (stream.getnframes(), stream.getframerate(), stream.getnchannels()) != (1600 * total, 48000, 2):
            raise ValueError("Audio must be stereo 48 kHz at exactly 1600 samples per frame")
    for frame, _ in holds:
        if not valid(folder / f"{frame:06}.png", 1280, 720):
            raise ValueError(f"Bad pose at {frame}")
    # Timestamp at the native frame rate. A repeated last entry closes the final exposure.
    with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
        cue = Path(temp) / "held.ffconcat"
        lines = ["ffconcat version 1.0"]
        for frame, count in holds + [(holds[-1][0], 0)]:
            path = (folder / f"{frame:06}.png").resolve().as_posix().replace("'", "'\\''")
            lines.extend([f"file '{path}'", "option framerate 30", f"duration {count / 30:.9f}"])
        cue.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run(
            "-f", "concat", "-safe", "0", "-i", cue, "-i", mix,
            "-vf", "fps=30,scale=640:360", "-t", str(total / 30),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "16",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            "-metadata", "title=Timing animatic - held poses", out,
        )
    return dict(sha256=probe(out, total, 640), source=source["source"], holds=holds)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("audio", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--cuts", type=Path, help="File containing an array of [first,last] pairs")
    cli.add_argument("--poses", type=Path, help="JSON array of absolute frame IDs for a timing animatic")
    args = cli.parse_args()
    if args.poses:
        if not args.cuts:
            cli.error("--poses requires --cuts")
        result = animatic(
            args.source, args.audio, args.destination,
            json.loads(args.cuts.read_text()), json.loads(args.poses.read_text())
        )
        print(json.dumps(result))
        raise SystemExit(0)
    if args.cuts:
        print(
            json.dumps(
                shots(args.source, args.audio, args.destination, json.loads(args.cuts.read_text())),
                indent=2,
            )
        )
    else:
        print(boards(args.source, args.audio, args.destination))
