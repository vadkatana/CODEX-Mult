from pathlib import Path
root=Path(__file__).resolve().parents[1]
for file in ['rendering/core','character/body','character/face','rigging/rig','animation/pose','rendering/studio']:
 p=root/'engine'/(file+'.py')
 exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'))


