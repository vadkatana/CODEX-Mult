import bpy as b, sys, time, random
from math import *
from mathutils import Vector as V,Quaternion as Q,Matrix
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=root/'renders/night'
code=root/'engine/night'
args=sys.argv[sys.argv.index('--')+1:]
mode=args[0];block=mode in ('block','metrics')
def run(file):
 p=code/(file+'.py')
 exec(compile(p.read_text(encoding='utf-8-sig'),str(p),'exec'),globals())
b.ops.wm.open_mainfile(filepath=str(root/'assets/characters/character.blend'))
s=b.context.scene;cam=s.camera;cam.data.type='PERSP'
s.frame_start=1;s.frame_end=240;s.render.fps=24
s.render.resolution_x,s.render.resolution_y=(480,270) if block else (960,540)
s.eevee.taa_render_samples=2 if block else (4 if mode=='proof' else 8)
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=18
s.render.use_simplify=True;s.render.simplify_subdivision_render=1
s.render.film_transparent=False
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.09,.105,.17,1)
hero=b.data.objects['Hero']
original=list(hero.children)
b.data.objects['Contact'].hide_render=True
b.data.objects['Contact'].hide_viewport=True
actors=[hero]
for name in ['Rook','Ash','Wire']:
 a=hero.copy();a.data=hero.data.copy();a.name=name;s.collection.objects.link(a);actors.append(a)
 for source in original:
  o=source.copy();o.data=source.data.copy();o.name=name+'_'+source.name
  o.parent=a;o.modifiers['Pose'].object=a;s.collection.objects.link(o)
  keys=o.data.shape_keys
  if keys:
   for fc in keys.animation_data.drivers:
    fc.driver.variables[0].targets[0].id=a
sizes=[1,1.04,.94,1.01]
for i,a in enumerate(actors):
 a.scale=(sizes[i],)*3
 for k in a.keys():
  if type(a[k])==float:a[k]=0.
def col(h):return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
def emit(h):
 name='flat_'+h
 if b.data.materials.get(name):return b.data.materials[name]
 m=b.data.materials.new(name);m.use_nodes=True;m.diffuse_color=col(h)
 n=m.node_tree;n.nodes.clear()
 e=n.nodes.new('ShaderNodeEmission');e.inputs[0].default_value=col(h)
 n.links.new(e.outputs[0],n.nodes.new('ShaderNodeOutputMaterial').inputs[0]);return m
def geo(name,v,f,m):
 data=b.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
 o=b.data.objects.new(name,data);s.collection.objects.link(o)
 data.materials.append(emit(m) if isinstance(m,str) else m)
 return o
def box(name,p,sz,m):
 v=[(p[0]+x*sz[0]/2,p[1]+y*sz[1]/2,p[2]+z*sz[2]/2) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 return geo(name,v,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m)
if block:
 box('road',(0,0,-.15),(70,60,.3),'424662')
 for x in (-11,11):box('buildings',(x,5,6),(3,21,12),'262837')
 box('corner',(5,11,6),(15,3,12),'353649')
 for i,a in enumerate(actors[1:]):
  for o in a.children:
   if o.name.endswith(('Tank','Arm.L','Arm.R')):o.data.materials[0]=emit(['742937','1f413f','30395e'][i])
else:run('art')
run('motion')
run('camera')
run('check' if mode=='metrics' else 'bake')



