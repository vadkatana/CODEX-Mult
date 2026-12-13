from geometry import *
from skeleton import E,clamp,smooth,rz
import random
def insert(obj,f,*keys):
 for key in keys:obj.keyframe_insert(data_path=key,frame=f)
def show(o,lo,hi,N):
 for f,h in [(1,True),(max(1,lo-1),True),(lo,False),(hi,False),(hi+1,True)]:
  o.hide_render=h;o.hide_viewport=h;insert(o,f,'hide_render','hide_viewport')
def particles(kind,count,color,rng):
 vv=[];ff=[]
 for j in range(count):
  r=rng.random;ang=2*pi*r()
  if kind in ('rain','snow','dust'):
   p=V((r()*20-10,r()*11-4,r()*12-2))
   v=V((-.091,.02,-.425)) if kind=='rain' else V((0,0,.028+r()*.061))
   w=V((.008 if kind=='rain' else .018+r()*.014,0,0))
  else:
   v=V((cos(ang),0,sin(ang)))
   if kind in ('sparks','splash'):v=V((r()-.5,r()*.51,max(.06,r()) if kind=='splash' else r()-.84))
   elif kind=='speed':v=V((1,0,0))
   p=v*(.22+r()*2.9) if kind!='speed' else V((r()*13-6,0,r()*5-2.5))
   v*=.111+r()*(1.9 if kind in ('impact','speed') else .59)
   w=V((-v.z,0,v.x)).normalized()*.039 if abs(v.z)>.01 else V((0,0,.028))
   if kind=='impact':w=V((-sin(ang),0,cos(ang)))*.045
  q=len(vv);vv.extend([p-w,p+v,p+w,p-v*.25]);ff.append((q,q+1,q+2,q+3))
 return geo(kind,vv,ff,color)
def make(sc,offset,total):
 rng=random.Random(236)
 lamps=[];cards=[]
 for event in sc.get('effects',[]):
  typ=event['type'];start=offset+event['at'];end=offset+event['end']
  pos=V(event.get('position',[0,0,0] if typ=='rain' else [0,0,3]))
  h=event.get('color',{'rain':'6583ac','smoke':'515263','fire':'ff711b','sparks':'ffba4b','splash':'87abc1','light':'ffdd99','dust':'af9876','fog':'434951'}.get(typ,'ffedc8'))
  if typ in ('light','flash','fire','impact'):
   lamp=b.data.lights.new(typ,'POINT');lamp.color=col(h)[:3];lamp.shadow_soft_size=1;lamp.use_shadow=False
   o=b.data.objects.new(typ,lamp);b.context.scene.collection.objects.link(o);o.location=pos;show(o,start,end,total)
   lamps.append((o,event))
  if typ in ('flash','impact','light','fog','smoke','fire'):
   n={'fire':9,'smoke':7,'fog':4}.get(typ,1)
   strength={'fire':.63,'smoke':.23,'fog':.49,'light':.19}.get(typ,1.42)
   m=radial(typ,h,strength)
   for j in range(n):
    w={'fog':14,'smoke':3.74,'fire':1.68,'flash':13,'light':6}.get(typ,3.83)
    o=card(pos,w,w*1.12,m);show(o,start,end,total)
    cards.append((o,event,j,n,False))
  if typ in ('rain','snow','dust','speed','impact','sparks','splash'):
   for j in range(4):
    o=particles(typ,max(1,int(event.get('amount',38)/4)),h if j else ('fff1b7' if typ=='sparks' else h),rng)
    show(o,start,end,total);cards.append((o,event,j,4,True))
 return lamps,cards
def tick(f,F,scene,marks,state):
 lamps,cards=state
 def center(e):
  return marks[e['actor']]['face']+V(e.get('position',[0,0,0])) if 'actor' in e else V(e.get('position',[0,0,0] if e['type']=='rain' else [0,0,3]))
 def phase(e):return clamp((f-e['at'])/max(1,e['end']-e['at']))
 for o,e in lamps:
  if not e['at']<=f<=e['end']:continue
  t=phase(e);a=sin(pi*t)**.52;k=e['type'];p=center(e)
  if k=='light':p.x+=(t-.5)*3
  o.location=p;o.data.energy=e.get('amount',85)*a*(1 if k!='fire' else .81+.17*sin(f*1.24))
  insert(o,F,'location');insert(o.data,F,'energy')
 for o,e,j,n,is_mesh in cards:
  if not e['at']<=f<=e['end']:continue
  k=e['type'];t=phase(e);p=center(e);dt=f-e['at'];u=(dt/24+j/n)%1;sc=1
  if k in ('rain','snow','dust'):
   v=((dt/31 if k=='rain' else dt/144)+j/n)%1
   p+=V((.62*sin(dt*.036+j) if k!='rain' else -1.52*v,0,-6.2*v if k!='dust' else v))
  elif k in ('smoke','fire','fog'):
   p+=V((.54*sin(j+dt*.11),j*.05,u*2.85))
   sc=(sin(pi*u)**.52)*sin(pi*t)**.22
  elif k in ('splash','sparks'):
   u=(dt/12+j/n)%1;p.z-=u*u*1.7 if k=='sparks' else .5*u
   sc=(.24+u)*sin(pi*t)**.16
  elif k=='speed':p.x-=t*3
  else:
   sc=sin(pi*t)**.6 if e['end']-e['at']>1 else 1
   if k=='impact' and is_mesh:sc*=.45
   if k=='light':p.x+=(t-.5)*3
  o.location=p;o.scale=(sc,)*3;insert(o,F,'location','scale')
def contacts(cast):
 m=radial('Ink shadow','0c0c1c',.97,False)
 return {k:[card((0,0,.022),1,1,m,False) for _ in range(3)] for k in cast}
def feet(shadow,marks,F):
 for k,points in marks.items():
  l,r=points['foot.L'],points['foot.R']
  for j,o in enumerate(shadow[k]):
   p=(l,r,(l+r)*.5)[j]
   o.location=(p.x,p.y-.067,.023+.002*j)
   o.scale=(.83,1.04,1) if j<2 else (2.12,1.12,1)
   insert(o,F,'location','scale')

