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
# frame, advance, drop, forward pitch, torso swivel, head nod relative to vertical, head yaw, side bend
hero_curve=[
 (1,0,.065,5,0,1,-7,0),(42,0,.08,2,2,0,8,0),(56,0,.09,-3,-9,-3,-75,-4),
 (68,0,.10,2,8,1,10,0),(87,0,.14,-3,6,-3,10,0),(92,0,.18,0,4,0,7,0),
 (95,-.16,.19,-21,-14,-32,-34,-10),(100,-.54,.48,-29,-24,-25,-36,-13),
 (106,-.97,.94,1,-12,16,-24,-9),(113,-1.23,1.52,57,-6,57,-12,-12),
 (118,-1.25,1.68,70,-8,83,-12,-14),(124,-1.25,1.56,61,-7,65,-10,-10),
 (132,-1.25,1.58,63,-7,66,-10,-10),(145,-1.24,1.5,53,-5,9,4,-7),
 (152,-1.05,1.24,44,0,4,6,-3),(162,-.43,.34,12,4,4,8,0),
 (167,-.25,.18,5,1,4,9,0),(174,-.34,.4,14,-27,10,11,7),
 (180,.32,.22,21,41,9,4,0),(183,.32,.22,21,41,9,4,0),(188,.47,.29,26,54,13,14,-7),
 (197,.29,.26,16,35,13,14,-2),(211,.18,.12,3,7,9,10,0),(222,.18,.1,1,1,4,-16,0),(240,.18,.11,3,-4,2,-32,0)]
boss_curve=[
 (1,0,.065,6,0,4,0,0),(66,0,.12,10,-4,6,-7,0),(79,.13,.22,15,12,10,-7,6),
 (86,.02,.28,10,26,9,-7,-4),(92,.45,.21,20,-42,10,-4,1),(94,.45,.21,20,-42,10,-4,1),
 (101,.59,.32,25,-49,19,-15,6),(117,.08,.15,9,-8,22,-9,0),(139,.05,.12,7,6,20,-8,0),
 (155,.14,.18,12,8,10,-5,0),(169,.2,.17,12,2,7,-4,2),(180,.03,.17,11,1,3,-5,0),
 (183,.03,.17,11,1,3,-5,0),(186,-.11,.16,-27,21,-45,37,8),(192,-.93,.36,-43,29,-54,36,14),
 (199,-1.96,1.38,-65,11,-63,17,5),(203,-2.62,2.0,-87,0,-88,0,0),
 (207,-2.77,1.89,-76,-3,-80,10,1),(214,-2.82,2.07,-86,0,-85,16,0),(240,-2.82,2.07,-86,0,-85,16,0)]
# Each approach travels along local -Y. end position, direction, time range and steps.
walks=[((-1.68,0,0),65,-5,44,4,4.55),((1.81,0,0),-66,28,69,4,4.55),
       ((-4.58,2.1,0),46,22,73,4,4.7),((3.75,3.54,0),-23,33,78,4,4.65)]
