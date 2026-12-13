def key(obj,*props):
 for p in props:obj.keyframe_insert(data_path=p,frame=f)
def animate(f):
 plans,poses=cast(f)
 for i,a in enumerate(actors):
  a.location=plans[i][0];a.rotation_mode='QUATERNION';a.rotation_quaternion=plans[i][1]
  key(a,'location','rotation_quaternion')
  for k,q in poses[i][0].items():
   p=a.pose.bones[k]
   if p.rotation_quaternion.dot(q)<0:q.negate()
   p.rotation_quaternion=q;key(p,'rotation_quaternion')
 camera(f);key(cam,'location','rotation_quaternion');key(cam.data,'lens')
 if not block:detail(f,plans,poses)
 if f in (92,118,145,180,204):
  for i,(_,m) in enumerate(poses[:2]):
   print(f,i,' '.join(k+':'+str(tuple(round(e,2) for e in v) if isinstance(v,V) else round(v,2)) for k,v in m.items() if not k.startswith('thigh')),flush=True)
proof=[1,30,51,67,80,89,92,97,108,118,135,145,156,166,175,180,188,198,205,216,240]
test=list(map(int,args[1].split(','))) if len(args)>1 and args[1] else proof
folder=out/('block' if block else 'patch' if mode=='patch' else 'frames' if mode=='final' else 'proof')
for f in range(1,241):animate(f)
if mode=='metrics':sys.exit(0)
s.frame_set(1)
s.render.filepath=str(out/'frames' if mode=='patch' else folder)+'/'
for obj in s.objects:obj.select_set(False)
hero.select_set(True);b.context.view_layer.objects.active=hero
for screen in b.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
b.ops.wm.save_as_mainfile(filepath=str(root/'scenes'/('night_'+mode+'.blend')))
if mode=='patch':
 test=list(range(20,78))+list(range(93,115))
for f in (range(1,241) if mode=='final' else test):
 p=folder/('%04d.png'%f)
 if mode in ('final','patch') and p.exists() and p.read_bytes()[-8:-4]==b'IEND':continue
 t=time.perf_counter();s.frame_set(f);s.render.filepath=str(p)
 b.ops.render.render(write_still=True)
 print('FRAME',f,round(time.perf_counter()-t,4),flush=True)


