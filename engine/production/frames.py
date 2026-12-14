"""Only explicit short windows. Keep native frame rate and sample count."""

import bpy as b, os, sys, time, re, struct, zlib
from pathlib import Path

job = Path(b.data.filepath).parent
folder, targets = sys.argv[sys.argv.index("--") + 1 :]
if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]*", folder):
    raise ValueError("Unsafe output folder")
out = job / folder
out.mkdir(exist_ok=True, parents=True)
(job / "logs").mkdir(exist_ok=True)
s = b.context.scene
ids = list(map(int, targets.split(",")))
size = (1920, 1080) if Path(b.data.filepath).stem == "master_1080" else (1280, 720)
if (
    (s.render.resolution_x, s.render.resolution_y) != size
    or s.render.resolution_percentage != 100
    or s.render.pixel_aspect_x != s.render.pixel_aspect_y
):
    raise ValueError("Check delivery dimensions")
if (
    len(ids) > 900
    or s.render.engine != "BLENDER_EEVEE"
    or s.render.fps != 30
    or s.render.fps_base != 1
    or s.eevee.taa_render_samples != 8
):
    raise ValueError("Check preview budget and profile")


def valid(p):
    if not p.exists():
        return False
    buf = p.read_bytes()
    if len(buf) < 48 or buf[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", buf[16:24]) != size:
        return False
    i = 8
    chunk = None
    while i + 12 <= len(buf):
        n = int.from_bytes(buf[i : i + 4], "big")
        if i + n + 12 > len(buf):
            return False
        chunk = buf[i + 4 : i + 8 + n]
        if zlib.crc32(chunk) != int.from_bytes(buf[i + 8 + n : i + 12 + n], "big"):
            return False
        i += n + 12
    return i == len(buf) and chunk == b"IEND"


for f in ids:
    if (job / "cancel").exists():
        break
    if not s.frame_start <= f <= s.frame_end:
        raise ValueError(f)
    p = out / f"{f:06d}.png"
    if valid(p):
        continue
    start = time.perf_counter()
    s.frame_set(f)
    tmp = out / "pending.png"
    s.render.filepath = str(tmp)
    b.ops.render.render(write_still=True)
    if not valid(tmp):
        raise ValueError(tmp)
    os.replace(tmp, p)
    with (job / "logs" / ("timing_" + folder + ".csv")).open("a") as log:
        log.write(f"{f},{time.perf_counter() - start:.3f}\n")
    print("FRAME", f, flush=True)
