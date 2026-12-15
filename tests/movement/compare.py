"""Read closed scenes without modifying them. Check shooting continuity and shoe patches."""

import bpy
import sys
import json
import hashlib
import struct
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.cinema import contact_review


def read(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    s = bpy.context.scene
    camera = hashlib.sha256()
    if (
        s.render.fps,
        s.render.fps_base,
        s.render.resolution_x,
        s.render.resolution_y,
        s.render.resolution_percentage,
        s.frame_start,
        s.camera.data.type,
    ) != (30, 1, 640, 360, 100, 1, "ORTHO"):
        raise ValueError("Unexpected comparison conditions")
    for f in range(1, s.frame_end + 1):
        s.frame_set(f)
        camera.update(
            struct.pack(
                "<17f", *(x for row in s.camera.matrix_world for x in row), s.camera.data.ortho_scale
            )
        )
    result = dict(
        camera=camera.hexdigest(),
        frames=s.frame_end,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        shoes={},
    )
    for rig in [o for o in s.objects if o.type == "ARMATURE"]:
        soles = []
        for side in [".L", ".R"]:
            (obj,) = [
                o
                for o in rig.children_recursive
                if o.type == "MESH" and o.name.endswith(("Sole" + side, "Tread" + side))
            ]
            soles.append(obj)
        result["shoes"][rig["motion_role"]] = contact_review.inspect(s, rig, soles, 1, s.frame_end)
    return result


def main(dest, *scenes):
    dest = Path(dest)
    dest.mkdir(exist_ok=True, parents=True)
    for name in scenes:
        path = Path(name).resolve().with_suffix(".blend")
        report = read(path)
        with (dest / (path.stem + ".json")).open("x", encoding="utf8") as fp:
            json.dump(report, fp, indent=2)
        print(path.stem, report["camera"][:10], flush=True)


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1 :])
