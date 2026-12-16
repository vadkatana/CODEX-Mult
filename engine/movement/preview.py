"""One serial Eevee process. Resume complete PNGs or request a window for inspection."""

from pathlib import Path
import os, shutil, sys, time, json
import struct, zlib


def valid(path, width, height):
    try:
        if path.stat().st_size < 67:
            return False
        with path.open("rb") as fp:
            if fp.read(8) != b"\x89PNG\r\n\x1a\n":
                return False
            header = body = False
            while True:
                n, tag = struct.unpack(">I4s", fp.read(8))
                if n > 64 * 1024**2:
                    return False
                data = fp.read(n)
                if zlib.crc32(tag + data) != struct.unpack(">I", fp.read(4))[0]:
                    return False
                if not header:
                    if tag != b"IHDR" or n != 13 or struct.unpack(">II", data[:8]) != (width, height):
                        return False
                    header = True
                elif tag == b"IHDR":
                    return False
                if tag == b"IDAT" and n:
                    body = True
                if tag == b"IEND":
                    return body and not n and not fp.read(1)
    except (OSError, struct.error):
        return False


def run(scene, folder, profile, frames):
    import bpy
    import hashlib

    w, h, samples = {"draft": (640, 360, 3), "ultra": (1280, 720, 16)}[profile]
    folder.mkdir(exist_ok=True, parents=True)
    identity = json.dumps(
        dict(
            scene=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
            width=w,
            height=h,
            samples=samples,
            first=scene.frame_start,
            last=scene.frame_end,
        )
    )
    metadata = folder / "source.json"
    if metadata.exists():
        if metadata.read_text() != identity:
            raise ValueError("Choose a new revision folder")
    elif any(folder.glob("*.png")):
        raise ValueError("Unidentified sequence")
    else:
        metadata.write_text(identity)
    if not 1 <= scene.frame_end <= 450 or scene.frame_start != 1:
        raise ValueError("Expected a 1-based test clip up to 450 frames")
    if scene.render.fps / scene.render.fps_base != 30:
        raise ValueError("Expected 30 FPS")
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.use_sequencer = False
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 11
    scene.eevee.taa_render_samples = samples
    if profile == "draft":
        r.use_motion_blur = False
        r.use_simplify = True
        r.simplify_subdivision_render = 1
    frames = frames or range(scene.frame_start, scene.frame_end + 1)
    if not all(scene.frame_start <= f <= scene.frame_end for f in frames):
        raise ValueError("Shot outside timeline")
    flag = os.getenv("TF_PRESSURE")
    missing = []
    for f in frames:
        p = folder / f"{f:04d}.png"
        if valid(p, w, h):
            continue
        if p.exists():
            p.rename(folder / f"{p.name}.invalid-{time.time_ns()}")
        missing.append(f)
    if not missing:
        return
    # Keep one depsgraph and one shader cache for continuous ranges.
    from itertools import groupby

    stamps = {}

    def guard(sc, *args):
        if (
            (folder / "STOP").exists()
            or (flag and Path(flag).exists())
            or shutil.disk_usage(folder).free < 3 * 1024**3
        ):
            print("Stop requested between frames", flush=True)
            os._exit(2)
        stamps[sc.frame_current] = time.monotonic()

    def commit(sc, *args):
        f = sc.frame_current
        tmp = folder / f".partial{f:04d}.png"
        if not valid(tmp, w, h):
            print("PNG validation failed", tmp, flush=True)
            os._exit(3)
        tmp.rename(folder / f"{f:04d}.png")
        with (folder / "timing.csv").open("a") as fp:
            fp.write(f"{f},{time.monotonic() - stamps[f]:.4f}\n")

    r.filepath = str(folder / ".partial")
    r.use_overwrite = True
    r.use_file_extension = True
    bpy.app.handlers.render_pre.append(guard)
    bpy.app.handlers.render_write.append(commit)
    try:
        for _, group in groupby(enumerate(sorted(set(missing))), key=lambda pair: pair[1] - pair[0]):
            segment = [f for _, f in group]
            scene.frame_start, scene.frame_end = segment[0], segment[-1]
            scene.frame_step = 1
            bpy.ops.render.render(animation=True)
            if not all(valid(folder / f"{f:04d}.png", w, h) for f in segment):
                raise IOError("Incomplete segment")
    finally:
        bpy.app.handlers.render_pre.remove(guard)
        bpy.app.handlers.render_write.remove(commit)


if __name__ == "__main__":
    import bpy

    out, mode, *chosen = sys.argv[sys.argv.index("--") + 1 :]
    run(bpy.context.scene, Path(out).resolve(), mode, [int(f) for f in chosen])
