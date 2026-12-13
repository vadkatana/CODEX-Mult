"""In Blender, check all release models and animation scenes without rendering."""
import bpy as b, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
paths=[root/'assets/characters/character.blend',root/'assets/characters/character_v2.blend',*sorted(root.glob('assets/animations/*.blend'))]
for p in paths:
    b.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    s=b.context.scene
    assert not b.data.libraries and not b.data.texts, p
    if p.parent.name=='animations':assert s.render.filepath.startswith('//'),(p,s.render.filepath)
    for name in set(b.utils.blend_paths(absolute=True, packed=False)):
        q=Path(name).resolve()
        assert q.is_relative_to(root) and q.exists(), (p,q)
    assert any(o.type=='ARMATURE' for o in s.objects), p
    print('OK',p.name,len(s.objects),s.frame_end,flush=True)

