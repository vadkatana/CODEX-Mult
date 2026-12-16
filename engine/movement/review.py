"""Make blind-compatible 1x pairs with the same foley, framing and frame count."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import wave
from engine.production import arrange, interaction

BIN = Path(__file__).resolve().parents[2] / "tools/bin"
ORDER = ("walk", "brake", "exchange", "impact", "flight")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify(before, after):
    for key in ("camera", "frames"):
        if before[key] != after[key]:
            raise ValueError(f"Mismatched {key}")
    if set(before["shoes"]) != set(after["shoes"]):
        raise ValueError("Different roles")


def score(test, data):
    n = len(data["frames"])
    cues = []

    def cue(frame, kind, hz, level, length=10, pan=0):
        bus = "steps" if kind in ("shoe", "scrape") else "impacts"
        cues.append([bus, kind, frame, min(n - frame + 1, length), hz, level, pan])

    if test in ("walk", "brake"):
        interval, count = (16.4, 5) if test == "walk" else (10.6, 6)
        for i in range(1, count + 1):
            cue(round(i * interval), "shoe", 92 + 9 * (i % 2), 0.34 + 0.055 * (i % 2), 9, (-1) ** i * 0.14)
        if test == "brake":
            cue(49, "scrape", 87, 0.31, 13)
            cue(72, "cloth", 149, 0.26, 8, 0.35)
    else:
        for f, label in data["events"]:
            if label in ("Parry", "Contact", "Counter", "Duck"):
                cue(f - 6, "rush", 157, 0.20, 9)
            if label in ("Counter", "Contact"):
                cue(f, "cloth", 107, 0.45)
                cue(f, "drop", 64, 0.73 if test == "impact" else 0.58)
            elif label in ("Ground", "Land"):
                cue(f, "drop", 71, 0.78, 18)
                cue(f + 1, "scrape", 85, 0.19, 11)
            elif label in ("Bank", "Redirect", "Takeoff"):
                cue(f - 8, "rush", 74, 0.28, 23)
        if test == "flight":
            cue(24, "shoe", 81, 0.45)
    row = dict(first=1, frames=n, staging={"contacts": data["performance"]["contacts"]})
    cues.extend(interaction.sound_cues([row]))
    return dict(frames=n, cues=cues, seed=712)


def run(*args):
    subprocess.run([BIN / "ffmpeg", "-n", "-v", "error", "-xerror", *args], check=True)


def probe(path, n, width, height=360):
    result = json.loads(
        subprocess.check_output(
            [BIN / "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", path]
        )
    )
    video, audio = result["streams"]
    if (
        video["codec_name"],
        int(video["nb_read_frames"]),
        video["avg_frame_rate"],
        video["width"],
        video["height"],
    ) != ("h264", n, "30/1", width, height):
        raise ValueError(f"Bad picture {path}")
    if (
        audio["codec_name"] != "aac"
        or abs(float(audio["duration"]) - n / 30) > 0.002
        or any(float(s["start_time"]) != 0 for s in (video, audio))
    ):
        raise ValueError(f"Bad audio alignment {path}")
    run("-i", path, "-f", "null", "-")
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def export(before, after, output):
    output.mkdir(parents=True, exist_ok=False)
    clips = []
    report = {}
    for test in ORDER:
        dest = output / test
        dest.mkdir()
        sources = (before, after)
        results = [
            read(folder.parent / "measurements" / folder.name / (test + ".json")) for folder in sources
        ]
        verify(*results)
        data = [read(folder / (test + ".json")) for folder in sources]
        if data[0]["events"] != data[1]["events"]:
            raise ValueError("Events changed")
        config = score(test, data[1])
        n = config["frames"]
        if n != results[0]["frames"]:
            raise ValueError("Incorrect timing")
        arrange.arrange(config, dest / "audio")
        wav = dest / "audio/mix.wav"
        with wave.open(str(wav), "rb") as sound:
            if sound.getnframes() != n * arrange.SPF or sound.getframerate() != arrange.RATE:
                raise ValueError("Incorrect sample count")
        hashes = {}
        for folder, audit, label in zip(sources, results, ["before", "after"]):
            clip = dest / (label + ".mp4")
            with (folder / (test + ".blend")).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != audit["sha256"]:
                    raise ValueError("Scene changed after audit")
            frames = folder / test
            if {p.name for p in frames.glob("*.png")} != {f"{i:04d}.png" for i in range(1, n + 1)}:
                raise ValueError("Missing or extra PNG")
            run(
                "-framerate",
                "30",
                "-start_number",
                "1",
                "-i",
                frames / "%04d.png",
                "-i",
                wav,
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "14",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                clip,
            )
            hashes[label] = probe(clip, n, 640)
            clips.extend(["-i", clip])
        report[test] = dict(score=config, clips=hashes, inputs=results)
        print(test, n, hashes["after"][:10], flush=True)

    graph = []
    for i, name in enumerate(ORDER):
        graph.append(f"[{2 * i}:v][{2 * i + 1}:v]hstack=inputs=2[v{i}]")
        graph.append(
            f"[{2 * i}:a]atrim=end_sample={report[name]['score']['frames'] * arrange.SPF},asetpts=PTS-STARTPTS[a{i}]"
        )
    graph.append("".join(f"[v{i}][a{i}]" for i in range(len(ORDER))) + f"concat=n={len(ORDER)}:v=1:a=1[v][a]")
    reel = output / "BEFORE_AFTER.mp4"
    run(
        *clips,
        "-filter_complex",
        ";".join(graph),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        reel,
    )
    total = sum(item["score"]["frames"] for item in report.values())
    report["reel"] = probe(reel, total, 1280)
    (output / "review.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("before", "after", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    export(args.before, args.after, args.output)
