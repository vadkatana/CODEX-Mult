"""Optional, baked-scene-compatible clearance for a skinned train.

The floor references are evaluated in the geometry owner's frame after skinning.
This is one-sided collision against a ground plane, without any cloth simulation.
"""

import bpy


def constrain_train(rig, clearance=0.028, *, plane=None, label="Floor"):
    """Optional keyed world plane specified as (frame, origin, unit normal) triples."""
    from mathutils import Vector

    if plane is not None and (not plane or any(abs(Vector(row[2]).length - 1) > 0.0001 for row in plane)):
        raise ValueError("Provide a non-empty unit-normal plane track")
    trains = [
        o
        for o in rig.children_recursive
        if o.type == "MESH" and o.data.shape_keys and "Sweep" in o.data.shape_keys.key_blocks
    ]
    if not trains:
        return
    references = []
    for z in [0.0, 1.0]:
        obj = bpy.data.objects.new(label + " reference", None)
        bpy.context.scene.collection.objects.link(obj)
        obj.location.z = z
        obj.empty_display_size = 0.1
        if plane:
            for frame, origin, axis in plane:
                obj.location = Vector(origin) + z * Vector(axis)
                obj.keyframe_insert(data_path="location", frame=frame)
        references.append(obj)
    for obj in trains:
        group = bpy.data.node_groups.new("Train clearance", "GeometryNodeTree")
        group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        mod = obj.modifiers.new("Train clearance", "NODES")
        mod.node_group = group

        def node(kind, x, y):
            item = group.nodes.new(kind)
            item.location = (x, y)
            return item

        def vec(op, a, b, x, y):
            item = node("ShaderNodeVectorMath", x, y)
            item.operation = op
            group.links.new(a, item.inputs[0])
            group.links.new(b, item.inputs["Scale" if op == "SCALE" else 1])
            return item.outputs["Value" if op == "DOT_PRODUCT" else "Vector"]

        points = []
        for i, ref in enumerate(references):
            info = node("GeometryNodeObjectInfo", -1090, -i * 335)
            info.transform_space = "RELATIVE"
            info.inputs["Object"].default_value = ref
            points.append(info.outputs["Location"])
        p = node("GeometryNodeInputPosition", -1010, 185).outputs[0]
        axis = vec("SUBTRACT", points[1], points[0], -825, -231)
        rel = vec("SUBTRACT", p, points[0], -820, 64)
        height = vec("DOT_PRODUCT", rel, axis, -615, 30)
        depth = node("ShaderNodeMath", -400, 20)
        depth.operation = "SUBTRACT"
        depth.inputs[0].default_value = clearance
        group.links.new(height, depth.inputs[1])
        clamp = node("ShaderNodeMath", -210, 35)
        clamp.operation = "SMOOTH_MAX"
        clamp.inputs[1].default_value = 0.0
        clamp.inputs[2].default_value = 0.21
        group.links.new(depth.outputs[0], clamp.inputs[0])
        offset = vec("SCALE", axis, clamp.outputs[0], 0, 0)
        edit = node("GeometryNodeSetPosition", 251, 211)
        group.links.new(node("NodeGroupInput", 0, 278).outputs[0], edit.inputs[0])
        group.links.new(offset, edit.inputs["Offset"])
        group.links.new(edit.outputs[0], node("NodeGroupOutput", 500, 225).inputs[0])
