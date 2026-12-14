"""Reopen all packed reels and evaluate the camera's central ray against static geometry.

Blender -b --factory-startup --disable-autoexec --python-exit-code 1
-P tests/production/reel_check.py -- /absolute/path/to/local/job
"""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector, Quaternion, bvhtree


def curves(obj):
    action = obj.animation_data.action
    bag = action.layers[0].strips[0].channelbag(obj.animation_data.action_slot)
    return {(fc.data_path, fc.array_index): fc for fc in bag.fcurves}


def static_meshes(scene):
    points, faces, names = [], [], []
    ignore = ("Suspended", "Ground fog", "Halo", "Light card", "Contact", "Fleck",
              "Shock dust", "Burn", "Wet apron", "Shadow", "Sky vault")
    for obj in scene.objects:
        if (obj.type != 'MESH' or obj.hide_render or obj.parent or obj.animation_data
                or obj.name.startswith(ignore)):
            continue
        start = len(points)
        points.extend(obj.matrix_world @ x.co for x in obj.data.vertices)
        faces.extend(tuple(start + i for i in p.vertices) for p in obj.data.polygons)
        names.extend([obj.name] * len(obj.data.polygons))
    return bvhtree.BVHTree.FromPolygons(points, faces), names


def check(file, pack, shots):
    bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    r = scene.render
    assert (r.fps, r.fps_base, r.resolution_x, r.resolution_y, r.resolution_percentage,
            scene.eevee.taa_render_samples, r.engine) == (30, 1, 1280, 720, 100, 16, 'BLENDER_EEVEE')
    assert not bpy.data.libraries
    assert not [i.name for i in bpy.data.images if i.users and i.source == 'FILE' and not i.packed_file]
    first, last = scene.frame_start, scene.frame_end
    assert (first, last) == (shots[0]["first"], shots[-1]["last"])
    assert sorted(m.frame for m in scene.timeline_markers) == [s["first"] for s in shots]
    rigs = [o for o in scene.objects if o.type == 'ARMATURE']
    assert sorted(o["identity"] for o in rigs) == sorted(pack["identities"].values())
    for obj in [scene.camera, *rigs]:
        channel = curves(obj)
        for key, width in [('location', 3), ('rotation_quaternion', 4)]:
            for index in range(width):
                times = [pt.co.x for pt in channel[key, index].keyframe_points]
                assert times == list(range(first, last+1)), (obj.name, key, index)
    camera, lens = curves(scene.camera), curves(scene.camera.data)
    tree, names = static_meshes(scene)
    report = {}
    for shot in shots:
        blocked = {}
        for f in range(shot['first'], shot['last']+1):
            pos = Vector([camera['location', i].evaluate(f) for i in range(3)])
            q = Quaternion([camera['rotation_quaternion', i].evaluate(f) for i in range(4)]).normalized()
            dist = lens['dof.focus_distance', 0].evaluate(f)
            hit, _, index, _ = tree.ray_cast(pos, q @ Vector((0, 0, -1)), max(.01, dist-.48))
            if hit is not None:
                blocked.setdefault(names[index], []).append(f)
        report[shot['id']] = blocked
    print(file.name, first, last, 'static warnings', sum(bool(h) for h in report.values()), flush=True)
    file.with_suffix('.audit.json').write_text(json.dumps(report, indent=2), encoding='utf8')


def main(job):
    pack = json.loads((job / 'pack.json').read_text(encoding='utf8'))
    start = 1
    for i, (low, high) in enumerate(pack['direction']['reels'], 1):
        assert low == start <= high <= len(pack['shots'])
        check(job / f'reel_{i:02}.blend', pack, pack['shots'][low-1:high])
        start = high + 1
    assert start == len(pack['shots'])+1


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]).resolve())
