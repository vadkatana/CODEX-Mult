import bpy as b, math, sys, time
from math import sin,cos,pi,sqrt
from mathutils import Vector,Matrix
from pathlib import Path
start=time.perf_counter()
# root is provided by scripts/build.py
mode=sys.argv[-1]
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='BLENDER_EEVEE'
s.eevee.taa_render_samples=4
s.render.resolution_percentage=100
s.render.fps=24
s.view_settings.view_transform='Standard'
s.world=b.data.worlds.new('Paper')
s.world.color=(.84,.77,.71)
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.89,.83,.77,1)
def color(h):return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
def material(name,*colors):
 m=b.data.materials.new(name);m.use_nodes=True;m.diffuse_color=color(colors[-1])
 t=m.node_tree;t.nodes.clear()
 def node(k,x):
  a=t.nodes.new('ShaderNode'+k);a.location=(x,0);return a
 def link(a,c):t.links.new(a.outputs[0],c.inputs[0])
 e=node('Emission',80);link(e,node('OutputMaterial',300))
 if len(colors)==1:e.inputs[0].default_value=color(colors[0])
 else:
  d=node('BsdfDiffuse',-730);q=node('ShaderToRGB',-530);r=node('ValToRGB',-320)
  link(d,q);link(q,r);link(r,e)
  ramp=r.color_ramp;ramp.interpolation='CONSTANT';ramp.elements[1].position=.70;ramp.elements.new(.42)
  for a,h in zip(ramp.elements,colors):a.color=color(h)
 return m
ink=material('India','09080e');ink.use_backface_culling=True
black=material('Carbon','0a090e')
skin=material('Porcelain','928996','beb4be','fff9f5')
tee=material('Jersey','09090d','16151a','252429')
gray=material('Graphite','35333a','514e55','706b70')
leather=material('Oxford','101014','201f22','38363a')
fold=material('Seam','302d34')
parts=[]
def mesh(name,v,f,m,group,w=.026,sub=2):
 data=b.data.meshes.new(name);data.from_pydata(v,[],f);data.update()
 o=b.data.objects.new(name,data);s.collection.objects.link(o);data.materials.append(m)
 for p in data.polygons:p.use_smooth=True
 if group:
  parts.append(o)
  for i,pt in enumerate(v):
   weights=group(*pt) if callable(group) else {group:1}
   for k,a in weights.items():
    if a>0:(o.vertex_groups.get(k) or o.vertex_groups.new(name=k)).add([i],a,'REPLACE')
  o.modifiers.new('Pose','ARMATURE').use_deform_preserve_volume=True
 if sub:
  u=o.modifiers.new('Surface','SUBSURF');u.levels=1;u.render_levels=sub
 if w and mode!='clean':
  data.materials.append(ink);u=o.modifiers.new('Ink','SOLIDIFY');u.thickness=w;u.offset=1;u.use_flip_normals=True;u.material_offset=1
 return o
def loft(name,rows,m,g,w=.026,n=24):
 v=[];f=[]
 for j,(z,x,y,a,c,*extra) in enumerate(rows):
  for i in range(n):
   t=2*pi*i/n;h=extra[0] if extra else 0
   k=1+abs(h)*(.062*sin(6*t+z*4)+.04*cos(9*t-z))
   v.append((x+a*cos(t)*k,y+c*sin(t)*k,z+h*.073*sin(2*t+z*3)))
   p=j*n+i;q=j*n+(i+1)%n
   if j:f.append((p-n,q-n,q,p))
 f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
 return mesh(name,v,f,m,g,w)
def oval(name,x,y,z,a,c,d,m,g,w=.02):
 return loft(name,[(z+d*sin(t),x,y,a*cos(t),c*cos(t)) for t in [-1.56+i*3.12/16 for i in range(17)]],m,g,w,32)
def line(name,points,m,g):
 v=[];f=[]
 for j,(*pt,r) in enumerate(points):
  u=Vector(points[min(j+1,len(points)-1)][:3])-Vector(points[max(j-1,0)][:3])
  a=u.orthogonal().normalized() if abs(u.normalized().y)>.98 else u.cross(Vector((0,1,0))).normalized()
  c=u.cross(a).normalized()
  for i in range(8):
   t=i*pi/4;v.append(Vector(pt)+r*(a*cos(t)+c*sin(t)))
   p=j*8+i;q=j*8+(i+1)%8
   if j:f.append((p-8,q-8,q,p))
 return mesh(name,v,f,m,g,0)
def blend(a,c,z0,width=.16):
 def weights(x,y,z):
  k=max(0,min(1,.5+(z-z0)/(2*width)));return {a:k,c:1-k}
 return weights
