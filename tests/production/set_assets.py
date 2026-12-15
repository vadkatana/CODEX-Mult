"""Blender, no render. Requires three verified CC0 files in local store."""
from pathlib import Path
import sys
import tempfile
import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from engine.production import set_assets, rig_report, drop

bpy.ops.wm.open_mainfile(filepath=str(root / "assets/characters/character_v2.blend"),
                         load_ui=False, use_scripts=False)
report = rig_report.inspect(bpy.data.objects["Cast.max"])
print("public rig", {k:report[k] for k in ("meshes","vertices","fingers","controls","secondary")})
assert not report["incompatible"] and report["fingers"] and report["meshes"]
bpy.ops.wm.read_factory_settings(use_empty=True)
items = {k:dict(asset=k, point=[i,0,1.3], height=(2.1, .25, .48)[i], yaw=25)
         for i,k in enumerate(("Lantern","WaterBottle","BoomBox"))}
items["second"] = dict(items["Lantern"], point=[12,0,1.3], tint=[.7,.8,1])
parents, stats = set_assets.place(items, 3.35)
assert stats["instances"] == 4 and stats["unique"] == 3
print("props",stats)
assert {c.data for c in parents["second"].children} == {c.data for c in parents["Lantern"].children}
assert parents["second"].children[0].material_slots[0].link == "OBJECT"
with tempfile.TemporaryDirectory(dir=root / "temp") as tmp:
    path = str(Path(tmp) / "set.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    for k,row in items.items():
        obj = bpy.data.objects["Prop."+k]
        bounds = [(c.matrix_world @ Vector(v)).z/3.35 for c in obj.children for v in c.bound_box]
        print(k, min(bounds), max(bounds)-min(bounds))
        assert abs(min(bounds)-row["point"][2]) < 1e-4
        assert abs(max(bounds)-min(bounds)-row["height"]) < 1e-4
    for img in bpy.data.images:
        if img.source == "FILE":
            assert img.packed_file and max(img.size) <= 1024, (img.name, list(img.size))
    item = dict(items["WaterBottle"], drop={"at":12, "bounce":.32, "floor":.1})
    obj = bpy.data.objects["Prop.WaterBottle"]
    impacts = drop.bake(obj, item, 90, 3.35)
    for hit in impacts:
        bpy.context.scene.frame_set(hit["frame"])
        assert abs(obj.location.z/3.35-.1) < .00001
    print("impact frames", [e["frame"] for e in impacts])
print("set_assets OK")
