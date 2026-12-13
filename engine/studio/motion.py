from skeleton import *
from expression import presets
def amount(e,f):
 if not e['at']<=f<=e['end']:return 0.
 b=max(.1,min(e.get('blend',5),(e['end']-e['at']+1)/2))
 return e.get('strength',1)*min(E(f,e['at']-1,e['at']+b-1),1-E(f,e['end']-b+1,e['end']+1))
def mixface(face,name,k):
 for prop,val in presets[name].items():face[prop]=face.get(prop,0)*(1-k)+val*k
def plan(actor,a,sc,f,profile,lips,offset,fps):
 x,y,yaw=sc['cast'][actor];pos=V((x,y,0));scale=a.scale.x
 H=a.data.bones['hips'].head_local.z
 pivot=Z*H
 t=(f-1)*24/fps;seed=sum(map(ord,actor))
 phase=sin(t*.102+seed)
 pitch=2+phase*.91;twist=1.5*phase;nod=phase*1.52;look=2*phase;tilt=phase*.62
 drop=.069+.012*phase
 walk=jump=running=punch=cross=sit=down=0;side=1;target=None
 width=.47*profile.get('build',1)
 feet={d:V((d*width,0,.336)) for d in (-1,1)}
 arms={d:[V((d*.22,.025,-1)),V((d*.11,-.23,-1))] for d in feet}
 face=dict(presets[profile.get('expression','neutral')])
 events=[e for e in sc.get('actions',[]) if e['actor']==actor]
 def arm(d,u,v,k):
  arms[d]=[p.lerp(V(z).normalized(),k) for p,z in zip(arms[d],(u,v))]
 def gesture(d,name,k):
  l,m,n,r,j,h=poses[name];arm(d,(d*l,m,n),(d*r,j,h),k)
 for e in events:
  start=e['at'];end=e['end']
  if f<start:continue
  kind=e['do'];u=clamp((f-start)/(end-start));k=amount(e,f)
  sign=1 if e.get('side','R')=='L' else -1
  if kind=='turn':
   if f<end:
    v=smooth(u);old=yaw;delta=e['angle'];yaw+=delta*v
    for d in feet:
     m=clamp(2*u-(d>0))
     feet[d]=rz(delta*(smooth(m)-v))@feet[d]+Z*(.19*sin(pi*m)**2)
   else:yaw+=e['angle']
  elif kind in ('walk','run'):
   goal=V((*e['to'],0));delta=goal-pos
   if f>=end:pos=goal;continue
   n=max(2,round((end-start)/fps*(3.25 if kind=='run' else 2.12)),ceil(delta.length/(1.32*scale)))
   v=u*n;running=float(kind=='run');walk=cos(pi*v)*min(1,v,n-v)
   def progress(r):return .62*clamp(r/n)+.38*smooth(r/n)
   root=progress(v);pos=pos+delta*root
   for d in feet:
    step=0;lift=0
    for j in range((d>0),n,2):
     p=clamp(v-j)
     step+=(progress(j+1.5 if j<n-2 else n)-step)*smooth(p)
     lift+=(.22+.24*running)*sin(pi*p)**2
    feet[d]+=rz(-yaw)@delta*((step-root)/scale)+Z*lift
   pitch+=k*(4+running*13);twist+=walk*(6+5*running)
   drop+=.054*abs(walk)+running*.092;tilt+=2.4*sin(v*pi)
   for d in feet:arm(d,(d*.22,-.65*d*walk,-.99),(.12*d,-.24-.55*d*walk-.56*running,-1+.98*running),k)
  elif kind in ('sit','stand'):sit=smooth(u) if kind=='sit' else 1-smooth(u)
  elif kind in ('fall','rise'):
   down=smooth(u) if kind=='fall' else 1-smooth(u)
   pitch+=(-25 if kind=='fall' else 9)*sin(pi*u)
  elif k:
   if kind=='idle':nod+=k*sin(pi*u*2)
   if kind=='stop':pitch-=9*k;drop+=.14*k;tilt-=4*k
   if kind=='look':look+=k*e.get('angle',32)
   if kind=='talk':
    nod+=k*(sin(u*4*pi)*4+2);twist+=k*6
    gesture(sign,'push',k*(.55+.21*sin(5*pi*u)))
    if not lips:face['open']=k*(.12+.4*abs(sin(t*.45)))
   if kind=='point':
    twist-=sign*14*k;pitch+=6*k
    arm(sign,(sign*.44,-.92,-.19),(sign*.19,-1,.19),k)
   if kind=='cross':
    cross=k
    for d in feet:arm(d,(-d*.18,-.42,-.65 if d>0 else -.95),(-d*.66,-.14,.386 if d>0 else -.015),k)
   if kind in ('anger','surprise','fear'):
    mixface(face,kind,k);pitch+=k*(8 if kind=='anger' else -11)
    for d in feet:gesture(d,'guard' if kind=='anger' else 'shock',k)
   if kind=='hit':
    nod-=k*31;pitch-=k*23;twist+=k*18;drop+=k*.18;mixface(face,'blink',k)
    for d in feet:gesture(d,'reel',k)
   if kind=='punch':
    side=sign;target=e['target'];punch=pulse(u,.25,.52,.62,1)
    pitch+=18*punch;twist+=side*(20*k-62*punch);drop+=.15*k
    gesture(side,'load',k);gesture(-side,'guard',k)
   if kind=='jump':
    jump=1.17*sin(pi*clamp((u-.17)/.68));drop+=.33*(pulse(u,0,.12,.15,.25)+pulse(u,.75,.86,.89,1))
    for d in feet:
     gesture(d,'air',jump*.79);feet[d].z+=.42*jump
   if kind=='dodge':
    drop+=.82*k;tilt+=sign*26*k;pitch+=38*k;nod+=k*15
    for d in feet:gesture(d,'close',k)
 pivot.y+=sit*1.19
 drop+=.94*sit;pitch+=6*sit
 if down:
  pivot.y+=.82*down;drop+=1.45*down;pitch+=59*down;nod+=53*down;tilt-=9*down
  feet[-1]+=V((0,1.77,.374))*down;feet[1].y-=.14*down
  gesture(1,'chest',down);arm(-1,(-.18,-.34,-1),(.12,-.36,-1),down)
 lengths=sum(a.data.bones[k+'.L'].length for k in ('thigh','shin'))-.003
 for d in feet:
  ankle=feet[d];hip=a.data.bones['thigh'+('.L' if d==1 else '.R')].head_local
  r2=(ankle.x-hip.x)**2+(ankle.y-hip.y-pivot.y)**2
  drop=max(drop,hip.z-ankle.z-sqrt(max(.05,lengths**2-r2)))
 pivot.z-=drop
 q=rz(yaw);loc=pos+q@(pivot-H*Z)*scale+Z*jump
 for e in sc.get('emotions',[]):
  if e['actor']==actor:mixface(face,e['name'],amount(e,f))
 blink=max(0,1-abs((t+seed)%87-46)/2.3)
 face['blink']=max(face.get('blink',0),blink)
 if lips:
  amp=lips[offset+f-1]
  if amp>0:face['open']=min(1.,.04+.9*amp)
 info=(loc,q,pivot,feet,(pitch,twist,nod,look,tilt),walk)
 plant=(pos+q@V((-.73,-.32,.19))*scale,down**3) if down else None
 return dict(info=info,arms=arms,punch=punch,side=side,cross=cross,rock=49*down,plant=plant),face,target
