"""Local model intake. Approval is separate and always explicit.

Run with Blender -b --factory-startup --disable-autoexec -P engine/production/library.py
-- <identity> <trusted file>. Foreign rigs can be staged before retargeting.
"""

from pathlib import Path
import hashlib
import json
import re
import sys
import os

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "production/library"


def storage(identity):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,40}\.[A-Za-z][A-Za-z0-9_]{0,40}", identity):
        raise ValueError("Invalid identity")
    folder = LIBRARY / identity
    if folder.resolve() != folder:
        raise ValueError("Linked library directory")
    return folder


def asset_file(identity, digest):
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid asset fingerprint")
    file = storage(identity) / "models" / (digest + ".blend")
    if file.resolve() != file or hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError("Invalid model content")
    return file


def append_objects(file):
    import bpy

    with bpy.data.libraries.load(str(file), link=False) as (source, dest):
        dest.objects = list(source.objects)
    return [o for o in dest.objects if o is not None and o.type not in ("CAMERA", "LIGHT", "SPEAKER")]


def attach(objects):
    import bpy

    for ob in objects:
        if ob.name not in bpy.context.scene.objects:
            bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()


def load_rig(file, identity, template=None):
    """Reuse the actual saved meshes, local drivers, shape keys and armature."""
    objects = append_objects(file)
    matches = [o for o in objects if o.type == "ARMATURE" and o.get("identity") == identity]
    if len(matches) != 1:
        raise ValueError("Expected one tagged armature for " + identity)
    rig = matches[0]
    group = [rig, *rig.children_recursive]
    if not any(o.type == "MESH" for o in group):
        raise ValueError("Missing character geometry")
    if template:
        for bone in template.data.bones:
            found = rig.data.bones.get(bone.name)
            if not found or (found.parent and found.parent.name) != (bone.parent and bone.parent.name):
                raise ValueError("Retarget before using Director: " + bone.name)
    attach(group)
    for o in group:
        if o.animation_data:
            o.animation_data.action = None
        if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data:
            o.data.shape_keys.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    rig.rotation_mode = "QUATERNION"
    rig.rotation_quaternion.identity()
    rig.location = (0, 0, 0)
    return rig


def ingest(identity, file):
    import bpy

    source = file.resolve(strict=True)
    suffix = source.suffix.lower()
    if suffix not in (".blend", ".glb", ".fbx"):
        raise ValueError("Expected Blender, GLB or FBX")
    folder = storage(identity) / "models"
    if folder.resolve() != folder:
        raise ValueError("Linked model directory")
    folder.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if suffix == ".blend":
        objects = append_objects(source)
        attach(objects)
    else:
        if suffix == ".glb":
            bpy.ops.import_scene.gltf(filepath=str(source))
        else:
            bpy.ops.import_scene.fbx(filepath=str(source), use_anim=True)
        objects = list(bpy.context.scene.objects)
    meshes = [o for o in objects if o.type == "MESH"]
    if not meshes:
        raise ValueError("No mesh in file")
    rigs = [o for o in objects if o.type == "ARMATURE"]
    if len(rigs) == 1:
        rigs[0]["identity"] = identity
    bpy.ops.file.pack_all()
    missing = [i.name for i in bpy.data.images if i.source == "FILE" and i.users and not i.packed_file]
    if missing:
        raise ValueError("External textures remain: " + str(missing))
    pending = folder / (str(os.getpid()) + ".pending.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(pending), compress=True)
    digest = hashlib.sha256(pending.read_bytes()).hexdigest()
    dest = folder / (digest + ".blend")
    os.replace(pending, dest)
    info = dict(
        identity=identity,
        status="UNREVIEWED",
        model=digest,
        source_format=suffix,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        meshes=len(meshes),
        armatures=len(rigs),
    )
    dest.with_suffix(".json").write_text(json.dumps(info, indent=2), encoding="utf8")
    return info


if __name__ == "__main__":
    who, path = sys.argv[sys.argv.index("--") + 1 :]
    print(json.dumps(ingest(who, Path(path))))
