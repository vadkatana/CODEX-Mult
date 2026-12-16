"""One serial Eevee process. Resume complete PNGs or request a window for inspection."""

from pathlib import Path
import os, shutil, sys, time, json
import struct, zlib


MAX_FRAMES = 9999  # Four-digit sequence shared with the existing encoder.


def segments(frames, limit=120):
    """Deduplicate frame IDs and cap each continuous call to Blender."""
    if type(limit) is not int or limit < 1:
        raise ValueError("Invalid batch size")
    batch = []
    for frame in sorted(set(frames)):
        if batch and (frame != batch[-1] + 1 or len(batch) >= limit):
            yield batch
            batch = []
        batch.append(frame)
    if batch:
        yield batch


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
    if scene.frame_start != 1 or not 1 <= scene.frame_end <= MAX_FRAMES:
        raise ValueError("Expected 1 to 9999 frames starting at 1")
    if scene.render.fps / scene.render.fps_base != 30:
        raise ValueError("Expected 30 FPS")
    if not frames and scene.frame_end > 450:
        raise ValueError("Pass explicit frame numbers or --all for long rehearsals")
    frames = sorted(set(frames or range(1, scene.frame_end + 1)))
    if not all(type(f) is int and 1 <= f <= scene.frame_end for f in frames):
        raise ValueError("Shot outside timeline")
    folder.mkdir(exist_ok=True, parents=True)
    with Path(bpy.data.filepath).open("rb") as stream:
        fingerprint = hashlib.file_digest(stream, "sha256").hexdigest()
    identity = json.dumps(
        dict(
            scene=fingerprint,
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
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.use_sequencer = False
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 11
    scene.eevee.taa_render_samples = samples
    if profile == "draft":
        r.use_motion_blur = False
        r.use_simplify = True
        r.simplify_subdivision_render = 1
    flag = os.getenv("TF_PRESSURE")
    missing = []
    for f in frames:
        p = folder / f"{f:04d}.png"
        if valid(p, w, h):
            continue
        missing.append(f)
    if not missing:
        return
    if shutil.disk_usage(folder).free < 3 * 1024**3 + len(missing) * w * h * 4:
        raise OSError("Insufficient preview space including the 3 GiB reserve")
    original = (scene.frame_start, scene.frame_end, scene.frame_step)
    if scene.frame_end > 450:
        r.use_persistent_data = False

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
        target = folder / f"{f:04d}.png"
        if target.exists():
            target.rename(folder / f"{target.name}.invalid-{time.time_ns()}")
        tmp.rename(target)
        with (folder / "timing.csv").open("a") as fp:
            fp.write(f"{f},{time.monotonic() - stamps.pop(f):.4f}\n")

    r.filepath = str(folder / ".partial")
    r.use_overwrite = True
    r.use_file_extension = True
    bpy.app.handlers.render_pre.append(guard)
    bpy.app.handlers.render_write.append(commit)
    try:
        for segment in segments(missing):
            scene.frame_start, scene.frame_end = segment[0], segment[-1]
            scene.frame_step = 1
            bpy.ops.render.render(animation=True)
            if not all(valid(folder / f"{f:04d}.png", w, h) for f in segment):
                raise IOError("Incomplete segment")
    finally:
        scene.frame_start, scene.frame_end, scene.frame_step = original
        bpy.app.handlers.render_pre.remove(guard)
        bpy.app.handlers.render_write.remove(commit)


if __name__ == "__main__":
    import bpy

    out, mode, *chosen = sys.argv[sys.argv.index("--") + 1 :]
    frames = range(1, bpy.context.scene.frame_end + 1) if chosen == ["--all"] else [int(f) for f in chosen]
    run(bpy.context.scene, Path(out).resolve(), mode, frames)
