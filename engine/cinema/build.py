import sys,time,os,json
from pathlib import Path
here=Path(__file__).parent
sys.path[:0]=[str(here),str(here.parent/'studio'),str(here.parents[1])]
from story import *
from geometry import *
import cast,acting,portrait,camera,effects,district,lighting
from effects import show,insert
from engine.cinema.contract import C as cfg
job=Path(sys.argv[-1]);d=read(job/'plan.json');total=sum(sc['length'] for sc in d['scenes']);profiles_=profiles(d)
cues=read(job/'visemes.json')
b.ops.wm.open_mainfile(filepath=str(ROOT/C['characters']['hero']['model']))
s=b.context.scene;cam=s.camera;cam.data.type='PERSP';cam.data.ortho_scale=7;cam.data.dof.use_dof=True
s.frame_start=1;s.frame_end=total;s.render.fps=d['fps'];s.render.fps_base=1
s.render.resolution_x,s.render.resolution_y=d['resolution'];s.render.resolution_percentage=100
s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=cfg['profiles'][d['profile']][2]
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=18;s.render.use_simplify=True;s.render.simplify_subdivision_render=2
s.render.filepath=str(job/'frames')+'/';s.render.use_file_extension=True
src=b.data.objects['Hero'];sun=next(o for o in s.objects if o.type=='LIGHT')
sun.rotation_euler=V((.66,.47,-.82)).to_track_quat('-Z','Y').to_euler()
rim=lighting.lamp('Edge','SUN',(1,4,8),(-.7,-1,-.1));lights=lighting.setup(s,sun,rim)
actors={k:cast.create(src,k,p) for k,p in profiles_.items()}
for o in [*src.children,b.data.objects['Contact'],src]:b.data.objects.remove(o,do_unlink=True)
keys={k:portrait.finish(a,profiles_[k]) for k,a in actors.items()};portrait.paint()
for k,a in actors.items():
 a.rotation_mode='QUATERNION'
 if profiles_[k]['preset']=='hero' and not (job/'hero_library.blend').exists():
  lib=b.data.collections.new('Hero V2')
  for o in [a,*a.children]:lib.objects.link(o)
  b.data.libraries.write(str(job/'hero_library.blend'),{lib},fake_user=True,compress=True)
shadows=effects.contacts(actors);offset=0;issues=[];reach={};sample=set();history={};stats=[]
for scene_no,sc in enumerate(d['scenes']):
 first=offset+1;last=offset+sc['length']
 prev=set(s.objects);district.make(sc,cfg['props']);lighting.apply(s,lights,sc,first,last);b.context.view_layer.update()
 assets=set(s.objects)-prev;tree=camera.obstacles(assets)
 for o in assets:
  if len(d['scenes'])>1:show(o,first,last,total)
 for k,a in actors.items():
  for o in [a,*a.children,*shadows[k]]:
   o.hide_render=o.hide_viewport=(k not in sc['cast']);insert(o,first,'hide_render','hide_viewport')
 district.traffic(sc,offset,total)
 state=effects.make(sc,offset,total)
 for j,shot in enumerate(sc['cameras']):
  s.timeline_markers.new(shot['type']+' / '+shot['actor'],frame=offset+shot['at'])
  end=sc['cameras'][j+1]['at']-1 if j+1<len(sc['cameras']) else sc['length']
  sample.add(offset+(shot['at']+end)//2)
 paths=acting.tracks(actors,sc,profiles_,d['fps'])
 for f in range(1,sc['length']+1):
  F=f+offset
  if (job/'cancel').exists():sys.exit(0)
  marks=acting.act(actors,sc,f,profiles_,cues,keys,offset,d['fps'],paths)
  effects.feet(shadows,marks,F);effects.tick(f,F,sc,marks,state)
  camera.apply(cam,s,sc,f,F,marks,tree,issues,history)
  for k,pt in marks.items():reach[k]=max(reach.get(k,0),pt['error.L'],pt['error.R'])
  stats.append({k:{p:list(v) if isinstance(v,V) else v for p,v in pt.items() if isinstance(v,(V,str))} for k,pt in marks.items()})
 offset=last
 s.frame_set(last)
lighting.grade(s,d);s.frame_set(1)
b.context.view_layer.objects.active=next(iter(actors.values()))
for o in list(b.context.selected_objects):o.select_set(False)
for screen in b.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
(job/'checks.json').write_text(json.dumps(dict(framing=issues,ik_error=reach,preview=sorted(sample)),indent=2))
(job/'marks.json').write_text(json.dumps(stats))
b.ops.wm.save_as_mainfile(filepath=str(job/'building.blend'))
os.replace(job/'building.blend',job/'scene.blend')

