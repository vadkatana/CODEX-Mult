"""Run in Blender with -- <local CMU folder>. No render or network."""
from pathlib import Path
import json
import sys
import tempfile

import addon_utils
import bpy

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root / "scripts")]
from scripts.motion_bank import cmu, ingest
from engine.cinema import motion_bank as bank

src = Path(sys.argv[-1]).resolve() / "02_01.bvh"
with tempfile.TemporaryDirectory(dir=root / "temp") as temp:
    temp = Path(temp)
    bank.BANK = temp / "bank"
    m = cmu("walk")
    key = ingest(src, m)
    ref = bank.load(key, "walk")
    assert len(ref["metadata"]["contacts"]) == 3
    assert ingest(src, m) == key
    assert list(bank.inventory()["errors"]) == []
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    action = rig.animation_data.action.name
    bpy.context.scene.frame_end = 137
    addon_utils.enable("io_scene_fbx")
    addon_utils.enable("io_scene_gltf2")
    bpy.ops.wm.save_as_mainfile(filepath=str(temp / "clip.blend"))
    bpy.ops.export_scene.fbx(filepath=str(temp / "clip.fbx"), object_types={"ARMATURE"},
                             add_leaf_bones=False, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0)
    bpy.ops.export_scene.gltf(filepath=str(temp / "clip.glb"), export_force_sampling=True,
                              export_anim_single_armature=True, export_frame_range=True)
    for ext in ("fbx", "glb", "blend"):
        path = temp / ("clip." + ext)
        # Compare conversions in memory. Never relabel third-party content as original.
        from capture import extract
        preview = []
        clip = extract(path, bank.PARENTS, 2, 69, 136, "L", action=action if ext == "blend" else None,
                       preview=preview)
        assert len(preview) == len(ref["preview"])
        error = max(abs(a-b) for x, y in zip(clip["knots"], ref["clip"]["knots"], strict=True)
                    for a, b in zip(x, y, strict=True))
        print(ext, "max component error", error)
        assert error < .005, ext
    oneshot = extract(src, bank.PARENTS, 2, None, 136, None)
    assert oneshot["knots"][-1][1] != oneshot["knots"][0][1]
    bank.location(key).write_bytes(b"{}")
    assert bank.inventory()["errors"] and not bank.inventory()["items"]
    for bad in (dict(m, commercial=False), dict(m, license="unknown"), dict(m, sha256="0"*64)):
        try:
            ingest(src, bad)
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    print("bank_formats OK")
