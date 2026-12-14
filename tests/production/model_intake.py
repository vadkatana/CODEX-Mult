"""Run headless in Blender. Does not read or write the working cast library."""

from pathlib import Path
import tempfile
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from engine.production import library

(root / "temp").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root / "temp") as work:
    folder = Path(work).resolve()
    library.LIBRARY = folder / "catalog"
    for identity in ("../escape", "invalid", "demo.a/b", "bad:actor.a"):
        try:
            library.storage(identity)
        except ValueError:
            continue
        raise AssertionError(identity)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_torus_add(major_segments=16, minor_segments=6)
    bpy.ops.export_scene.gltf(filepath=str(folder / "mesh.glb"), export_format="GLB")
    bpy.ops.export_scene.fbx(filepath=str(folder / "mesh.fbx"), bake_anim=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "mesh.blend"))
    for suffix in ["blend", "glb", "fbx"]:
        name = "Fixture." + suffix
        meta = library.ingest(name, folder / ("mesh." + suffix))
        assert meta["status"] == "UNREVIEWED"
        target = library.asset_file(name, meta["model"])
        bpy.ops.wm.open_mainfile(filepath=str(target))
        assert len([o for o in bpy.context.scene.objects if o.type == "MESH"]) == 1
        assert not (target.parent.parent / "design.json").exists()
        with target.open("ab") as stream:
            stream.write(b"changed")
        try:
            library.asset_file(name, meta["model"])
        except ValueError:
            pass
        else:
            raise AssertionError("Corruption accepted")
        print("PASS", suffix)
    bpy.ops.wm.read_factory_settings(use_empty=True)