def plan(i,f):
 pos,yaw,first,last,n,distance=walks[i]
 size=sizes[i];q=rz(yaw)
 t=clamp((f-first)/(last-first))*n
 def rest(d):return (.36*d if i==0 else -.36*d if i==1 else .27*d)
 feet={};hops={}
 for d in (-1,1):
  stride=distance/n
  y=distance/size;lift=0
  for j in range(n):
   if (1 if (j+i)%2==1 else -1)!=d:continue
   u=clamp(t-j);dest=(max(n-j-1.5,0)*stride/size)-rest(d)*clamp(j-1)
   if j>=2:dest=-rest(d)
   y+=(dest-y)*smooth(u);lift+=.24*sin(pi*u)**2
  # Widen the stance only during each ankle's second swing.
  swing_start=2 if d==(1 if i%2 else -1) else 3
  feet[d]=V((d*(.425+.085*E(t,swing_start,swing_start+1)),y,.336+lift))
  hops[d]=lift
 walk=sin(pi*t);sway=.075*walk
 y=(distance/size)*(1-.48*t/n-.52*smooth(t/n))
 if i<2:adv,drop,pitch,twist,nod,look,tilt=track(f,[hero_curve,boss_curve][i])
 else:
  j=i-2;d=1-2*j
  recoil=E(f,185+j*3,194+j*3)
  adv=.12*E(f,75,105)-.15*recoil
  drop=.09+.16*E(f,71,110)+.18*pulse(f,185,194,197,208)
  pitch=6+10*E(f,78,115)-29*recoil+6*E(f,200,226)
  tilt=d*(5-13*recoil);twist=d*(-9+17*recoil)
  nod=4+18*E(f,92,119)-21*E(f,138,169)-14*recoil+18*E(f,200,222)
  look=(-2 if i==2 else 4)-d*14*E(f,100,125)+d*27*E(f,174,205)-d*17*E(f,219,237)
 if i==2:
  flinch=pulse(f,92,99,102,115)
  pitch-=32*flinch;tilt-=12*flinch;nod-=17*flinch
  adv-=.14*flinch
 if i==0:
  # Back step, drop to the bent knee, then drive through.
  feet[-1].y+=1.84*E(f,94,105)-1.66*E(f,151,167)
  rock=radians(49*pulse(f,103,112,146,156))
  feet[-1].z+=max(0.,.66*sin(rock)+.305*cos(rock)-.328)+.29*pulse(f,94,101,103,109)+.19*pulse(f,153,159,161,167)
  feet[1].y+=.56*E(f,102,112)-1.05*E(f,166,179)
  feet[1].z+=.13*pulse(f,102,106,108,112)+.26*pulse(f,166,171,174,179)
 if i==1:
  feet[-1].y-=.36*E(f,85,92)
  feet[-1].z+=.18*pulse(f,85,88,89,92)
  for d in (1,-1):
   feet[d].y+= (1.45 if d==1 else 1.395)*E(f,187,203)
   feet[d].z+=.078*E(f,195,204)+(.69 if d==1 else .38)*pulse(f,188,198,199,204)
 if i==0:drop-=.16*pulse(f,106,118,123,151)
 drop+=.055*abs(walk)
 if 0<t<n:
  for d,ankle in feet.items():
   r2=(ankle.x-sway-.252*d)**2+(ankle.y-y)**2
   drop=max(drop,2.685-ankle.z-sqrt(max(.1,2.341**2-r2)))
 if i==1:drop+=.11*pulse(f,185,188,191,194)
 if i==0:look-=24*pulse(f,1,16,34,45)+30*pulse(f,110,127,148,162)
 
 pivot=V((sway,y-adv,2.52-drop))
 loc=V(pos)+q@(pivot-Z*2.52)*size
 return loc,q,pivot,feet,(pitch,twist+walk*7,nod,look,tilt),walk
# elbow and knuckle directions, in right-handed character space
poses={
 'rest':(.22,.04,-1, .12,-.23,-1),'guard':(.32,-.38,-.88, -.43,-.65,.78),
 'close':(.16,-.63,-.82,-.47,-.28,1),'load':(.49,.85,-.46,-.04,-.77,.67),
 'push':(.58,-.59,-.48,-.64,-.79,.02),'fall':(.55,.13,-.94,.39,-.54,-.74),
 'reel':(.81,.37,-.34,.61,-.58,.22),'down':(.31,-.49,-.88,-.14,-.38,-1),
 'air':(.93,-.33,.16,.34,-.16,1),'ground':(.69,-.88,-.02,.37,-1,-.03),
 'shock':(.66,-.39,-.54,.34,-.66,.86),'mouth':(.18,-.74,-.69,-.59,-.05,1),
 'chest':(.28,-.35,-.84,-.83,-.44,.36),'threat':(.61,-.41,-.49,-.47,-.91,.54)}
def arms(i,f,d,w):
 near=d==(-1 if i==0 else 1)
 if i==0:
  keys=[(1,'rest'),(66,'rest'),(91,'guard' if not near else 'rest'),(99,'reel'),(113,'down' if near else 'chest'),(145,'down' if near else 'chest'),(162,'rest' if near else 'guard'),(173,'load' if near else 'close'),(180,'push' if near else 'rest'),(189,'push' if near else 'fall'),(200,'guard' if near else 'rest'),(217,'rest')]
 elif i==1:
  keys=[(1,'rest'),(54,'rest'),(67,'guard' if near else 'push'),(79,'close' if near else 'threat'),(86,'load' if near else 'guard'),(92,'push' if near else 'rest'),(101,'push' if near else 'fall'),(117,'rest' if near else 'chest'),(142,'rest'),(174,'threat' if near else 'guard'),(183,'threat' if near else 'guard'),(191,'air' if near else 'reel'),(201,'reel'),(205,'ground')]
 else:
  keys=[(1,'rest'),(51,'rest'),(76,('guard' if d==1 else 'threat') if i==2 else ('chest' if d==1 else 'rest')),(110,'push' if (d==1)==(i==2) else 'guard'),(144,'chest' if i==2 else 'guard'),(180,'guard' if d==1 else 'rest'),(194,'shock' if i==2 else 'air'),(207,'shock' if i==2 else ('mouth' if d==1 else 'guard'))]
 a,c,h,j,k,l=track(f,[(t,*poses[n]) for t,n in keys])
 return V((a*d,c+.51*d*w,h)).normalized(),V((j*d,k+.46*d*w,l)).normalized()

