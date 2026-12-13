"""Reopen a compiled scene, check facial driver targets and fixed foot windows."""
import json,bpy as b
from pathlib import Path
p=Path(b.data.filepath).parent
story=json.loads((p/'story.json').read_text(encoding='utf8'))
lips=json.loads((p/'lips.json').read_text())
s=b.context.scene;cast={k:b.data.objects['Cast.'+k] for k in story['characters']}
assert s.frame_end==sum(x['length'] for x in story['scenes'])
assert len(s.timeline_markers)==sum(len(x['cameras']) for x in story['scenes'])
info={}
for name,a in cast.items():
 assert len(a.pose.bones)==29
 keys=[o.data.shape_keys for o in a.children if o.type=='MESH' and o.data.shape_keys]
 drivers=[fc for key in keys for fc in key.animation_data.drivers]
 assert all(fc.driver.variables[0].targets[0].id==a for fc in drivers)
 record=info[name]={'drivers':len(drivers),'stance_max':0.,'samples':0}
 if name in lips:
  curve=lips[name];f=max(range(len(curve)),key=curve.__getitem__)+1
  s.frame_set(f)
  val=next(d.key_blocks['open'].value for d in keys if 'open' in d.key_blocks)
  record.update(speech_frame=f,open=round(val,4))
  assert val>.1
offset=0
for sc in story['scenes']:
 last={}
 for f in range(1,sc['length']+1,3):
  s.frame_set(f+offset)
  for k in sc['cast']:
   a=cast[k]
   if any(e['actor']==k and e['do'] in ['walk','run','jump','turn','fall','rise'] and e['at']-3<=f<=e['end']+3 for e in sc.get('actions',[])):
    last.pop(k,None);continue
   pts=[a.matrix_world@a.pose.bones['foot.'+side].head for side in ['L','R']]
   if k in last:
    err=max((x-y).length for x,y in zip(pts,last[k]))
    info[k]['stance_max']=max(info[k]['stance_max'],err);info[k]['samples']+=1
   else:last[k]=pts
 offset+=sc['length']
print('Rig checks',info,flush=True)
(p/'rig_checks.json').write_text(json.dumps(info,indent=2))

