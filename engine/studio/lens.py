from geometry import *
from mathutils import bvhtree,Quaternion as Q
from effects import insert
from skeleton import smooth,rz
def obstacles(objects):
 v=[];f=[]
 for o in objects:
  if o.type!='MESH' or o.name.startswith('Light card'):continue
  start=len(v);v.extend([o.matrix_world@x.co for x in o.data.vertices])
  f.extend([tuple(start+i for i in p.vertices) for p in o.data.polygons])
 return bvhtree.BVHTree.FromPolygons(v,f) if v else None
def apply(cam,s,sc,f,F,marks,tree,issues):
 shots=sc['cameras'];i=max(j for j,k in enumerate(shots) if k['at']<=f)
 sh=shots[i];end=shots[i+1]['at']-1 if i+1<len(shots) else sc['length']
 u=(f-sh['at'])/max(1,end-sh['at']);kind=sh['type'];k=sh['actor']
 span,z,lens={'wide':(14,3.15,35),'low':(11,3.28,33),'high':(14,2.95,39),'medium':(6.6,4.78,49),'track':(11.9,3.18,38),'push':(5.2,5.25,54),'pull':(5.2,5.08,54),'close':(4.44,5.19,58),'extreme':(2.24,5.34,70),'over':(6.3,5.08,42),'orbit':(11.9,3.22,38),'shake':(11.7,3.37,36)}[kind]
 ratio=s.render.resolution_x/s.render.resolution_y
 span=sh.get('span',span)*max(1,ratio/(16/9))
 if kind=='push':span*=1-.216*smooth(u)
 if kind=='pull':span*=1+.59*smooth(u)
 if kind=='wide':span*=1-.057*u
 face=marks[k]['face'];foot=(marks[k]['foot.L']+marks[k]['foot.R'])*.5
 base=face.lerp(foot,(5.4-z)/5.04)
 focus=V(sh.get('center',base))
 angle=sh.get('angle',0)
 if kind=='orbit':angle+=sh.get('amount',66)*smooth(u)
 if kind=='over':
  v=marks[sh['from']]['face']-face
  angle=degrees(atan2(v.x,-v.y))+(25 if v.x<0 else -25)
  lens=max(28,(v.length+2.8)*36/span)
 if kind=='track' and 'center' in sh:focus.x+=.37*(face.x-focus.x)
 dist=lens*span/36
 height=sh.get('height',{'low':-2.24,'high':4.7,'over':.73}.get(kind,.18))
 pos=focus+rz(angle)@V((0,-sqrt(max(.18*dist**2,dist**2-height**2)),height))
 if kind=='shake':
  amp=sh.get('amount',.09)*(1-.83*u)
  focus+=amp*V((sin(f*3.47),0,sin(f*2.35)))
 cam.location=pos;cam.rotation_mode='QUATERNION'
 q=(focus-pos).to_track_quat('-Z','Y')@rz(sh.get('tilt',0))
 if cam.rotation_quaternion.dot(q)<0:q.negate()
 cam.rotation_quaternion=q;cam.data.lens=lens;cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36
 cam.data.dof.focus_distance=(face-pos).length
 insert(cam,F,'location','rotation_quaternion');insert(cam.data,F,'lens');insert(cam.data.dof,F,'focus_distance')
 def reason(msg):issues.append(dict(frame=F,actor=k,issue=msg))
 def project(point):
  x,y,n=q.inverted()@(point-pos)
  if n>=-.1:return 50,50
  return x*lens/(-n*36),y*lens*ratio/(-n*36)
 x,y=project(face)
 if max(abs(x),abs(y))>.5:reason('face outside')
 elif kind!='extreme' and max(abs(x),abs(y))>.445:reason('face near edge')
 if kind in ('wide','high','track') and abs(project(foot)[1])>.5:reason('feet cropped')
 if tree:
  if tree.find_nearest(pos,.18)[0] is not None:reason('camera near mesh')
  if tree.ray_cast(pos,(face-pos).normalized(),max(.01,(face-pos).length-.28))[0] is not None:reason('obstruction')
 for name,p in marks.items():
  if name==k:continue
  h=p['face'];v=face-pos;t=(h-pos).dot(v)/v.length_squared
  if 0<t<1 and (h-pos-v*t).length<.63:reason('occluded by '+name)

