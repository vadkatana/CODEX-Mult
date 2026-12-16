"""Bounded offline renders of a prepared, packed scene in Blender 5.2."""

from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import time
import zlib

SAMPLES = (8, 16, 32, 64)
PROFILES = {"standard": 8, "ultra": 16}
SIZE = 1280, 720


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def valid(path, size=SIZE):
    """Check all chunk CRCs, dimensions and a complete RGB/RGBA scanline stream."""
    if not path.is_file() or path.is_symlink() or not 54 <= path.stat().st_size <= 16_777_216:
        return False
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    i, raw, stride = 8, bytearray(), None
    while i + 12 <= len(data):
        length = int.from_bytes(data[i : i + 4], "big")
        end = i + length + 8
        if end + 4 > len(data):
            return False
        chunk = data[i + 4 : end]
        if zlib.crc32(chunk) != int.from_bytes(data[end : end + 4], "big"):
            return False
        kind = chunk[:4]
        if i == 8 and kind != b"IHDR":
            return False
        i = end + 4
        if kind == b"IHDR":
            if stride or length != 13:
                return False
            w, h, depth, mode, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk[4:])
            if (w, h) != size or mode not in (2, 6) or depth != 8 or comp or filt or interlace:
                return False
            stride = (4 if mode == 6 else 3) * w + 1
        elif kind == b"IDAT":
            raw.extend(chunk[4:])
        elif kind == b"IEND":
            if length or i != len(data) or not stride:
                return False
            decoder = zlib.decompressobj()
            try:
                lines = decoder.decompress(raw, stride * size[1] + 1)
            except zlib.error:
                return False
            return (
                decoder.eof
                and not decoder.unused_data
                and len(lines) == stride * size[1]
                and all(k <= 4 for k in lines[::stride])
            )
    return False


def frames(spec, first, last):
    ids = []
    for span in spec.split(","):
        low, _, high = span.partition("-")
        start, stop = int(low), int(high or low)
        if not first <= start <= stop <= last or len(ids) + stop - start >= 900:
            raise ValueError("Choose an explicit window of at most 900 frames")
        ids.extend(range(start, stop + 1))
    return list(dict.fromkeys(ids))


def guard(out):
    if os.name == "nt":
        if __package__:
            from .telemetry import memory
        else:
            from telemetry import memory
        available = memory()[1]
        if available is not None and available < 1536:
            raise RuntimeError("Less than 1.5 GiB RAM available")
    flag = os.environ.get("TF_PRESSURE")
    if flag and Path(flag).exists():
        raise RuntimeError("Resource limit: " + Path(flag).read_text(encoding="utf-8") + ". Check telemetry.")
    if shutil.disk_usage(out).free < 2 * 1024**3:
        raise OSError("Less than 2 GiB free on the output drive")


def prepare(folder, fingerprint):
    folder.mkdir(exist_ok=True, parents=True)
    file = folder / "source.json"
    if file.exists():
        if json.loads(file.read_text()) != fingerprint:
            raise ValueError("Use a new output directory for a changed scene")
    else:
        if any(folder.iterdir()):
            raise ValueError("Refusing to reuse an unidentified folder")
        with file.open("x") as out:
            json.dump(fingerprint, out, sort_keys=True)


def render(scene, folder, frame, spp, force):
    path = folder / f"{frame:06}.png"
    if not force and valid(path):
        return
    guard(folder)
    import bpy

    tmp = folder / f"pending-{os.getpid()}.png"
    scene.eevee.taa_render_samples = spp
    start = time.time()
    scene.frame_set(frame)
    ready = time.time()
    scene.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    if not valid(tmp):
        raise ValueError("Incomplete frame " + str(tmp))
    if path.exists():
        history = folder / "history"
        history.mkdir(exist_ok=True)
        shutil.copyfile(path, history / f"{path.stem}-{time.time_ns()}.png")
    os.replace(tmp, path)
    end = time.time()
    row = dict(frame=frame, samples=spp, start=start, end=end, pose=ready - start, seconds=end - start)
    with (folder / "times.jsonl").open("a") as log:
        print(json.dumps(row), file=log)
    print("FRAME", frame, spp, round(end - start, 3), flush=True)


def main(argv):
    import bpy
    import gpu

    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("profile", choices=[*PROFILES, "compare"])
    cli.add_argument("frames")
    cli.add_argument("--redo", action="store_true")
    cli.add_argument("--cancel", type=Path)
    args = cli.parse_args(argv)
    src, dest = args.source.resolve(strict=True), args.out.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    guard(dest)
    start = time.perf_counter()
    options = {"use_scripts": False} if "--disable-autoexec" in sys.argv else {}
    bpy.ops.wm.open_mainfile(filepath=str(src), **options)
    scene = bpy.context.scene
    r = scene.render
    if (
        r.engine != "BLENDER_EEVEE"
        or (r.resolution_x, r.resolution_y) != SIZE
        or r.resolution_percentage != 100
        or r.pixel_aspect_x != r.pixel_aspect_y
        or r.fps != 30
        or r.fps_base != 1
    ):
        raise ValueError("Expected native 720p30 EEVEE")
    if bpy.data.libraries or any(
        i.users and i.source == "FILE" and not i.packed_file for i in bpy.data.images
    ):
        raise ValueError("Pack and localize source data before using this cache")
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.use_file_extension = True
    r.threads_mode = "AUTO"
    r.use_persistent_data = True
    r.use_border = False
    r.use_sequencer = False
    ids = frames(args.frames, scene.frame_start, scene.frame_end)
    gpu.init()
    meta = dict(
        source=digest(src),
        blender=bpy.app.version_string,
        gpu=gpu.platform.renderer_get(),
        backend=gpu.platform.backend_type_get(),
        size=list(SIZE),
        fps=30,
    )
    print("PREP", time.perf_counter() - start, meta, flush=True)
    compare = args.profile == "compare"
    samples = SAMPLES if compare else (PROFILES[args.profile],)
    targets = {}
    for spp in samples:
        target = dest / (f"s{spp}" if compare else args.profile)
        prepare(target, dict(**meta, samples=spp))
        targets[spp] = target
    cancel = args.cancel or dest / "cancel"
    if compare and not cancel.exists():
        prepare(dest / "warmup", dict(**meta, samples=8))
        render(scene, dest / "warmup", ids[0], 8, True)
    for i, frame in enumerate(ids):
        for spp in samples if i % 2 == 0 else samples[::-1]:
            if cancel.exists():
                print("Stopped between frames")
                return
            render(scene, targets[spp], frame, spp, args.redo)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main(sys.argv[sys.argv.index("--") + 1 :])
