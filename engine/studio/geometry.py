"""Mesh and cel helpers factored out of Phase 2."""
import bpy as b
from math import *
from mathutils import Vector as V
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
 o=b.data.objects.new(name,data);b.context.scene.collection.objects.link(o)
 data.materials.append(emit(m) if isinstance(m,str) else m)
 return o
def box(name,p,sz,m):
 v=[(p[0]+x*sz[0]/2,p[1]+y*sz[1]/2,p[2]+z*sz[2]/2) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 return geo(name,v,[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m)
def palette(name,base,tones):
 m=b.data.materials[base].copy();m.name=name
 ramp=next(n for n in m.node_tree.nodes if n.type=='VALTORGB').color_ramp
 for e,h,t in zip(ramp.elements,tones,[0,.25,.61]):e.color=col(h);e.position=t
 m.diffuse_color=col(tones[-1]);return m
def toon(name,*tones):return palette(name,'Porcelain',tones)
def bind(o,a,k):
 o.parent=a;vg=o.vertex_groups.new(name=k);vg.add(list(range(len(o.data.vertices))),1,'REPLACE')
 o.modifiers.new('Fit','ARMATURE').object=a
 return o
def lathe(name,rows,mat,actor=None,bone='head',n=20,outline=.018):
 v=[];faces=[]
 for j,(x,y,z,rx,ry,*extra) in enumerate(rows):
  for i in range(n):
   t=2*pi*i/n;v.append((x+rx*cos(t),y+ry*sin(t),z+(extra[0] if extra else 0)*sin(t)))
   p=j*n+i;q=j*n+(i+1)%n
   if j:faces.append((p-n,q-n,q,p))
 faces.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
 o=geo(name,v,faces,mat)
 if actor:bind(o,actor,bone)
 for p in list(o.data.polygons)[:-2]:p.use_smooth=True
 if outline:
  o.data.materials.append(b.data.materials['India']);u=o.modifiers.new('Ink','SOLIDIFY');u.thickness=outline;u.offset=1;u.use_flip_normals=True;u.material_offset=1
 return o
def rod(name,p1,p2,r,m,n=8,r2=None):
 p1,p2=V(p1),V(p2);axis=(p2-p1).normalized();u=axis.orthogonal().normalized();w=axis.cross(u)
 verts=[p+(u*cos(i*2*pi/n)+w*sin(i*2*pi/n))*radius for p,radius in [(p1,r),(p2,r if r2 is None else r2)] for i in range(n)]
 return geo(name,verts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(reversed(range(n))),tuple(range(n,2*n))],m)
def painter(name):
 m=b.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
 e=t.nodes.new('ShaderNodeEmission');e.location=(40,0)
 t.links.new(e.outputs[0],t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
 return m,t,e
def radial(name,h,amount,add=True):
 m,t,e=painter(name);m.surface_render_method='BLENDED'
 e.inputs[0].default_value=col(h)
 uv=t.nodes.new('ShaderNodeTexCoord');dist=t.nodes.new('ShaderNodeVectorMath');dist.operation='DISTANCE'
 dist.inputs[1].default_value=(.5,.5,0);t.links.new(uv.outputs['UV'],dist.inputs[0])
 ramp=t.nodes.new('ShaderNodeValToRGB');r=ramp.color_ramp
 r.elements[0].color=(1,1,1,1);r.elements[-1].position=.5;r.elements[-1].color=(0,0,0,1)
 for pos,k in ([(.063,.67),(.19,.21),(.31,.065)] if add else [(.25,.97),(.4,.55)]):
  a=r.elements.new(pos);a.color=(k,k,k,1)
 t.links.new(dist.outputs['Value'],ramp.inputs[0])
 transparent=t.nodes.new('ShaderNodeBsdfTransparent')
 mix=t.nodes.new('ShaderNodeAddShader' if add else 'ShaderNodeMixShader')
 if add:
  e.inputs[0].default_value=tuple(x*amount for x in col(h)[:3])+(1,)
  t.links.new(ramp.outputs[0],e.inputs[1])
 else:t.links.new(ramp.outputs[0],mix.inputs[0])
 t.links.new(transparent.outputs[0],mix.inputs[-2]);t.links.new(e.outputs[0],mix.inputs[-1])
 t.links.new(mix.outputs[0],next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
 return m
def card(p,w,h,m,vertical=True):
 v=[(u*w,0,v*h) if vertical else (u*w,v*h,0) for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
 o=geo('Light card' if vertical else 'Contact shadow',v,[(0,1,2,3)],m);o.location=p
 uv=o.data.uv_layers.new()
 for j,t in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[j].uv=t
 return o

