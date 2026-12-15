"""Optional per-rig channel bindings. No expression evaluator or arbitrary data paths."""
from functools import lru_cache
import json
import math

CHANNELS = set("blink left right wide open frown smile smirk raise.L raise.R lower.L lower.R "
               "worry.L worry.R breath beat nod tilt look".split())


@lru_cache(maxsize=32)
def parse(raw):
    rows = json.loads(raw)
    if not isinstance(rows,list) or len(rows)>128:
        raise ValueError("Check tf_expression_map")
    seen = set()
    for r in rows:
        if (not isinstance(r,dict) or set(r)-{"channel","shape","bone","key","gain","offset"}
                or r.get("channel") not in CHANNELS or ("shape" in r)==("bone" in r)
                or not all(isinstance(s,str) and 1<=len(s)<=100 for s in
                           (r.get("key"),r.get("shape",r.get("bone"))))
                or not all(type(v) in (float,int) and math.isfinite(v) and abs(v)<=100
                           for v in (r.get("gain",1),r.get("offset",0)))):
            raise ValueError("Invalid expression binding")
        dest = r.get("shape"),r.get("bone"),r["key"]
        if dest in seen:
            raise ValueError("Ambiguous expression target")
        seen.add(dest)
    return rows


def apply(rig,face,angles,breath,beat,frame):
    raw = rig.get("tf_expression_map")
    if not raw:
        return
    channels = dict(face,breath=breath,beat=beat,nod=angles[2],look=angles[3],tilt=angles[4])
    for row in parse(raw):
        value = row.get("offset",0)+row.get("gain",1)*channels.get(row["channel"],0)
        name = row["key"]
        if "shape" in row:
            # Local tags survive Blender suffixes when several characters share mesh names.
            candidates = [o for o in rig.children_recursive if o.type=="MESH"
                          and o.get("tf_face_id",o.name)==row["shape"]]
            if len(candidates)!=1 or not candidates[0].data.shape_keys or candidates[0].data.users>1:
                raise ValueError("Need one independent face mesh "+row["shape"])
            block = candidates[0].data.shape_keys.key_blocks.get(name)
            if not block or block==block.id_data.reference_key:
                raise ValueError("Missing or basis Shape Key "+name)
            block.value = max(block.slider_min,min(block.slider_max,value))
            block.keyframe_insert(data_path="value",frame=frame)
        else:
            import bpy
            control = rig.pose.bones.get(row["bone"])
            if not control or not isinstance(control.get(name),float):
                raise ValueError("Missing numeric FK control "+name)
            control[name] = float(value)
            control.keyframe_insert(data_path='["'+bpy.utils.escape_identifier(name)+'"]',frame=frame)
