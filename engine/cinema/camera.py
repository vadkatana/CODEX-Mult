from geometry import *
from mathutils import Quaternion as Q
from effects import insert
from skeleton import smooth,rz,clamp
from lens import obstacles
# Horizontal field width in rig units, view height and focal length in mm.
sizes={'establishing':(16,3.2,32),'wide':(14,3.13,36),'full':(12.6,3.04,45),'medium':(7.5,4.42,49),
 'mcu':(5.4,4.93,57),'close':(3.54,5.25,65),'extreme':(2.02,5.35,79),'over':(5.7,5.02,42),
 'reverse':(5,5.16,55),'low':(13,3.08,32),'high':(14,2.95,39),'top':(14,2.75,35),
 'dutch':(7.8,4.36,44),'pov':(5.7,5,28),'track':(12.9,3.13,38),'dolly_in':(13,3.15,42),
 'dolly_out':(9,3.75,41),'orbit':(12,3.2,36),'crane':(15,3.15,38),'reveal':(8,4.2,44),
 'push':(5.1,5.22,57),'pull':(5.3,5.06,56),'whip':(9,4.3,37),'rack':(7.6,4.45,62),
 'handheld':(6.7,4.69,47),'static':(5.4,5.03,59),'shake':(12,3.35,35)}
def apply(cam,s,sc,f,F,marks,tree,issues,history):
 shots=sc['cameras'];i=max(j for j,k in enumerate(shots) if k['at']<=f)
 sh=shots[i];end=shots[i+1]['at']-1 if i+1<len(shots) else sc['length']
 u=(f-sh['at'])/max(1,end-sh['at']);kind=sh['type'];k=sh['actor']
 u=clamp(u*sh.get('speed',1));u+=(smooth(u)-u)*sh.get('ease',.82)
 span,z,lens=sizes[kind];ratio=s.render.resolution_x/s.render.resolution_y
 span=sh.get('span',span)*min(1,max(.54,ratio*1.05))
 face=marks[k]['face'];foot=(marks[k]['foot.L']+marks[k]['foot.R'])*.5
 base=face.lerp(foot,(5.4-z)/5.04)
 focus=V(sh.get('center',base));angle=sh.get('angle',0)
 if kind=='track' and 'center' in sh:focus.x+=.66*(face.x-focus.x)
 if kind in ('over','reverse','pov'):
  v=marks[sh['from']]['face']-face
  angle=degrees(atan2(v.x,-v.y))+(1 if v.x<0 else -1)*(26 if kind=='over' else 41)+angle
  lens=max(28,(v.length+2.55)*36/span)
 if kind=='orbit':angle+=sh.get('amount',54)*u
 height=sh.get('height',{'low':-2.24,'high':4.7,'over':.64,'top':10}.get(kind,.18))
 if kind=='crane':height+=sh.get('amount',5.4)*u
 if kind=='reveal':angle-=sh.get('amount',28)*(1-u)
 if kind=='whip':angle+=sh.get('amount',48)*(smooth((u-.39)*4)-.5)
 span*=1+{'push':-.228,'pull':.49,'dolly_in':-.34,'dolly_out':.37,'establishing':-.138}.get(kind,0)*u
 lens=sh.get('lens',lens);dist=lens*span/36
 if f==sh['at']:history.clear()
 if 'aim' in history:
  if kind=='static':focus=history['aim'].copy()
  else:focus=history['aim'].lerp(focus,.3 if kind=='track' else .24)
 history['aim']=focus.copy()
 pos=focus+rz(angle)@V((0,-sqrt(max(.1*dist**2,dist**2-height**2)),height))
 if kind=='top':pos=focus+V((0,-.025,dist))
 if kind=='pov':pos=face+v-v.normalized()*.83
 if kind in ('handheld','shake'):
  amp=sh.get('amount',.09 if kind=='shake' else .042)
  if kind=='shake':amp*=1-.83*u
  t=f*(3.47 if kind=='shake' else .156);focus+=amp*V((sin(t),0,sin(.67*t)))
 for name,dt,sign in [('whip_in',f-sh['at'],-1),('whip_out',end-f,1)]:
  if name in sh:focus+=rz(angle)@V((sign*span*.42*smooth(1-dt/sh[name]),0,0))
 cam.location=pos;cam.rotation_mode='QUATERNION'
 q=(focus-pos).to_track_quat('-Z','Y')@rz(sh.get('tilt',-11 if kind=='dutch' else 0))
 if cam.rotation_quaternion.dot(q)<0:q.negate()
 cam.rotation_quaternion=q;cam.data.lens=lens;cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36
 px,py=sh.get('place',[.5,.5]);cam.data.shift_x=.5-px;cam.data.shift_y=(py-.5)/ratio
 target=marks[sh.get('focus',k)]['face']
 if kind=='rack':target=face.lerp(target,smooth((u-.24)*2.1))
 dof=cam.data.dof;dof.focus_distance=max(.12,(target-pos).dot(q@V((0,0,-1))))
 dof.aperture_fstop=sh.get('aperture',.24 if kind=='rack' else 22)
 insert(cam,F,'location','rotation_quaternion');insert(cam.data,F,'lens','shift_x','shift_y');insert(dof,F,'focus_distance','aperture_fstop')
 def reason(msg):issues.append(dict(frame=F,actor=k,issue=msg))
 def project(point):
  x,y,n=q.inverted()@(point-pos)
  if n>=-.1:return 50,50
  return x*lens/(-n*36)-cam.data.shift_x,y*lens*ratio/(-n*36)-cam.data.shift_y*ratio
 x,y=project(face)
 if max(abs(x),abs(y))>.5:reason('face outside')
 elif kind!='extreme' and max(abs(x),abs(y))>.445:reason('face near edge')
 if kind in ('establishing','wide','full','track') and abs(project(foot)[1])>.5:reason('feet cropped')
 if tree:
  if tree.find_nearest(pos,.18)[0] is not None:reason('camera near mesh')
  if tree.ray_cast(pos,(face-pos).normalized(),max(.01,(face-pos).length-.28))[0] is not None:reason('obstruction')
  if 'pos' in history:
   travel=pos-history['pos']
   if travel.length>.001 and tree.ray_cast(history['pos'],travel.normalized(),travel.length)[0] is not None:reason('camera crossed mesh')
 for event in sc.get('vehicles',[]):
  if not event['at']<=f<=event['end']:continue
  start=V(event['from']).lerp(V(event['to']),(f-event['at'])/(event['end']-event['at']))
  p=pos-start
  if event['type']=='tram':
   if -.2<p.x<14.6 and abs(p.y)<1.26 and -.18<p.z<7:reason('camera inside tram')
  elif abs(p.x)<3.2 and abs(p.y)<1.4 and -.18<p.z<2.35:reason('camera inside car')
 history['pos']=pos.copy()
 for name,p in marks.items():
  h=p['face'];v=face-pos;t=(h-pos).dot(v)/max(.001,v.length_squared)
  if (h-pos).length<.72 or min((pos-h.lerp((p['foot.L']+p['foot.R'])*.5,i/8)).length for i in range(1,9))<.81:reason('camera inside '+name)
  if name!=k and 0<t<1 and (h-pos-v*t).length<.63:reason('occluded by '+name)

