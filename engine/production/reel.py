"""Optional sequence features for editable, globally numbered Eevee reels."""
from pathlib import Path
import json

import bpy
from mathutils import Quaternion, Vector
from effects import insert
from skeleton import track, rz
from lot import W


def open_set(job, base_model, pack, number):
    if pack["direction"].get("voices", True):
        raise ValueError("This pipeline takes an instrumental mix only")
    if any(not pack["designs"].get(k, {}).get("approved_model") for k in pack["actors"]):
        raise ValueError("All roles require an explicit model in a reel")
    source = job / "foundation.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    s = bpy.context.scene
    if not s.camera or s.render.engine != "BLENDER_EEVEE":
        raise ValueError("Expected an editable Eevee set with a camera")
    if not bpy.data.materials.get("Porcelain"):
        with bpy.data.libraries.load(str(base_model)) as (_, dest):
            dest.materials = ["Porcelain"]
    ranges = pack["direction"]["reels"]
    if number:
        lo, hi = ranges[number - 1]
    else:
        lo, hi = 1, len(pack["shots"])
    if not 1 <= lo <= hi <= len(pack["shots"]):
        raise ValueError("Bad reel interval")
    s.render.fps = 30
    s.render.fps_base = 1
    s.render.resolution_x, s.render.resolution_y = 1280, 720
    s.render.resolution_percentage = 100
    s.eevee.taa_render_samples = 16
    s.frame_start = pack["shots"][lo-1]["first"]
    s.frame_end = pack["shots"][hi-1]["last"]
    s.camera.data.clip_end = 560
    s.camera.data.dof.use_dof = True
    s.camera.data.dof.focus_object = None
    s.render.filepath = "//frames/"
    s.render.use_sequencer = False
    s["reel"] = number
    return s, lo, hi


def take_pose(actor, sample, origin, rotation, frame):
    """Use a local motion study as an editable insert in a different production space."""
    transform = rz(rotation)
    actor.location = W(origin) + transform @ Vector(sample["loc"]) * actor.scale.x
    q = transform @ Quaternion(sample["q"])
    if actor.rotation_quaternion.dot(q) < 0:
        q.negate()
    actor.rotation_quaternion = q
    insert(actor, frame, "location", "rotation_quaternion")
    for bone, values in sample["bones"].items():
        pb = actor.pose.bones[bone]
        q = Quaternion(values)
        if pb.rotation_quaternion.dot(q) < 0:
            q.negate()
        pb.rotation_quaternion = q
        insert(pb, frame, "rotation_quaternion")
    for name, value in sample["values"].items():
        if name in actor:
            actor[name] = value
            insert(actor, frame, '["' + name + '"]')
    for obj in actor.children_recursive:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        for key, value in sample["cloth"].get(obj.name, {}).items():
            channel = obj.data.shape_keys.key_blocks[key]
            channel.value = value
            insert(channel, frame, "value")


def picture(cam, rule, marks, f, frame):
    """Frame a moving bone or the midpoint of two moving subjects; cuts have local keys."""
    segments = rule.get("framing")
    if not segments:
        return None
    seg = next(x for x in reversed(segments) if f >= x["at"])
    if "fixed" in seg:
        target = W(seg["fixed"])
    else:
        points = [marks[a][key] for a, key in seg["targets"]]
        target = sum(points, Vector((0, 0, 0))) / len(points)
    target += W(seg.get("shift", [0, 0, 0]))
    base = Vector((0, 0, 0)) if seg.get("world_camera") else target
    cam.location = base + W(track(f, seg["offsets"]))
    q = (target - cam.location).to_track_quat("-Z", "Y")
    if cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.rotation_quaternion = q
    cam.data.lens = seg.get("lens", rule["lens"])
    cam.data.dof.focus_distance = (target - cam.location).length
    cam.data.dof.aperture_fstop = seg.get("aperture", 2.8)
    insert(cam, frame, "location", "rotation_quaternion")
    insert(cam.data, frame, "lens")
    insert(cam.data.dof, frame, "focus_distance", "aperture_fstop")
    return cam.location.copy(), target


def source_take(job, rule):
    if "take" not in rule:
        return None
    name = rule["take"]["file"]
    if not name.isidentifier():
        raise ValueError("Invalid take identifier")
    return json.loads((job / (name + ".json")).read_text(encoding="utf-8"))


