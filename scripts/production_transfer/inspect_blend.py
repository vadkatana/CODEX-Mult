"""Blender background audit. Never save, render, run embedded scripts or import assets."""
import json
from pathlib import Path
import sys

import bpy


def inspect(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    data = bpy.data
    scene = bpy.context.scene
    render = scene.render
    # Inspect the linked files themselves in separate passes. Relative paths in
    # nested libraries are based on the library, not the top-level scene.
    paths = set(bpy.utils.blend_paths(absolute=True, packed=False, local=True))
    for library in data.libraries:
        if not library.parent and not library.packed_file:
            paths.add(bpy.path.abspath(library.filepath))
    errors = []
    for image in data.images:
        if image.library or image.packed_file or not image.users:
            continue
        if image.source in {"SEQUENCE", "MOVIE"} and image.filepath:
            if image.source == "SEQUENCE":
                errors.append("image sequence: " + image.name)
        if image.source == "TILED" and image.filepath:
            # Enumerate only tiles actually registered in this datablock.
            pattern = bpy.path.abspath(image.filepath)
            paths.discard(pattern)
            for tile in image.tiles:
                dx, dy = (tile.number - 1001) % 10, (tile.number - 1001) // 10
                paths.add(pattern.replace("<UDIM>", str(tile.number)).replace("<UVTILE>", f"u{dx+1}_v{dy+1}"))
        if image.source == "FILE" and not image.filepath:
            errors.append("empty image path: " + image.name)
    for obj in data.objects:
        for mod in obj.modifiers:
            cache = getattr(mod, "point_cache", None)
            if cache and (cache.use_disk_cache or cache.use_external):
                errors.append("external simulation cache: " + obj.name)
    for volume in data.volumes:
        if volume.is_sequence:
            errors.append("volume sequence: " + volume.name)
    for block in data.cache_files:
        if block.is_sequence:
            errors.append("cache sequence: " + block.name)
    return dict(
        paths=sorted(str(p) for p in paths if p),
        absolute=[p for p in bpy.utils.blend_paths(absolute=False, packed=False, local=True)
                  if p and not p.startswith("//")],
        errors=errors,
        blender=bpy.app.version_string,
        engine=render.engine,
        size=[render.resolution_x, render.resolution_y, render.resolution_percentage],
        fps=render.fps / render.fps_base,
        samples=scene.eevee.taa_render_samples,
        frames=[scene.frame_start, scene.frame_end],
        meshes=len(data.meshes),
        materials=len(data.materials),
        actions=len(data.actions),
        armatures=[dict(name=obj.name, identity=str(obj.get("identity", "")))
                   for obj in data.objects if obj.type == "ARMATURE"],
        packed_images=sum(bool(im.packed_file) for im in data.images),
        missing_ids=[item.name for items in (data.images, data.objects, data.materials, data.meshes)
                     for item in items if item.is_missing],
    )


if __name__ == "__main__":
    source, result = sys.argv[sys.argv.index("--") + 1:]
    Path(result).write_text(json.dumps(inspect(Path(source)), ensure_ascii=False), encoding="utf-8")
