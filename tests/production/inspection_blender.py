"""Run in Blender. Actual evaluated triangles, constrained contacts and cuts, no saved assets."""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine.production.ensemble_review import inspect

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.frame_start, s.frame_end = 101, 108


def cube(name):
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.object
    obj.name = name
    return obj


prop = cube("Platform")
other = cube("Other")
bpy.ops.object.empty_add()
marker = bpy.context.object
marker.name = "Marker"
bpy.ops.object.camera_add()
cam = s.camera = bpy.context.object
for f in range(101, 109):
    prop.location.x = (f - 101) * 0.1
    marker.location = (prop.location.x + 0.001 * (f == 103), 0, 1 + 0.02 * (f == 104))
    other.location = (prop.location.x + (1.5 if f in (105, 106) else 3), 0.2, 0.3)
    cam.location = (0, -6 if f < 105 else 6, 3)
    for o in (prop, other, marker, cam):
        o.keyframe_insert(data_path="location", frame=f)
    other.hide_render = f == 107
    other.keyframe_insert(data_path="hide_render", frame=f)
    other.rotation_euler.z = math.pi / 2 if f >= 105 else 0
    other.keyframe_insert(data_path="rotation_euler", frame=f)

prop.shape_key_add(name="Basis")
shape = prop.shape_key_add(name="Dent")
shape.data[0].co.x += 0.04
for f, v in ((101, 0), (105, 0), (106, 1), (108, 1)):
    shape.value = v
    shape.keyframe_insert(data_path="value", frame=f)
s.frame_set(103, subframe=0.25)
cfg = dict(
    roots=["Platform", "Other"],
    axis=["Platform", "Other"],
    shots=[dict(id="A", first=101, last=104), dict(id="B", first=105, last=108)],
    contacts=[
        dict(id="grip", first=101, last=104, probe="Marker", target="Platform", max_mm=4, slip_mm=0.5),
        dict(id="clear", first=101, last=101, probe="Marker", target="Platform", min_mm=10),
    ],
    allowed=[dict(first=105, last=105, meshes=["Platform", "Other"])],
    visibility=[dict(first=106, last=107, object="Other", visible=False)],
    deformations=[
        dict(first=105, last=108, reference=101, vertex=0, object="Platform", min_mm=35, max_mm=45)
    ],
)
data = inspect(s, cfg)
assert (s.frame_current, s.frame_subframe) == (103, 0.25)
assert data["contacts"]["grip"]["samples"] == 4
results = [(x["frame"], x["kind"]) for x in data["issues"]]
assert sorted(results) == sorted(
    [
        (101, "clearance_mm"),
        (103, "anchor_drift_mm"),
        (104, "anchor_drift_mm"),
        (104, "gap_mm"),
        (105, "axis"),
        (105, "cut_turn_deg"),
        (105, "cut_step_mm"),
        (105, "deformation_mm"),
        (106, "intersection"),
        (106, "visibility"),
    ]
), results
assert [x[0] for x in data["intersections"]] == [105, 106]
cfg["shots"][1]["jump"] = True
assert all(x["kind"] not in ("axis", "cut_step_mm", "cut_turn_deg") for x in inspect(s, cfg)["issues"])
print("PASS", bpy.app.version_string, results)
