"""Optional Blender test with the licensed local CMU files, no downloads.
Pass their directory after --. Temporary FBX files stay in that directory.
"""
import hashlib
import json
from math import atan2, degrees
from pathlib import Path
import sys
import tempfile

import bpy
import addon_utils
from mathutils import Quaternion, Vector

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/"scripts"))
from capture import TAKES, extract

folder = Path(sys.argv[-1]).resolve()
data = json.loads((root/"catalog/strides.json").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory(dir=folder) as temp:
    for gait, (name, a, b, c, lead, sha) in TAKES.items():
        path = folder / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
        direct = extract(path, data["parents"], a, b, c, lead)
        # Re-import the same motion through FBX. Keep all auxiliary bones,
        # the reference pose, original sample rate and absolute frame numbers.
        addon_utils.enable("io_scene_fbx")
        bpy.context.scene.frame_end = c+1
        fbx = Path(temp)/(gait+".fbx")
        bpy.ops.export_scene.fbx(filepath=str(fbx), object_types={"ARMATURE"},
                                add_leaf_bones=False, bake_anim_use_all_actions=False,
                                bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0)
        via_fbx = extract(fbx, data["parents"], a, b, c, lead)
        for label, clip in (("BVH", direct), ("FBX", via_fbx)):
            expected = data[gait]
            assert abs(clip["seconds"] - expected["seconds"]) < .0001
            assert abs(clip["stride"] - expected["stride"]) < .001
            assert len(clip["knots"]) == len(expected["knots"])
            delta = angle = 0.
            for x, y in zip(clip["knots"], expected["knots"]):
                delta = max(delta, (Vector(x[:3])-Vector(y[:3])).length)
                for k in range(3,len(x),4):
                    dif = Quaternion(x[k:k+4]).rotation_difference(Quaternion(y[k:k+4]))
                    # Preserve small rotations for which float32 cos(theta) rounds to 1.
                    angle = max(angle, degrees(2*atan2(Vector(dif[1:]).length, abs(dif.w))))
            print(gait, label, "root (leg lengths)", delta, "angle (deg)", angle, flush=True)
            assert delta < .001 and angle < .25
print("OK")
