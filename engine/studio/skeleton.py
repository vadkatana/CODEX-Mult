"""Phase 2 FK and two-bone IK, parameterized per rig."""
from math import *
from mathutils import Vector as V,Quaternion as Q
# All distances are in character units. Root origin at ankle level.
X,Y,Z=[V(v) for v in [(1,0,0),(0,1,0),(0,0,1)]]
def rx(t):return Q(X,radians(t))
def ry(t):return Q(Y,radians(t))
def rz(t):return Q(Z,radians(t))
def clamp(t):return max(0.,min(1.,t))
def smooth(t):
 t=clamp(t);return t*t*(3-2*t)
def E(f,a,c):return smooth((f-a)/(c-a))
def track(f,rows):
 if f<=rows[0][0]:return rows[0][1:]
 for a,c in zip(rows,rows[1:]):
  if f<=c[0]:
   u=E(f,a[0],c[0]);return tuple((1-u)*x+u*y for x,y in zip(a[1:],c[1:]))
 return rows[-1][1:]
def pulse(f,a,c,d,e):return E(f,a,c)-E(f,d,e)
poses={
 'rest':(.22,.04,-1, .12,-.23,-1),'guard':(.32,-.38,-.88, -.43,-.65,.78),
 'close':(.16,-.63,-.82,-.47,-.28,1),'load':(.49,.85,-.46,-.04,-.77,.67),
 'push':(.58,-.59,-.48,-.64,-.79,.02),'fall':(.55,.13,-.94,.39,-.54,-.74),
 'reel':(.81,.37,-.34,.61,-.58,.22),'down':(.31,-.49,-.88,-.14,-.38,-1),
 'air':(.93,-.33,.16,.34,-.16,1),'ground':(.69,-.88,-.02,.37,-1,-.03),
 'shock':(.66,-.39,-.54,.34,-.66,.86),'mouth':(.18,-.74,-.69,-.59,-.05,1),
 'chest':(.28,-.35,-.84,-.83,-.44,.36),'threat':(.61,-.41,-.49,-.47,-.91,.54)}
def solve(a,info,arms,punch,side,rock=0,goal=None,cross=0,plant=None):
 loc,q,pivot,feet,(pitch,twist,nod,look,tilt),walk=info
 restbones=a.data.bones;R={u.name:u.matrix_local.to_quaternion() for u in restbones};scale=a.scale.x;rot={};ends={};basis={}
 def head(k):
  u=restbones[k]
  if u.parent:
   p=u.parent.name
   return ends[p]+rot[p]@(u.head_local-u.parent.tail_local)
  return u.head_local.copy()
 def put(k,D):
  u=restbones[k];p=u.parent
  rot[k]=D;ends[k]=head(k)+D@(u.tail_local-u.head_local)
  basis[k]=R[k].inverted()@(rot[p.name].inverted() if p else Q())@D@R[k]
 def point(k,v):
  base=rot[restbones[k].parent.name]
  put(k,(base@(restbones[k].tail_local-restbones[k].head_local)).rotation_difference(v)@base)
 def world(v):return loc+q@v*scale
 hipangle=pitch*.29
 put('hips',rx(hipangle))
 put('spine',rz(twist*.45)@ry(tilt)@rx(pitch))
 chest=rz(twist)@ry(tilt)@rx(pitch)
 put('chest',chest);put('neck',rz(look)@ry(tilt)@rx((nod+pitch)*.5))
 put('head',rz(look)@ry(tilt)@rx(nod))
 marks={'face':world(head('head')+rot['head']@V((0,0,.57)))}
 for d,L in [(1,'.L'),(-1,'.R')]:
  A,B,C='thigh'+L,'shin'+L,'foot'+L
  start=head(A);target=feet[d]-pivot+Z*restbones['hips'].head_local.z
  v=target-start;dist=min(v.length,restbones[A].length+restbones[B].length-.0001);v.normalize()
  h=(restbones[A].length**2-restbones[B].length**2+dist**2)/(2*dist)
  pole=V((d*.26,-1,0))

  pole=(pole-v*pole.dot(v)).normalized()
  knee=start+h*v+sqrt(max(0,restbones[A].length**2-h*h))*pole
  point(A,knee-start);point(B,target-head(B))
  put(C,rx(rock if d==-1 else 0))
  marks[C]=world(head(C));marks[A]=world(knee)
  marks['error'+L]=(target-head(C)).length
  A,B,C='upper_arm'+L,'forearm'+L,'hand'+L
  hit=punch if d==side else 0
  cv=chest@rz(-d*(19*hit+27*cross))
  put('clavicle'+L,cv)
  u,v=arms[d]
  u=rz(twist*.58)@u;v=rz(twist*.58)@v
  shoulder=head(A)
  if plant and d==-1:
   plant,mix=plant
   dv=q.inverted()@(plant-world(shoulder))
   unit=dv.normalized()
   axis=V((-.55,.83,-.02))
   axis=(axis-unit*axis.dot(unit)).normalized()
   bend=acos(clamp(dv.length/1.76))

   u=u.lerp(unit*cos(bend)+axis*sin(bend),mix).normalized()
   v=v.lerp(unit*cos(bend*.93)-axis*sin(bend*.93),mix).normalized()
  if hit and goal is not None:
   delta=q.inverted()@(goal-world(shoulder))
   direct=delta.normalized()
   u=u.lerp((direct+V((d*.065,0,-.08))).normalized(),hit).normalized()
   v=v.lerp((direct+V((-d*.066,0,.08))).normalized(),hit).normalized()
   marks['reach']=delta.length
  point(A,u);point(B,v);put(C,rot[B])
  marks[C]=world(ends[C]);marks[A]=world(shoulder)
 return basis,marks