restbones=hero.data.bones
R={u.name:u.matrix_local.to_quaternion() for u in restbones}
def solve(i,f,info,goal=None):
 loc,q,pivot,feet,(pitch,twist,nod,look,tilt),walk=info
 scale=sizes[i];a=actors[i];rot={};ends={};basis={}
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
 hipangle=pitch*(.8 if i==1 and f>=191 else .29)
 if i==1 and f>=183:hipangle=pitch*(.29+.65*E(f,183,204))
 put('hips',rx(hipangle))
 put('spine',rz(twist*.45)@ry(tilt)@rx(pitch))
 chest=rz(twist)@ry(tilt)@rx(pitch)
 put('chest',chest);put('neck',rz(look)@ry(tilt)@rx((nod+pitch)*.5))
 put('head',rz(look)@ry(tilt)@rx(nod))
 marks={'face':world(head('head')+rot['head']@V((0,0,.57)))}
 for d,L in [(1,'.L'),(-1,'.R')]:
  A,B,C='thigh'+L,'shin'+L,'foot'+L
  start=head(A);target=feet[d]-pivot+Z*2.52
  v=target-start;dist=min(v.length,restbones[A].length+restbones[B].length-.0001);v.normalize()
  h=(restbones[A].length**2-restbones[B].length**2+dist**2)/(2*dist)
  pole=V((d*.26,-1,0))
  if i==1:pole=pole.lerp(V((d*.14,0,1)),E(f,188,201))
  pole=(pole-v*pole.dot(v)).normalized()
  knee=start+h*v+sqrt(max(0,restbones[A].length**2-h*h))*pole
  point(A,knee-start);point(B,target-head(B))
  put(C,rx(-73*E(f,190,204)) if i==1 else (rx(49*pulse(f,103,112,146,156)) if i==0 and d==-1 else Q()))
  marks[C]=world(head(C));marks[A]=world(knee)
  marks['error'+L]=(target-head(C)).length
  A,B,C='upper_arm'+L,'forearm'+L,'hand'+L
  near=(i==0 and d==-1) or (i==1 and d==1)
  punch=0.
  if near:punch=pulse(f,174,180,185,198) if i==0 else pulse(f,86,92,96,109)
  put('clavicle'+L,chest@rz(-d*19*punch))
  u,v=arms(i,f,d,walk)
  u=rz(twist*.58)@u;v=rz(twist*.58)@v
  shoulder=head(A)
  if i==0 and near and 107<=f<=155:
   plant=V((-1.64,-1.27,.218))
   dv=q.inverted()@(plant-world(shoulder))
   unit=dv.normalized()
   axis=V((-.55,.83,-.02))
   axis=(axis-unit*axis.dot(unit)).normalized()
   bend=acos(clamp(dv.length/1.76))
   mix=pulse(f,107,117,131,155)
   u=u.lerp(unit*cos(bend)+axis*sin(bend),mix).normalized()
   v=v.lerp(unit*cos(bend*.93)-axis*sin(bend*.93),mix).normalized()
  if punch and goal is not None:
   delta=q.inverted()@(goal-world(shoulder))
   direct=delta.normalized()
   u=u.lerp((direct+V((d*.065,0,-.08))).normalized(),punch).normalized()
   v=v.lerp((direct+V((-d*.066,0,.08))).normalized(),punch).normalized()
   marks['reach']=delta.length
  point(A,u);point(B,v);put(C,rot[B])
  marks[C]=world(ends[C]);marks[A]=world(shoulder)
 return basis,marks
def cast(f):
 plans=[plan(i,f) for i in range(4)]
 poses=[solve(i,f,t) for i,t in enumerate(plans)]
 for i,start,contact,stop in [(0,174,180,198),(1,86,92,109)]:
  if start<f<stop:
   j=1-i
   goal=solve(j,min(contact,f),plan(j,min(contact,f)))[1]['face']
   poses[i]=solve(i,f,plans[i],goal)
 return plans,poses



