"""Recover a single tagged rig or a reusable take from a *local* art study.

Run in Blender. Does not read the public character preset, replace a design or publish files.
"""

from pathlib import Path
import hashlib
import json
import math
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.production import library  # noqa: E402


def selected(scene, identity):
    matches = [o for o in scene.objects if o.type == "ARMATURE" and o.get("identity") == identity]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {identity} in study")
    return matches[0]


def mouth(rig):
    matches = []
    for obj in rig.children_recursive:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        if {"A", "O", "E", "I", "U", "MBP"} <= set(obj.data.shape_keys.key_blocks.keys()):
            matches.append(obj)
    if len(matches) != 1:
        raise ValueError("Speech mesh missing or ambiguous")
    return matches[0]


def take(scene, rig, first, last, anchor, properties):
    """Sample before clearing actions. Preserve local transforms, including camera roll."""
    from mathutils import Vector

    if not scene.camera or not scene.frame_start <= first <= last <= scene.frame_end:
        raise ValueError("Camera or requested take unavailable")
    if any(abs(s - 1) > 1e-5 for s in rig.scale) or rig.parent:
        raise ValueError("Use a unit-scale unparented source rig")
    result = []
    speech = mouth(rig)
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        cam = scene.camera
        shapes = {}
        for obj in rig.children_recursive:
            if obj.type == "MESH" and obj.data.shape_keys and obj != speech:
                shape = obj.data.shape_keys
                if shape.animation_data and shape.animation_data.action:
                    shapes[obj.name] = {k.name: k.value for k in list(shape.key_blocks)[1:]}
        result.append(
            dict(
                loc=list(rig.matrix_world.translation - Vector(anchor)),
                q=list(rig.matrix_world.to_quaternion()),
                camera=list(cam.matrix_world.translation - Vector(anchor)),
                orientation=list(cam.matrix_world.to_quaternion()),
                lens=cam.data.lens,
                bones={p.name: list(p.matrix_basis.to_quaternion()) for p in rig.pose.bones},
                values={k: float(rig[k]) for k in properties},
                cloth=shapes,
            )
        )
    return result


def isolate(source, identity, height, reveal=False):
    """Start from the authored hierarchy, not the unrelated camera, lights or posing doubles."""
    if not math.isfinite(height) or height <= 0:
        raise ValueError("Native height required")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = library.load_rig(source, identity)
    rig.scale = (1, 1, 1)
    rig["tf_height"] = float(height)
    rig["production_status"] = "LOCAL_ADAPTATION"
    rig["study_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    for obj in rig.children_recursive:
        if reveal and obj.type == "MESH":
            obj.hide_render = obj.hide_viewport = False
        if obj.type == "MESH" and obj.data.shape_keys:
            for sk in list(obj.data.shape_keys.key_blocks)[1:]:
                sk.value = 0.0
    mouth(rig)["tf_visemes"] = True
    bpy.context.view_layer.update()
    return rig


def register(rig, folder):
    """Export a new content-addressed asset. No automatic activation."""
    who = rig["identity"]
    target = folder / (who + ".blend")
    if target.exists():
        raise FileExistsError(target)
    bpy.data.libraries.write(str(target), {rig, *rig.children_recursive}, compress=True)
    details = library.ingest(who, target)
    library.asset_file(who, details["model"])
    return details


if __name__ == "__main__":
    cfg = Path(sys.argv[sys.argv.index("--") + 1]).resolve(strict=True)
    data = json.loads(cfg.read_text(encoding="utf-8-sig"))
    for entry in data:
        asset = isolate(
            Path(entry["source"]).resolve(strict=True),
            entry["identity"],
            entry["height"],
            entry.get("reveal", False),
        )
        print(register(asset, cfg.parent), flush=True)
