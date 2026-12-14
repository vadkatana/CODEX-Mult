"""Read-only capability inspection. No model approval or changes to the source file."""
import json
from pathlib import Path
import sys


def inspect(rig):
    from engine.cinema.motion_bank import PARENTS
    bones = rig.data.bones
    body = [o for o in rig.children_recursive if o.type == "MESH"]
    keys = sorted({k.name for o in body if o.data.shape_keys for k in o.data.shape_keys.key_blocks})
    mismatch = []
    for name, parent in PARENTS.items():
        bone = bones.get(name)
        if not bone or bone.length < .00001 or (bone.parent.name if bone.parent else None) != parent:
            mismatch.append(name)
    return dict(incompatible=mismatch, meshes=len(body),
                vertices=sum(len(o.data.vertices) for o in body),
                fingers=[b.name for b in bones if b.name.startswith("digit")],
                eyes=[b.name for b in bones if "eye" in b.name.lower()],
                controls=sorted(k for k in rig.keys() if type(rig[k]) is float),
                shape_keys=keys, secondary=[k for k in keys if k in ("Lift", "Wind", "Reveal")],
                deformers=sum(any(m.type=="ARMATURE" and m.object == rig for m in o.modifiers) for o in body),
                lengths={b.name:round(b.length,5) for b in bones if b.name in PARENTS})


if __name__ == "__main__":
    import bpy
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    rigs = [o for o in bpy.context.scene.objects if o.type=="ARMATURE"]
    if not rigs:
        raise ValueError("No character armature in scene")
    print(json.dumps({a.name: inspect(a) for a in rigs}, ensure_ascii=False, indent=2))
