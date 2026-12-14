"""Assemble a review cut from verified, already rendered windows of one release."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from . import deliver, quality


def timeline(windows, total):
    """Use 1-based inclusive intervals. Map image PTS back to source time for ASS."""
    size, previous = 0, 0
    pts, edits, audio = ["N"], [], []
    for i, (start, end) in enumerate(windows):
        deliver.require(previous < start <= end <= total, "Choose ordered, disjoint ranges")
        length = end - start + 1
        size += length
        deliver.require(size <= 900 and i < 32, "Preview limit is 900 frames and 32 windows")
        gap = start - previous - 1
        pts.append(f"{gap}*gte(N\\,{size-length})")
        edits.append((start, end))
        previous = end
        a, b = (start-1)*deliver.SPF, end*deliver.SPF
        fade = min(480, (b-a)//4)
        audio.append(f"[1:a]atrim=start_sample={a}:end_sample={b},asetpts=N/SR/TB,"
                     f"afade=in:ss=0:ns={fade},afade=out:ss={b-a-fade}:ns={fade}[a{i}];")
    deliver.require(size, "Empty cut")
    sound = "".join(audio) + "".join(f"[a{i}]" for i in range(len(edits)))
    sound += f"concat=n={len(edits)}:v=0:a=1[mix]"
    return edits, size, "+".join(pts), sound


def assemble(root, destination, windows, ff="ffmpeg", probe="ffprobe"):
    root = root.resolve(strict=True)
    destination = destination.resolve()
    deliver.require(destination.suffix.lower() == ".mp4" and not destination.exists(),
                    "Choose a new MP4 path")
    manifest = deliver.verify(root)
    out = deliver.output_dir(root)
    edits, count, pts, sound = timeline(windows, manifest["frames"])
    images, checked = [], set()
    for a, b in edits:
        for n in range(a, b + 1):
            i = next(i for i, row in enumerate(manifest["reels"], 1) if n <= row["last"])
            folder = out / f"part_{i:02}" / "ultra"
            if i not in checked:
                meta = json.loads((folder / "source.json").read_text(encoding="utf-8"))
                deliver.require(meta["source"] == manifest["reels"][i-1]["sha256"]
                                and meta["samples"] == manifest["samples"]
                                and meta["size"] == manifest["resolution"] and meta["fps"] == deliver.FPS,
                                f"Unexpected cache in part {i:02}")
                checked.add(i)
            image = folder / f"{n:06}.png"
            deliver.require(quality.valid(image), f"Missing or incomplete frame {n}")
            images.append(image)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        target = Path(temp) / "preview.mp4"
        filters = f"setpts={pts},ass=filename=subtitles.ass,setpts=N,scale=out_color_matrix=bt709,format=yuv420p"
        args = [ff, "-v", "error", "-xerror", "-nostdin", "-f", "image2pipe", "-framerate", str(deliver.FPS),
                "-c:v", "png", "-i", "pipe:0", "-i", "mix.wav", "-filter_complex", sound,
                "-map", "0:v", "-map", "[mix]", "-vf", filters, "-r", str(deliver.FPS), "-fps_mode", "cfr",
                "-c:v", "libx264", "-threads", "3", "-crf", "15", "-colorspace", "bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k",
                "-movflags", "+faststart", target]
        with subprocess.Popen(args, cwd=root, stdin=subprocess.PIPE) as proc:
            with proc.stdin as stream:
                for image in images:
                    stream.write(image.read_bytes())
            deliver.require(proc.wait() == 0, "Preview encoder failed")
        deliver.probe_movie(probe, target, count)
        target.rename(destination)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("movie", type=Path)
    parser.add_argument("ranges", nargs="+", help="First-last inclusive, in chronological order")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    cli = parser.parse_args()
    clips = [tuple(map(int, span.split("-"))) for span in cli.ranges]
    print("Verified frames:", assemble(cli.release, cli.movie, clips, cli.ffmpeg, cli.ffprobe))
