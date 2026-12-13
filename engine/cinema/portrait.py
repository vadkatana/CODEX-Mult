"""Curved mouth geometry with ten timed visemes. One mesh for ink, enamel and tongue."""
from geometry import *
forms={'rest':(.143,.013,0,0),'open':(.126,.073,.14,.23),'A':(.145,.116,.16,.28),
 'O':(.098,.108,.04,.16),'U':(.074,.073,.01,.12),'I':(.171,.046,.53,.06),
 'E':(.163,.077,.29,.2),'MBP':(.135,.021,0,0),'FV':(.14,.041,.56,0),'mid':(.132,.037,.13,.06)}
def mouth(a,c):
 hd=c.get('head',1);shift=(c.get('legs',1)-1)*2.184+.39*(hd-1)
 faces=[];materials=[]
 def vertices(kind,create=False):
  w,h,tooth,tongue=forms.get(kind,forms['rest'])
  vv=[]
  for layer in range(3):
   for j in range(25):
    t=(j-12)/12
    x=t*w*(1 if layer==0 else .76 if layer==1 else .63)
    r=sqrt(max(.002,1-(x/w)**2));d=sqrt(max(0.,1-t*t))
    mid=5.135-.14*h+.009*(x/w)**2
    if kind=='smile':mid+=.064*t*t-.015
    if kind=='frown':mid+=.014-.047*t*t
    if kind=='smirk':mid+=.036*t
    if kind=='MBP':mid-=.015*t*t
    low,high=mid-h*r,mid+h*r
    if layer==1:low,high=high-h*(.18+tooth*d*1.1),high-h*.18
    elif layer==2:low,high=low+h*.12,low+h*(.12+tongue*d*1.25)
    for z in [low,high]:
     y=-.658*sqrt(max(.03,1-(x/.677)**2-((z-5.4)/.655)**2))-.013-.004*layer
     vv.append((x*hd,y*hd,5.4+(z-5.4)*hd+shift))
    if create and j:
     i=len(vv)-4;faces.append((i,i+2,i+3,i+1));materials.append(layer)
  return vv
 for o in list(a.children):
  if o.name.endswith('_Mouth'):b.data.objects.remove(o,do_unlink=True)
 o=bind(geo(a.name+'.Viseme',vertices('rest',True),faces,'150f1d'),a,'head')
 for color in ('fff1df','da6471'):o.data.materials.append(emit(color))
 for p,i in zip(o.data.polygons,materials):p.material_index=i
 o.shape_key_add(name='rest')
 for kind in [*list(forms)[1:],'smile','smirk','frown']:
  key=o.shape_key_add(name=kind,from_mix=False)
  for v,p in zip(key.data,vertices(kind)):v.co=p
 return o.data.shape_keys.key_blocks
def pose(keys,a,cues,f):
 for k in list(keys)[1:]:
  if k.name in ('smile','smirk','frown'):value=a.get(k.name,0)*(.62 if cues is not None else 1)
  elif cues is None:value=a.get('open',0) if k.name=='O' else 0
  else:value=cues.get(k.name,0.)
  k.value=value;k.keyframe_insert(data_path='value',frame=f)
def finish(a,c):
 for o in a.children:
  if any('_'+k in o.name for k in ['Head','Arm','Palm','Finger','Trouser','Tank','Vamp','Thumb']):
   for p in o.data.polygons:p.use_smooth=True
   sub=next((m for m in o.modifiers if m.type=='SUBSURF'),None)
   if sub:sub.render_levels=2
   if '_Arm' in o.name or '_Palm' in o.name:
    for v in o.data.vertices:
     if v.co.z>3.64:v.co.y*=1+.075*exp(-((v.co.z-4.1)/.32)**2)
     if '_Palm' in o.name:v.co.y-=.019*max(0.,(2.7-v.co.z)/.31)
   for mod in o.modifiers:
    if mod.type=='SOLIDIFY':mod.use_even_offset=False
 if c['preset']=='hero':
  for sign,side in [(1,'.L'),(-1,'.R')]:
   for i in range(3):
    y=-.28+i*.08;z=.26+i*.04
    bind(rod('Waxed lace',(sign*.421,y,z),(sign*.63,y,z+.012),.013,'41485e',6),a,'foot'+side)
   for z in (.61,1.21):
    bind(rod('Cloth crease',(sign*.3,-.153,z+.088),(sign*.514,-.263,z),.014,'313545',6,.003),a,'shin'+side)
   bind(rod('Tank rib',(sign*.279,-.21,4.418),(sign*.459,-.231,4.405),.014,'36384b',6,.004),a,'chest')
 return mouth(a,c)
def paint():
 for m in b.data.materials:
  if not m.node_tree:continue
  for n in m.node_tree.nodes:
   if n.type!='VALTORGB':continue
   ramp=n.color_ramp
   if ramp.interpolation!='CONSTANT' or len(ramp.elements)!=3:continue
   base=[tuple(e.color) for e in ramp.elements]
   name=m.name.split('.')[0]
   if name=='Moon white':base=list(map(col,['848ebc','c7d7f0','fff9ec']))
   if name=='Jersey':base=list(map(col,['0d0e18','171827','303145']))
   if name=='Oxford':base=list(map(col,['0b0a15','181a28','42435a']))
   if name=='Graphite':base=list(map(col,['2b3045','484d63','707489']))
   ramp.interpolation='EASE'
   for e,t,color in zip(ramp.elements,(0,.439,.787),base):e.position=t;e.color=color
   for t,i in [(.211,0),(.585,1)]:
    e=ramp.elements.new(t);e.color=base[i]
   # A narrow, cool edge reflection on the lit silhouette.
   if name in ('Moon white','Graphite','Jersey','Cotton','Twill','Complexion','Oxford'):
    tree=m.node_tree;link=next(iter(n.outputs[0].links));dest=link.to_socket
    layer=tree.nodes.new('ShaderNodeLayerWeight');layer.inputs[0].default_value=.35
    power=tree.nodes.new('ShaderNodeMath');power.operation='POWER';power.inputs[1].default_value=4.8
    tree.links.new(layer.outputs['Facing'],power.inputs[0])
    mix=tree.nodes.new('ShaderNodeMixRGB');mix.blend_type='ADD';mix.inputs[2].default_value=(.105,.18,.27,1)
    tree.links.new(power.outputs[0],mix.inputs[0]);tree.links.new(n.outputs[0],mix.inputs[1]);tree.links.new(mix.outputs[0],dest)

