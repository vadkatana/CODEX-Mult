"""Non-destructive Blender 5 Action generation from the same Studio bank as Strides."""
from mathutils import Quaternion, Vector
import bpy

from engine.cinema import motion_bank as bank


def layer(rig, key, start, *, frames=None, blend=4, upper=True):
    """Add an editable strip to a working rig. Default mask leaves legs and root to IK."""
    record = bank.load(key)
    clip = record["clip"]
    fps = bpy.context.scene.render
    duration = round(clip["seconds"] * fps.fps / fps.fps_base) if frames is None else frames
    if (type(start) is not int or type(duration) is not int or type(blend) is not int
            or duration < 2 or not 0 <= blend <= duration / 2):
        raise ValueError("Check strip start, duration and fades")
    names = [name for name in bank.PARENTS if not upper or name.split(".")[0] not in
             ("hips", "thigh", "shin", "foot")]
    bones = rig.data.bones
    for name in names:
        if name not in bones or rig.pose.bones[name].rotation_mode != "QUATERNION":
            raise ValueError("Need a quaternion Toon rig: " + name)
        parent = bones[name].parent
        if (parent.name if parent else None) != bank.PARENTS[name]:
            raise ValueError("Incompatible parent for " + name)
    anim = rig.animation_data_create()
    if anim.action or not anim.use_nla:
        raise ValueError("Move the active Action to an NLA strip on the working copy first")
    rows = list(clip["knots"])
    if record["root"] == "residual":
        rows.append(rows[0])
    action = bpy.data.actions.new("TF " + record["metadata"]["name"])
    action["tf_motion_id"] = key
    slot = action.slots.new(id_type="OBJECT", name=rig.name)
    strip = action.layers.new("Capture").strips.new(type="KEYFRAME")
    bag = strip.channelbag(slot, ensure=True)

    def write(path, values):
        for index, col in enumerate(zip(*values)):
            curve = bag.fcurves.new(data_path=path, index=index)
            curve.keyframe_points.add(len(col))
            for i, point in enumerate(curve.keyframe_points):
                point.co = (1 + duration * i / (len(col) - 1), col[i])
                point.interpolation = "LINEAR"
            curve.update()

    for name in names:
        offset = 3 + record["bones"].index(name) * 4
        rest = bones[name].matrix_local.to_quaternion()
        values = []
        for row in rows:
            delta = Quaternion(row[offset:offset+4]).normalized()
            rot = rest.inverted() @ delta @ rest
            if values and values[-1].dot(rot) < 0:
                rot.negate()
            values.append(rot)
        write(rig.pose.bones[name].path_from_id("rotation_quaternion"), values)
    if not upper:
        leg = bones["thigh.L"].length + bones["shin.L"].length
        rest = bones["hips"].matrix_local.to_quaternion()
        write(rig.pose.bones["hips"].path_from_id("location"),
              [rest.inverted() @ Vector(row[:3]) * leg for row in rows])
    track = anim.nla_tracks.new()
    track.name = action.name
    nla = track.strips.new(action.name, start, action)
    nla.action_slot = slot
    nla.extrapolation = "NOTHING"
    nla.blend_type = "REPLACE"
    nla.blend_in = nla.blend_out = blend
    return nla
