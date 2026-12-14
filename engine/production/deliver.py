"""Offline release worker. Consumes a finite list of packed, numbered Eevee reels."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import wave

if __package__:
    from . import quality
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import quality

FPS = 30
SPF = 48000 // FPS
BIN = Path(__file__).resolve().parent


def require(test, message):
    if not test:
        raise ValueError(message)


def write(path, data):
    tmp = path.with_suffix(".pending.json")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


@contextmanager
def lock(folder):
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "renderer.lock").open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verify(root):
    manifest = json.loads((root / "release.json").read_text(encoding="utf-8-sig"))
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", manifest["name"]), "Invalid release name")
    require(manifest["reels"] and manifest["fps"] == FPS and manifest["samples"] == 16
            and manifest["resolution"] == [1280, 720], "Expected ULTRA 720p30")
    first = 1
    for index, row in enumerate(manifest["reels"], 1):
        scene = root / f"reel_{index:02}.blend"
        require(scene.is_file() and not scene.is_symlink() and quality.digest(scene) == row["sha256"],
                "Scene missing or changed: " + scene.name)
        require(type(row["first"]) is int and type(row["last"]) is int
                and row["first"] == first <= row["last"], "Reel discontinuity")
        first = row["last"] + 1
    require(first - 1 == manifest["frames"], "Invalid duration")
    for item in ("mix.wav", "subtitles.ass", "subtitles.srt"):
        path = root / item
        require(not path.is_symlink() and quality.digest(path) == manifest[item], "Changed " + item)
    with wave.open(str(root / "mix.wav")) as audio:
        require(audio.getparams()[:4] == (2, 2, 48000, (first-1)*SPF), "Audio timeline mismatch")
    return manifest


def probe_movie(probe, path, count):
    args = [probe, "-v", "error", "-count_frames", "-show_streams", "-of", "json", path]
    streams = json.loads(subprocess.check_output(args))["streams"]
    require(len(streams) == 2, "Expected picture and instrumental mix")
    v, a = streams
    require((v["codec_name"], v["width"], v["height"], v["avg_frame_rate"],
             int(v["nb_read_frames"])) == ("h264", 1280, 720, "30/1", count), "Invalid video track")
    require(a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000
            and abs(float(a["duration"]) - count/FPS) < .04, "Invalid audio track")


def encode(ff, probe, root, destination, images, first, last, captioned):
    """Feed consecutive PNGs once, without an intermediate encode or frame interpolation."""
    count = last - first + 1
    if destination.exists():
        try:
            probe_movie(probe, destination, count)
            return
        except (subprocess.CalledProcessError, ValueError, KeyError):
            destination.rename(destination.with_suffix(f".damaged-{time.time_ns()}.mp4"))
    tmp = destination.with_suffix(".pending.mp4")
    filters = ["scale=out_color_matrix=bt709", "format=yuv420p"]
    if captioned:
        filters += [f"setpts=PTS+{first-1}", "ass=filename=subtitles.ass", "setpts=PTS-STARTPTS"]
    args = [ff, "-y", "-v", "error", "-xerror", "-nostdin", "-f", "image2pipe", "-framerate", "30",
            "-c:v", "png", "-i", "pipe:0", "-i", "mix.wav", "-map", "0:v", "-map", "1:a",
            "-vf", ",".join(filters), "-af", f"atrim=start_sample={(first-1)*SPF}:end_sample={last*SPF},asetpts=N/SR/TB",
            "-r", "30", "-fps_mode", "cfr", "-c:v", "libx264", "-threads", "3", "-crf", "15", "-preset", "medium",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", tmp]
    print("H.264", destination.name, flush=True)
    process = subprocess.Popen(args, cwd=root, stdin=subprocess.PIPE)
    try:
        with process.stdin as pipe:
            for n in range(first, last+1):
                if (root / "STOP").exists():
                    raise InterruptedError("Stopped before encoding frame " + str(n))
                path = images[n]
                require(quality.valid(path), f"Invalid frame {n}")
                pipe.write(path.read_bytes())
        require(process.wait() == 0, "Encoder failed")
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait()
    probe_movie(probe, tmp, count)
    os.replace(tmp, destination)


def preflight(root, ff, probe):
    # Exercise the installed encoder, libass and ffprobe before a long render.
    import tempfile
    with tempfile.TemporaryDirectory(dir=root) as work:
        clip = Path(work) / "check.mp4"
        subprocess.run([ff, "-v", "error", "-xerror", "-nostdin",
                        "-f", "lavfi", "-i", "color=s=1280x720:r=30:d=0.2",
                        "-i", "mix.wav", "-t", "0.2", "-vf", "ass=filename=subtitles.ass",
                        "-c:v", "libx264", "-threads", "2", "-c:a", "aac", clip],
                       cwd=root, check=True)
        probe_movie(probe, clip, 6)


def output_dir(root):
    return root / "output" / quality.digest(root / "release.json")[:16]


def frame_inventory(root, manifest):
    """Read-only check of the current release, including a stopped render."""
    out = output_dir(root)
    missing, damaged, verified = [], [], 0
    for i, reel in enumerate(manifest["reels"], 1):
        folder = out / f"part_{i:02}" / "ultra"
        source = folder / "source.json"
        if source.exists():
            meta = json.loads(source.read_text(encoding="utf-8"))
            require(meta["source"] == reel["sha256"] and meta["samples"] == manifest["samples"]
                    and meta["size"] == manifest["resolution"] and meta["fps"] == FPS,
                    f"Mismatched cache in part {i:02}")
        for n in range(reel["first"], reel["last"] + 1):
            path = folder / f"{n:06}.png"
            if not path.exists():
                missing.append(n)
            elif not source.is_file() or not quality.valid(path):
                damaged.append(n)
            else:
                verified += 1
    return verified, missing, damaged


def render(root, manifest, blender, ff, probe, budget):
    out = output_dir(root)
    out.mkdir(exist_ok=True, parents=True)
    quality.guard(out)
    cancel = root / "STOP"
    completed = []
    state = out / "progress.json"
    images = {}
    meta = dict(frames=manifest["frames"], verified_parts=completed, verified_frames=0)
    print("Output:", out, flush=True)
    for i, row in enumerate(manifest["reels"], 1):
        first, last = row["first"], row["last"]
        src = root / f"reel_{i:02}.blend"
        parent = out / f"part_{i:02}"
        parent.mkdir(exist_ok=True)
        folder = parent / "ultra"
        meta.update(part=i, stage="ULTRA", frame_start=first, frame_end=last)
        write(state, meta)
        for lo in range(first, last+1, 900):
            hi = min(last, lo+899)
            print(f"Part {i:02} | {lo}-{hi} / {manifest['frames']}", flush=True)
            quality.guard(parent)
            if cancel.exists():
                raise InterruptedError("Stopped")
            cmd = [blender, "-b", "-t", "0", "--factory-startup", "--disable-autoexec",
                   "--python-exit-code", "1", "-P", BIN / "quality.py", "--", src, parent, "ultra",
                   f"{lo}-{hi}", "--cancel", cancel]
            if os.name == "nt":
                if __package__:
                    from . import telemetry
                else:
                    import telemetry
                log = parent / f"resources-{time.time_ns()}.csv"
                require(telemetry.observe(log, cmd, budget) == 0, "See Blender/telemetry logs")
            else:
                subprocess.run(cmd, check=True)
            if cancel.exists():
                raise InterruptedError("Stopped after current frame")
            fingerprint = json.loads((folder / "source.json").read_text())
            require(fingerprint["source"] == row["sha256"] and fingerprint["samples"] == 16,
                    "Unexpected frame provenance")
            for n in range(lo, hi+1):
                path = folder / f"{n:06}.png"
                require(quality.valid(path), "Incomplete frame " + str(n))
                images[n] = path
            meta.update(verified_frames=len(images))
            write(state, meta)
        encode(ff, probe, root, out / f"PART_{i:02}.mp4", images, first, last, True)
        completed.append(i)
        write(state, meta)
    name = manifest["name"]
    for label in ("CLEAN", "ULTRA"):
        meta.update(stage=label)
        write(state, meta)
        encode(ff, probe, root, out / f"{name}_{label}.mp4", images, 1, manifest["frames"], label == "ULTRA")
    meta.update(stage="verified")
    write(state, meta)
    print("Verified movies:", out, flush=True)
    if os.name == "nt" and not os.getenv("TF_NO_EXPLORER"):
        os.startfile(str(out))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--blender")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--vram", type=int, default=0)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--check-frames", action="store_true")
    args = parser.parse_args()
    root = args.folder.resolve(strict=True)
    manifest = verify(root)
    print("Verified package:", manifest["frames"], "frames", flush=True)
    if args.verify:
        return
    if args.check_frames:
        preflight(root, args.ffmpeg, args.ffprobe)
        count, missing, damaged = frame_inventory(root, manifest)
        print(f"Verified PNG: {count} | Missing: {len(missing)} | Invalid: {len(damaged)}")
        for label, numbers in (("Missing", missing), ("Invalid", damaged)):
            if numbers:
                print(label, "(first 20):", *numbers[:20])
        if damaged:
            raise SystemExit(3)
        if missing:
            print("Incomplete. Run RENDER to produce the remaining frames.")
        return
    require(args.blender and Path(args.blender).is_file(), "Missing Blender")
    project = args.project.resolve(strict=True) if args.project else root
    with lock(project / "projects/.studio"):
        cancel = root / "STOP"
        if cancel.exists():
            cancel.rename(root / f"stopped-{time.time_ns()}")
        preflight(root, args.ffmpeg, args.ffprobe)
        render(root, manifest, args.blender, args.ffmpeg, args.ffprobe, args.vram)


if __name__ == "__main__":
    try:
        main()
    except InterruptedError as error:
        print(error)
        sys.exit(2)
