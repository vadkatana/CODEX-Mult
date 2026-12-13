import bpy as b,time,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1]
for name in ['assets/characters/character.blend','scenes/take.blend']:
 t=time.perf_counter()
 b.ops.wm.open_mainfile(filepath=str(r/name))
 s=b.context.scene;rig=b.data.objects['Hero']
 b.context.view_layer.update()
 print(name,'load',time.perf_counter()-t,'bones',len(rig.pose.bones),'mesh',sum(o.type=='MESH' for o in s.objects))
 assert all(o.parent==rig for o in s.objects if o.modifiers.get('Pose'))
 if 'take' not in name:continue
 for side,start,end in [('R',1,17),('L',17,33),('R',33,49),('L',49,120),('R',49,120)]:
  pts=[]
  for f in range(start,end+1):
   s.frame_set(f)
   p=rig.pose.bones['foot.'+side]
   pts.append((rig.matrix_world@p.head,rig.matrix_world@p.tail))
  print(side,start,end,'max drift',max((v-pts[0][j]).length for pair in pts for j,v in enumerate(pair)))

