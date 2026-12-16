"""Generate disposable 30 fps fixtures for end-to-end testing in Blender only."""

import json
import sys
from pathlib import Path

import bpy

job = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
job.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.frame_start, s.frame_end = 1, 780
s.render.fps = 30
s.render.fps_base = 1
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1280, 720, 100
s.render.engine = "BLENDER_EEVEE"
bpy.ops.object.camera_add(location=(0, 0, 9))
s.camera = bpy.context.object
bpy.ops.object.light_add(type="SUN", location=(0, 0, 4))
for x, name in ((-1.25, "First"), (1.25, "Second")):
    bpy.ops.mesh.primitive_cube_add(size=2, location=(x, 0, 0))
    bpy.context.object.name = name
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(job / "test.blend"))
cfg = dict(
    roots=["First", "Second"],
    shots=[dict(id="A", first=1, last=450), dict(id="B", first=451, last=780)],
    visibility=[dict(object="Second", visible=True, first=780, last=780)],
)
(job / "check.json").write_text(json.dumps(cfg), encoding="utf-8")
