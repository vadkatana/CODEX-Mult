"""Read back baked keys and projection data from the saved Blender file."""
import bpy as b, sys, json, math
from pathlib import Path
s=b.context.scene;job=Path(b.data.filepath).parent
read=lambda k:json.loads((job/k).read_text(encoding='utf8'))
d=read('plan.json');cues=read('visemes.json');marks=read('marks.json')
assert s.render.fps==d['fps'] and s.render.fps_base==1
assert s.frame_end==len(marks)
errors=0.;peak=0.;peak_frame=0;worst=0;shapes=set()
for f in range(1,s.frame_end+1):
 s.frame_set(f)
 for role,row in marks[f-1].items():
  a=b.data.objects['Cast.'+role]
  for side in ['L','R']:
   n='foot.'+side;ankle=a.matrix_world@a.pose.bones[n].head
   errors=max(errors,math.dist(ankle,row[n]))
  o=b.data.objects['Cast.'+role+'.Viseme'];keys=o.data.shape_keys.key_blocks
  values=cues.get(role,{}).get(str(f))
  if values is not None:
   for name in ['open','A','O','U','I','E','MBP','FV','mid']:
    v=keys[name].value;worst=max(worst,abs(v-values.get(name,0)))
    if v>.2:shapes.add(name)
    if name=='MBP' and v>peak:peak=v;peak_frame=f
assert errors<.001 and worst<.002 and peak>.72,(errors,worst,peak)
report=dict(checked_frames=s.frame_end,max_ankle_error=errors,worst_key_error=worst,strongest_mbp=peak,mbp_frame=peak_frame,shapes=sorted(shapes))
print(report)
(job/'rig_qc.json').write_text(json.dumps(report,indent=2),encoding='utf8')

