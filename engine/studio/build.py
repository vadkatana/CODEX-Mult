"""Compile any validated director story into one editable .blend."""
import sys,time,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from story import *
from geometry import *
import cast,motion,lens,effects,world
from effects import show,insert
job=Path(sys.argv[-1]);d=read(job/'story.json');total=validate(d);profiles_=profiles(d)
lips=read(job/'lips.json')
b.ops.wm.open_mainfile(filepath=str(ROOT/C['characters']['hero']['model']))
s=b.context.scene;cam=s.camera;cam.data.type='PERSP';cam.data.ortho_scale=7
s.frame_start=1;s.frame_end=total;s.render.fps=d['fps']
s.render.resolution_x,s.render.resolution_y=d['resolution'];s.render.resolution_percentage=100
s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=6
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=18;s.render.use_simplify=True;s.render.simplify_subdivision_render=1
s.render.filepath=str(job/'frames')+'/';s.render.use_file_extension=True
src=b.data.objects['Hero'];sun=next(o for o in s.objects if o.type=='LIGHT')
sun.rotation_euler=V((.66,.47,-.82)).to_track_quat('-Z','Y').to_euler()
b.ops.object.light_add(type='SUN');rim=b.context.object;rim.data.energy=1.27;rim.data.use_shadow=False
rim.rotation_euler=V((-.7,-1,-.12)).to_track_quat('-Z','Y').to_euler()
actors={k:cast.create(src,k,p) for k,p in profiles_.items()}
for o in [*src.children,b.data.objects['Contact'],src]:b.data.objects.remove(o,do_unlink=True)
for a in actors.values():a.rotation_mode='QUATERNION'
shadows=effects.contacts(actors);offset=0;issues=[];reach={};sample=set()
for scene_no,sc in enumerate(d['scenes']):
 prev=set(s.objects);world.make(sc);b.context.view_layer.update()
 assets=set(s.objects)-prev;tree=lens.obstacles(assets)
 first=offset+1;last=offset+sc['length']
 for o in assets:
  if len(d['scenes'])>1:show(o,first,last,total)
 for k,a in actors.items():
  for o in [a,*a.children,*shadows[k]]:
   o.hide_render=o.hide_viewport=(k not in sc['cast']);insert(o,first,'hide_render','hide_viewport')
 state=effects.make(sc,offset,total)
 light=sc.get('lighting',{});cfg=C['locations'][sc['location']]
 sun.data.energy=3.45*light.get('strength',cfg.get('light',1));sun.data.color=col(light.get('color','ffffff'))[:3]
 sky=s.world.node_tree.nodes.get('Background').inputs[0];sky.default_value=col('acdeff' if cfg['kit']=='street' else '465882')
 for fi in (first,last):
  insert(sun.data,fi,'energy','color');insert(sky,fi,'default_value')
 for shot in sc['cameras']:
  s.timeline_markers.new(shot['type']+' / '+shot['actor'],frame=offset+shot['at'])
  sample.add(min(offset+shot['at']+3,last))
 for f in range(1,sc['length']+1):
  F=f+offset
  if (job/'cancel').exists():sys.exit(0)
  marks=motion.act(actors,sc,f,profiles_,lips,offset,d['fps'])
  effects.feet(shadows,marks,F);effects.tick(f,F,sc,marks,state)
  lens.apply(cam,s,sc,f,F,marks,tree,issues)
  for k,pt in marks.items():
   reach[k]=max(reach.get(k,0),pt['error.L'],pt['error.R'])
  if sc.get('transition')=='fade':
   n=min(8,sc['length']/4);s.view_settings.exposure=-7*(1-min(1,min(f-1,sc['length']-f)/n))**2
  else:s.view_settings.exposure=0.
  if f<=10 or f>=sc['length']-9:insert(s.view_settings,F,'exposure')
 offset=last
 s.frame_set(last)
s.frame_set(1)
b.context.view_layer.objects.active=next(iter(actors.values()))
for o in list(b.context.selected_objects):o.select_set(False)
for screen in b.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
(job/'checks.json').write_text(json.dumps(dict(framing=issues,ik_error=reach,preview=sorted(sample)),indent=2))
b.ops.wm.save_as_mainfile(filepath=str(job/'building.blend'))
os.replace(job/'building.blend',job/'scene.blend')

