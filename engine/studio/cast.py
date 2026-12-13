"""Character variants. The original datablocks are only used as templates."""
from geometry import *
def tone(name,h):
 def shadow(k):
  return ''.join(f'{min(255,int(int(h[n:n+2],16)*k+v)):02x}' for n,v in zip([0,2,4],[4,6,19]))
 return toon(name,shadow(.31),shadow(.61),h)
def dress(a,c,items):
 skin=tone('Complexion',c.get('skin','dfa780'))
 ramp=next(n for n in skin.node_tree.nodes if n.type=='VALTORGB').color_ramp
 for e,scale in zip(ramp.elements,[.53,.81,1.0]):
  v=col(c.get('skin','dfa780'));e.color=tuple(v[j]*scale**2.2+x for j,x in enumerate([.027,.023,.043]))+(1.,)
 coat=tone('Cotton',c.get('shirt','526483'));pants=tone('Twill',c.get('pants','463d58'));shoe=tone('Shoe',c.get('shoes','342638'))
 trim=toon('Trim','101122','222437','363c50')
 accent=c.get('accent','e8b44e');hat=c.get('accessory','none');jacket=c.get('clothes','jacket')=='jacket'
 for o,k in items:
  m=o.data.materials[0].name
  if m=='Graphite':o.data.materials[0]=pants
  if m=='Jersey':o.data.materials[0]=coat
  if m=='Oxford':o.data.materials[0]=shoe
  if m=='Porcelain':o.data.materials[0]=coat if jacket and k.startswith('Arm') else skin
  if k.startswith('Arm') and jacket:
   for v in o.data.vertices:
    sign=1 if v.co.x>0 else -1
    v.co.x+=(v.co.x-sign*(.97-.19*(v.co.z-2.8)))*.21
    v.co.y*=1.17
 if jacket:
  for d,l in [(1,'.L'),(-1,'.R')]:
   for z,h,m in [(2.718,.125,trim),(2.81,.043,accent)]:
    lathe('Wristband',[(d*.953,-.1,t,.147,.162) for t in (z,z+h)],m,a,'forearm'+l,14,.01)
   bind(rod('Piping',(d*.39,-.27,4.41),(d*.05,-.46,3.98),.061,accent,6,.018),a,'chest')
  lathe('Collar',[(0,0,4.23,.54,.408,.09),(0,0,4.52,.46,.358,-.094),(0,.03,4.68,.37,.31,-.113)],trim,a,'chest')
 if hat=='crop':
  lathe('Crop',[(0,.018,5.51,.678,.672,-.155),(0,.018,5.89,.667,.63,-.048),(.024,.03,6.11,.46,.46),(.09,.03,6.16,.22,.21)],trim,a)
  for j in range(-3,4):
   x=j*.16
   bind(rod('Locks',(x,-.21,5.94),(x+.19,-.49,6.24-.015*j*j),.18,trim,6,.02),a,'head')
  for d in (-1,1):bind(rod('Sideburn',(d*.624,-.18,5.69),(d*.635,-.144,5.24),.108,trim,6,.03),a,'head')
 elif hat=='hood':
  rows=[(4.62,.49,.5),(4.97,.736,.76),(5.43,.816,.84),(5.88,.742,.72),(6.13,.512,.59),(6.27,.1,.24)]
  vv=[];ff=[]
  for j,(z,r,h) in enumerate(rows):
   for t in range(19):
    angle=-1.05+t*(pi+2.10)/18
    vv.append((r*cos(angle),.07+h*sin(angle),z))
    p=j*19+t
    if j and t:ff.append((p-20,p-19,p,p-1))
  o=bind(geo('Cowl',vv,ff,coat),a,'head');o.data.materials.append(trim)
  u=o.modifiers.new('Lining','SOLIDIFY');u.thickness=.06;u.material_offset=1
  for j in (0,18):
   for k in range(5):bind(rod('Hood rim',vv[k*19+j],vv[(k+1)*19+j],.047,trim),a,'head')
 elif hat in ('beanie','cap'):
  lathe('Crown',[(0,.02,5.72,.673,.632),(0,.02,5.99,.64,.59),(0,.12,6.21,.41,.445),(0,.17,6.31,.16,.19)],coat,a)
  lathe('Band',[(0,0,5.64,.698,.68,-.06),(0,0,5.866,.703,.657,-.06)],trim,a)
  lathe('Stripe',[(0,0,z,.708,.682,-.06) for z in [5.732,5.771]],accent,a,outline=0)
  if hat=='cap':
   lathe('Visor',[(0,-.55,5.797,.59,.56,.052),(0,-.55,5.854,.602,.56,.052)],trim,a)
   for d in [-1,1]:
    lathe('Hair',[(d*.542,.13,4.81,.071,.104),(d*.576,.13,5.39,.163,.38),(d*.55,.08,5.73,.14,.33)],trim,a)
   lathe('Tail',[(0,.95,4.71,.12,.17),(.024,.93,5.04,.27,.25),(0,.72,5.55,.17,.17)],trim,a)
def shape(a,c):
 leg=c.get('legs',1);arm=c.get('arms',1);hd=c.get('head',1);width=c.get('build',1);sh=c.get('shoulders',1)
 def adjust(pt,key):
  x,y,z=pt;shift=(leg-1)*2.184
  part=key.split('.')[0]
  if part=='head':return x*hd,y*hd,5.4+(z-5.4)*hd+shift+.39*(hd-1)
  if part in ('upper_arm','forearm','hand','thumb','digit0','digit1','digit2','digit3'):
   z=4.23+(z-4.23)*arm;fac=sh
  else:fac=(1+min(1,max(0,(z-3)/1.15))*(sh-1))
  if part in ('thigh','shin','foot','hips'):z+=min(2.184,max(0,z-.336))*(leg-1)
  else:z+=shift
  return x*fac*width,y*width,z
 for o in a.children:
  if not o.vertex_groups:continue
  key=o.vertex_groups[0].name
  if o.data.shape_keys:
   for kb in o.data.shape_keys.key_blocks:
    for pt in kb.data:pt.co=adjust(pt.co,key)
  for v in o.data.vertices:v.co=adjust(v.co,key)
  o.data.update()
 b.context.view_layer.objects.active=a;a.select_set(True);b.ops.object.mode_set(mode='EDIT')
 for bone in a.data.edit_bones:
  bone.head=adjust(bone.head,bone.name);bone.tail=adjust(bone.tail,bone.name)
 b.ops.object.mode_set(mode='OBJECT');a.select_set(False)
def create(source,ident,c):
 a=source.copy();a.data=source.data.copy();a.name='Cast.'+ident;b.context.scene.collection.objects.link(a)
 items=[]
 for src in source.children:
  o=src.copy();o.data=src.data.copy();o.name=ident+'_'+src.name;o.parent=a
  o.modifiers['Pose'].object=a;b.context.scene.collection.objects.link(o)
  if o.data.shape_keys:
   for fc in o.data.shape_keys.animation_data.drivers:fc.driver.variables[0].targets[0].id=a
  items.append((o,src.name))
 a.scale=(c.get('height',1),)*3
 if c['preset']!='hero':dress(a,c,items);shape(a,c)
 else:
  porcelain=toon('Moon white','9296b9','c4cce5','fff8f1')
  for o,k in items:
   if o.data.materials[0].name=='Porcelain':o.data.materials[0]=porcelain
 return a

