"""Non-destructive Blender 5 Action generation from the same Studio bank as Strides."""
from mathutils import Quaternion, Vector, Matrix
import bpy

from engine.cinema import motion_bank as bank


def layer(rig, key, start, *, frames=None, blend=4, upper=True, mapping=None):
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
    target = mapping if mapping is not None else {k:k for k in bank.PARENTS}
    if set(target)!=set(bank.PARENTS) or len(set(target.values()))!=len(target):
        raise ValueError("Provide 19 distinct target names")
    if mapping is not None and upper:
        raise ValueError("Rest-space conversion requires a full body strip")
    for name in names:
        key_name = target[name]
        if key_name not in bones or rig.pose.bones[key_name].rotation_mode != "QUATERNION":
            raise ValueError("Need a quaternion FK bone: " + key_name)
        parent = bones[key_name].parent
        if mapping is not None:
            while parent and parent.name not in target.values():
                parent = parent.parent
        if (parent.name if parent else None) != target.get(bank.PARENTS[name]):
            raise ValueError("Incompatible parent for " + name)
    # Derive the target axes from its hips and spine. Unmapped helpers must be neutral.
    orientation = Quaternion()
    align = {k: Quaternion() for k in bank.PARENTS}
    if mapping is not None:
        def head(name):
            return bones[target[name]].head_local
        z = (head("neck")-head("hips")).normalized()
        y = z.cross(head("thigh.L")-head("thigh.R")).normalized()
        if min(z.length,y.length)<.9:
            raise ValueError("Degenerate target skeleton")
        orientation = Matrix((y.cross(z),y,z)).transposed().to_quaternion()
        for side, sign in ((".L",1),(".R",-1)):
            for kind in ("upper_arm","forearm","hand","thigh","shin"):
                name = kind+side
                bone = bones[target[name]]
                axis = Vector((0,0,-1)) if kind in ("thigh","shin") else Vector((sign,0,0))
                align[name] = (bone.tail_local-bone.head_local).rotation_difference(orientation @ axis)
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
        rest = bones[target[name]].matrix_local.to_quaternion()
        values = []
        for row in rows:
            delta = Quaternion(row[offset:offset+4]).normalized()
            if mapping is not None:
                parent = bank.PARENTS[name]
                delta = orientation @ delta @ orientation.inverted() @ align[name]
                if parent:
                    delta = align[parent].inverted() @ delta
            rot = rest.inverted() @ delta @ rest
            if values and values[-1].dot(rot) < 0:
                rot.negate()
            values.append(rot)
        write(rig.pose.bones[target[name]].path_from_id("rotation_quaternion"), values)
    if not upper:
        leg = bones[target["thigh.L"]].length + bones[target["shin.L"]].length
        rest = bones[target["hips"]].matrix_local.to_quaternion()
        write(rig.pose.bones[target["hips"]].path_from_id("location"),
              [rest.inverted() @ orientation @ Vector(row[:3]) * leg for row in rows])
    track = anim.nla_tracks.new()
    track.name = action.name
    nla = track.strips.new(action.name, start, action)
    nla.action_slot = slot
    nla.extrapolation = "NOTHING"
    nla.blend_type = "REPLACE"
    nla.blend_in = nla.blend_out = blend
    return nla
