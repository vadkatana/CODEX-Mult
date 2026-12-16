"""Validate and encode a complete rehearsal sequence, including its shared mix."""

import argparse, json, wave
from pathlib import Path
from .review import run, probe
from .preview import MAX_FRAMES, valid


def validate(folder, wav):
    meta = json.loads((folder / "source.json").read_text())
    n = meta["last"]
    if meta["first"] != 1 or type(n) is not int or not 1 <= n <= MAX_FRAMES:
        raise ValueError("Invalid rehearsal length")
    if {p.name for p in folder.glob("*.png")} != {f"{i:04d}.png" for i in range(1, n + 1)}:
        raise ValueError("The PNG sequence must be complete")
    for index in range(1, n + 1):
        frame = folder / f"{index:04d}.png"
        if not valid(frame, meta["width"], meta["height"]):
            raise ValueError(f"Corrupt or mismatched PNG at frame {index}")
    with wave.open(str(wav), "rb") as sound:
        if (sound.getframerate(), sound.getnframes(), sound.getnchannels()) != (48000, n * 1600, 2):
            raise ValueError("Need a 48 kHz stereo mix of the exact duration")
        remaining = n * 1600
        while remaining:
            count = min(48000, remaining)
            if len(sound.readframes(count)) != count * 2 * sound.getsampwidth():
                raise ValueError("Truncated mix")
            remaining -= count
    return n, meta["width"], meta["height"]


def encode(folder, wav, out, reference=None):
    n, w, h = validate(folder, wav)
    args = ["-framerate", "30", "-start_number", "1", "-i"]
    video = [*args, folder / "%04d.png"]
    if reference:
        if validate(reference, wav) != (n, w, h):
            raise ValueError("Different duration or size")
        video = [*args, reference / "%04d.png", *video]
        w *= 2
    video += ["-i", wav]
    if reference:
        video += ["-filter_complex", "[0:v][1:v]hstack=inputs=2[v]", "-map", "[v]", "-map", "2:a"]
    run(
        *video,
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
        out,
    )
    return probe(out, n, w, h)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("mix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--before", type=Path)
    args = parser.parse_args()
    print(encode(args.folder, args.mix, args.output, args.before))
