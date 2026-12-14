"""Reopen local artifacts in Blender without rendering or changing the files."""

import bpy
import json
import sys
from pathlib import Path

job = Path(sys.argv[sys.argv.index("--") + 1])
data = json.loads((job / "pack.json").read_text(encoding="utf-8-sig"))


def verify(file, ids, n):
    bpy.ops.wm.open_mainfile(filepath=str(file))
    scene = bpy.context.scene
    assert scene.render.engine == "BLENDER_EEVEE" and scene.eevee.taa_render_samples == 8
    assert (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage) == (
        1280,
        720,
        100,
    )
    assert scene.render.pixel_aspect_x == scene.render.pixel_aspect_y
    assert scene.render.fps == 30 and scene.render.fps_base == 1
    assert (scene.frame_start, scene.frame_end) == (1, n)
    rigs = [o for o in scene.objects if o.type == "ARMATURE" and o.get("identity")]
    assert sorted(ids) == sorted(o["identity"] for o in rigs)
    assert all(
        o["production_status"] == "PROXY" and o.animation_data and o.animation_data.action for o in rigs
    )
    bones = [sorted(pb.name for pb in o.pose.bones) for o in rigs]
    assert len(bones[0]) > 20 and all(names == bones[0] for names in bones)
    assert all(any(c.type == "MESH" for c in o.children) for o in rigs)
    print("PASS", file.name, "bones", len(bones[0]), "frames", n, "objects", len(scene.objects))
    return scene, bones[0]


schema = None
for name in data["identities"].values():
    _, keys = verify(job / "lab" / name / (name + ".blend"), [name], 120)
    if schema:
        assert schema == keys
    schema = keys
scene, keys = verify(job / "stage.blend", data["identities"].values(), data["shots"][-1]["last"])
assert keys == schema
assert set(m.frame for m in scene.timeline_markers) >= {s["first"] for s in data["shots"]}
print("PASS markers, identity and delivery")
