"""Tools for art-directed EEVEE stages. No show data or asset downloads."""

import math
from mathutils import Vector
import bpy


def linked_geometry(objects):
    """Share identical local meshes on rigid props. Keep transforms and materials."""
    catalog = {}
    reused = 0
    for ob in objects:
        if ob.type != "MESH" or ob.modifiers or ob.parent or ob.vertex_groups:
            continue
        data = ob.data
        if data.shape_keys or data.uv_layers or data.color_attributes or data.has_custom_normals:
            continue
        if any(
            not a.is_internal
            and a.name not in {"position", "material_index", "sharp_face"}
            and not a.name.startswith(".")
            for a in data.attributes
        ):
            continue
        if len(data.vertices) > 256 or data.animation_data:
            continue
        key = (
            tuple(data.materials),
            tuple(tuple(v.co) for v in data.vertices),
            tuple(tuple(e.vertices) for e in data.edges),
            tuple((tuple(p.vertices), p.material_index, p.use_smooth) for p in data.polygons),
        )
        prior = catalog.setdefault(key, data)
        if prior != data:
            ob.data = prior
            reused += 1
    return reused


def fabric(mat, strength, scale, tint, warm, angle):
    """Modulate emission-based ink by object-space grain and a second grazing key."""
    g = mat.node_tree
    emission = next(n for n in g.nodes if n.type == "EMISSION")
    dst = emission.inputs["Color"]
    source = dst.links[0].from_socket

    def add(kind, x, y):
        n = g.nodes.new("ShaderNode" + kind)
        n.location = x, y
        return n

    coords = add("TexCoord", -440, -720)
    noise = add("TexNoise", -232, -720)
    g.links.new(coords.outputs["Generated"], noise.inputs[0])
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.0
    grain = add("ValToRGB", 0, -720)
    g.links.new(noise.outputs["Fac"], grain.inputs[0])
    for stop, pos, color in zip(grain.color_ramp.elements, (0.33, 0.67), (tint, (1.0, 1.0, 1.0, 1.0))):
        stop.position, stop.color = pos, color
    mult = add("MixRGB", 230, -720)
    mult.blend_type = "MULTIPLY"
    mult.inputs[0].default_value = strength
    g.links.new(source, mult.inputs[1])
    g.links.new(grain.outputs[0], mult.inputs[2])
    geo = add("NewGeometry", -380, -1180)
    dot = add("VectorMath", -120, -1180)
    dot.operation = "DOT_PRODUCT"
    g.links.new(geo.outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = Vector(angle).normalized()
    falloff = add("MapRange", 120, -1180)
    falloff.interpolation_type = "SMOOTHERSTEP"
    falloff.inputs[1].default_value = 0.46
    falloff.inputs[2].default_value = 0.89
    g.links.new(dot.outputs["Value"], falloff.inputs[0])
    rim = add("MixRGB", 540, -740)
    rim.blend_type = "ADD"
    g.links.new(falloff.outputs[0], rim.inputs[0])
    g.links.new(mult.outputs[0], rim.inputs[1])
    rim.inputs[2].default_value = warm
    g.links.new(rim.outputs[0], dst)


def spot(scene, name, origin, aim, color, watts, cone, blend=0.72):
    lamp = bpy.data.lights.new(name, "SPOT")
    lamp.energy = watts
    lamp.color = color
    lamp.spot_size = math.radians(cone)
    lamp.spot_blend = blend
    lamp.shadow_soft_size = 0.22
    obj = bpy.data.objects.new(name, lamp)
    scene.collection.objects.link(obj)
    obj.location = origin
    obj.rotation_euler = (Vector(aim) - Vector(origin)).to_track_quat("-Z", "Y").to_euler()
    return obj


def haze(scene, center, size, tint, density, steps=32):
    """Bounded noise-modulated scattering volume. No domain bake or VDB files."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    box = bpy.context.object
    box.name = "Suspended moisture"
    box.display_type = "WIRE"
    box.scale = size
    m = bpy.data.materials.new("Atmospheric scatter")
    m.use_nodes = True
    box.data.materials.append(m)
    g = m.node_tree
    g.nodes.clear()
    out = g.nodes.new("ShaderNodeOutputMaterial")
    medium = g.nodes.new("ShaderNodeVolumeScatter")
    medium.location = -260, 0
    medium.inputs["Color"].default_value = tint
    medium.inputs["Anisotropy"].default_value = 0.26
    noise = g.nodes.new("ShaderNodeTexNoise")
    noise.location = -780, 0
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 2
    ramp = g.nodes.new("ShaderNodeMapRange")
    ramp.location = -504, 0
    ramp.inputs[1].default_value = 0.27
    ramp.inputs[2].default_value = 0.75
    ramp.inputs[3].default_value = 0.15 * density
    ramp.inputs[4].default_value = 1.8 * density
    g.links.new(noise.outputs["Fac"], ramp.inputs[0])
    g.links.new(ramp.outputs[0], medium.inputs["Density"])
    g.links.new(medium.outputs[0], out.inputs["Volume"])
    scene.eevee.volumetric_tile_size = "4"
    scene.eevee.volumetric_samples = steps
    scene.eevee.use_volume_custom_range = True
    scene.eevee.volumetric_start = 0.5
    scene.eevee.volumetric_end = 48
    return box


def optics(scene, lens, aperture, shutter=0.0, max_blur=8):
    """Short exposure for fast accents. Leave focus distance to the shot track."""
    camera = scene.camera.data
    camera.lens = lens
    camera.dof.use_dof = aperture > 0
    if aperture > 0:
        camera.dof.aperture_fstop = aperture
        camera.dof.aperture_blades = 7
    scene.render.use_motion_blur = shutter > 0
    if shutter > 0:
        scene.render.motion_blur_shutter = shutter
        scene.eevee.motion_blur_steps = 1
        scene.eevee.motion_blur_max = max_blur


def wet_streaks(x, y, noise, cool, practicals):
    """World-space broken highlights for a painted ground card, RGB 0..255, alpha 0..1."""
    import numpy as np

    flutter = np.sin(y * 71 + noise * 4) * 0.52 + np.sin(53 * y) * 0.31
    mask = np.clip((noise + 0.14 * flutter + 0.12) * 3, 0, 1) * np.clip(0.62 + 0.87 * flutter, 0, 1)
    cold = np.exp(-(((x - cool + 0.46 * flutter) / 3.2) ** 2))
    amber = sum(
        gain * np.exp(-(((x - center + offset * flutter) / width) ** 2))
        for center, offset, width, gain in practicals
    )
    return np.stack(
        (
            51 + cold * 64 + 185 * amber,
            54 + cold * 113 + 95 * amber,
            75 + 149 * cold + 31 * amber,
            mask * 0.73,
        ),
        axis=2,
    )


def fleck(scene, cache, material):
    """A single linked octahedron per material. The caller keys transforms."""
    if material not in cache:
        mesh = bpy.data.meshes.new("Fleck")
        mesh.from_pydata(
            [(i, 0, 0) for i in [-1, 1]] + [(0, i, 0) for i in [-1, 1]] + [(0, 0, i) for i in [-1, 1]],
            [],
            [(i, j, k) for i in [0, 1] for j in [2, 3] for k in [4, 5]],
        )
        mesh.materials.append(material)
        mesh.update()
        cache[material] = mesh
    obj = bpy.data.objects.new("Fleck", cache[material])
    scene.collection.objects.link(obj)
    return obj


def finish(scene, glow=0.2, threshold=0.8):
    """Blender 5 compositor. Thresholded bloom keeps black contours intact."""
    if scene.compositing_node_group:
        raise ValueError("This shot already has a compositor")
    g = bpy.data.node_groups.new("Ink finishing", "CompositorNodeTree")
    scene.compositing_node_group = g
    g.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    src = g.nodes.new("CompositorNodeRLayers")
    src.location = -540, 0
    n = g.nodes.new("CompositorNodeGlare")
    n.location = -250, 0
    n.inputs["Type"].default_value = "Fog Glow"
    n.inputs["Quality"].default_value = "High"
    n.inputs["Threshold"].default_value = threshold
    n.inputs["Strength"].default_value = glow
    n.inputs["Size"].default_value = 0.39
    out = g.nodes.new("NodeGroupOutput")
    out.location = 110, 0
    g.links.new(src.outputs["Image"], n.inputs["Image"])
    g.links.new(n.outputs["Image"], out.inputs[0])
    scene.render.use_compositing = True
    scene.render.compositor_device = "GPU"
    return g