def act(cast,sc,f,profiles,lips,offset,fps):
 data={k:plan(k,cast[k],sc,f,profiles[k],lips.get(k),offset,fps) for k in sc['cast']}
 sol={k:solve(cast[k],**v[0]) for k,v in data.items()}
 for k,(args,face,target) in data.items():
  if target:sol[k]=solve(cast[k],goal=sol[target][1]['face'],**args)
  a=cast[k];a.location,a.rotation_quaternion=args['info'][:2]
  frame=offset+f
  for prop in ['location','rotation_quaternion']:a.keyframe_insert(data_path=prop,frame=frame)
  for bone,q in sol[k][0].items():
   p=a.pose.bones[bone]
   if p.rotation_quaternion.dot(q)<0:q.negate()
   p.rotation_quaternion=q;p.keyframe_insert(data_path='rotation_quaternion',frame=frame)
  for side in ['R','L']:
   amount_point=max((amount(e,f) for e in sc.get('actions',[]) if e['actor']==k and e['do']=='point' and e.get('side','R')==side),default=0.)
   finger=a.pose.bones['digit0.'+side]
   finger.scale=(1,1+1.54*amount_point,1)
   finger.keyframe_insert(data_path='scale',frame=frame)
  for name in list(a.keys()):
   if type(a[name])==float:
    a[name]=float(clamp(face.get(name,0)));a.keyframe_insert(data_path='["'+name+'"]',frame=frame)
 return {k:x[1] for k,x in sol.items()}

