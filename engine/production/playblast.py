"""Render a CPU review copy in memory. Keep the saved Eevee materials intact."""

import sys
from pathlib import Path

import bpy


def value(tree, source, target):
    if source.links:
        tree.links.new(source.links[0].from_socket, target)
    else:
        target.default_value = source.default_value


def shade(mat):
    tree = mat.node_tree
    if not tree:
        return
    nodes, link = tree.nodes, tree.links.new
    out = next((x for x in nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output), None)
    if not out or not out.inputs[0].links:
        return
    geo = nodes.new("ShaderNodeNewGeometry")
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (-0.55, -0.4, 0.74)
    link(geo.outputs["Normal"], dot.inputs[0])
    factor = nodes.new("ShaderNodeMath")
    factor.operation = "MULTIPLY_ADD"
    factor.inputs[1].default_value = 0.5
    factor.inputs[2].default_value = 0.5
    link(dot.outputs[1], factor.inputs[0])
    for node in list(nodes):
        if node.type == "SHADERTORGB":
            for edge in list(node.outputs[0].links):
                link(factor.outputs[0], edge.to_socket)
        if node.type == "BSDF_PRINCIPLED":
            # A deterministic key and cool fill keep texture detail at low sample counts.
            emit = nodes.new("ShaderNodeEmission")
            value(tree, node.inputs["Base Color"], emit.inputs[0])
            strength = nodes.new("ShaderNodeMath")
            strength.operation = "MULTIPLY_ADD"
            strength.inputs[1].default_value = 0.86
            strength.inputs[2].default_value = 0.24
            link(factor.outputs[0], strength.inputs[0])
            link(strength.outputs[0], emit.inputs[1])
            if node.inputs["Emission Color"].links:
                glow = nodes.new("ShaderNodeMixRGB")
                glow.blend_type = "ADD"
                glow.inputs[0].default_value = 1.0
                value(tree, node.inputs["Base Color"], glow.inputs[1])
                value(tree, node.inputs["Emission Color"], glow.inputs[2])
                link(glow.outputs[0], emit.inputs[0])
            for edge in list(node.outputs[0].links):
                link(emit.outputs[0], edge.to_socket)
    if mat.name.startswith("India"):
        mix = nodes.new("ShaderNodeMixShader")
        link(geo.outputs["Backfacing"], mix.inputs[0])
        link(out.inputs[0].links[0].from_socket, mix.inputs[1])
        link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs[0])


def render(scene, folder, frames):
    folder.mkdir(exist_ok=True, parents=True)
    settings = scene.render
    settings.engine = "CYCLES"
    settings.resolution_x, settings.resolution_y, settings.resolution_percentage = 896, 504, 100
    settings.use_sequencer = False
    settings.image_settings.file_format = "PNG"
    settings.image_settings.color_mode = "RGB"
    settings.image_settings.compression = 8
    scene.cycles.device = "CPU"
    scene.cycles.samples = 2
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    settings.use_persistent_data = True
    scene.camera.data.dof.use_dof = False
    for mat in bpy.data.materials:
        shade(mat)
    for f in frames or range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(f)
        settings.filepath = str(folder / f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    path, *selection = sys.argv[sys.argv.index("--") + 1 :]
    render(bpy.context.scene, Path(path).resolve(), list(map(int, selection)))