def replay(cam, actors, marks, rule, samples, f, frame):
    take = rule["take"]
    who, origin, rot = take["actor"], take["origin"], take["rotation"]
    offset = f - take["at"]
    actor = actors[who]
    sample = samples[max(0, min(len(samples) - 1, offset))]
    lift = max(0, -offset) * take.get("lead_height", 0) / max(1, take["at"] - 1)
    origin = [*origin[:2], origin[2] + lift]
    take_pose(actor, sample, origin, rot, frame)
    # A study can be preceded by a moving establishing shot on the same actor.
    transform = rz(rot)
    pos = W(origin) + transform @ Vector(sample["camera"]) * actor.scale.x
    q = transform @ Quaternion(sample["orientation"])
    if offset < 0:
        pos += transform @ W((-.016 * -offset, -.032 * -offset, .006 * -offset))
        q = (actor.location + W((0, 0, 1.08)) - pos).to_track_quat("-Z", "Y")
    if cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.location = pos
    cam.rotation_quaternion = q
    cam.data.lens = sample["lens"]
    cam.data.dof.aperture_fstop = 2.4
    cam.data.dof.focus_distance = (actor.location + W((0, 0, 1.42)) - pos).length
    insert(cam, frame, "location", "rotation_quaternion")
    insert(cam.data, frame, "lens")
    insert(cam.data.dof, frame, "focus_distance", "aperture_fstop")
    return pos, actor.location + W((0, 0, 1.25))


def act(actor, controls, f, frame):
    for name, curve in controls.items():
        value = track(f, curve)[0]
        if name in actor:
            actor[name] = value
            insert(actor, frame, '["' + name + '"]')
        for obj in actor.children_recursive:
            if obj.type == "MESH" and obj.data.shape_keys:
                block = obj.data.shape_keys.key_blocks.get(name)
                if block:
                    block.value = value
                    insert(block, frame, "value")


def shadow_stage(actors, options, start, end, total):
    """Project evaluated geometry after skinning. The projection stays editable in Geometry Nodes."""
    from geometry import emit, painter
    from effects import show
    from lot import B

    y = options["wall_y"]
    x, z = options["center"]
    scale = options["scale"]
    # Lit concrete with a falloff, mineral grain and a cooler penumbra.
    mat, tree, surface = painter("Projection | warm concrete")
    def node(name, px, py):
        result = tree.nodes.new("ShaderNode" + name)
        result.location = px, py
        return result

    coords = node("TexCoord", -1050, 100)
    distance = node("VectorMath", -600, 60)
    distance.operation = "DISTANCE"
    distance.inputs[1].default_value = (.5, .0, .52)
    tree.links.new(coords.outputs["Generated"], distance.inputs[0])
    noise = node("TexNoise", -820, -300)
    noise.inputs["Scale"].default_value = 48
    noise.inputs["Detail"].default_value = 6
    tree.links.new(coords.outputs["Generated"], noise.inputs[0])
    curve = node("ValToRGB", -375, 60)
    tree.links.new(distance.outputs["Value"], curve.inputs[0])
    ramp = curve.color_ramp
    ramp.elements[0].color = (2.31, .998, .385, 1)
    ramp.elements[1].position = .58
    ramp.elements[1].color = (.044, .032, .062, 1)
    ramp.elements.new(.29).color = (.85, .229, .073, 1)
    colour = node("MixRGB", -110, 150)
    colour.blend_type = "MULTIPLY"
    colour.inputs[0].default_value = .73
    tree.links.new(curve.outputs[0], colour.inputs[1])
    tree.links.new(noise.outputs["Fac"], colour.inputs[2])
    tree.links.new(colour.outputs[0], surface.inputs[0])
    wall = B("Shadow cyclorama", (x, y, z), (9.5, .02, 5.32), mat)
    show(wall, start, end, total)
    for i, key in enumerate(options["actors"]):
        rig = actors[key]
        mesh = bpy.data.meshes.new("Projection surface")
        obj = bpy.data.objects.new("Shadow | " + key, mesh)
        bpy.context.scene.collection.objects.link(obj)
        group = bpy.data.node_groups.new(obj.name, "GeometryNodeTree")
        group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        mod = obj.modifiers.new("Orthographic projection", "NODES")
        mod.node_group = group
        join = group.nodes.new("GeometryNodeJoinGeometry")
        for j, child in enumerate(o for o in rig.children_recursive if o.type == "MESH" and not o.hide_render):
            item = group.nodes.new("GeometryNodeObjectInfo")
            item.location = (-460, -j * 260)
            item.transform_space = "RELATIVE"
            item.inputs["Object"].default_value = child
            group.links.new(item.outputs["Geometry"], join.inputs[0])
        transform = group.nodes.new("GeometryNodeTransform")
        transform.location = (210, 0)
        transform.inputs["Scale"].default_value = (scale, .0003, scale)
        transform.inputs["Translation"].default_value = W((x * (1-scale), y-.09-i*.025, .04))
        group.links.new(join.outputs[0], transform.inputs["Geometry"])
        tint = group.nodes.new("GeometryNodeSetMaterial")
        tint.location = (490, 0)
        tint.inputs["Material"].default_value = emit("100d19")
        group.links.new(transform.outputs[0], tint.inputs["Geometry"])
        final = group.nodes.new("NodeGroupOutput")
        final.location = (740, 0)
        group.links.new(tint.outputs[0], final.inputs[0])
        show(obj, start, end, total)
