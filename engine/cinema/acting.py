from motion import plan,amount
from skeleton import *
import portrait
def animate(actor,a,sc,f,profile,cues,offset,fps):
 # A run through the cut keeps its velocity instead of stopping on the last frame.
 events=[]
 for e in sc.get('actions',[]):
  if e['do']=='run' and e['end']==sc['length']:
   start=sc['cast'][e['actor']][:2]
   for prev in events:
    if 'to' in prev and prev['actor']==e['actor']:start=prev['to']
   more=7;ratio=1+more/(e['end']-e['at'])
   e=dict(e,end=e['end']+more,to=[u+(v-u)*ratio for u,v in zip(start,e['to'])])
  events.append(e)
 args,face,target=plan(actor,a,dict(sc,actions=events),f,profile,[0.]*(f+offset),offset,fps)
 loc,q,pivot,feet,(pitch,twist,nod,look,tilt),walk=args['info']
 seed=sum(map(ord,actor));gain=profile.get('secondary',1)
 t=f/fps;breath=sin(t*3.47+seed*.61)*gain;attention=0;beat=0
 for line in sc.get('dialogue',[]):
  delta=f-line['at'];n=line['end']-line['at']+1
  if line['actor']!=actor:
   if line.get('listener',actor)!=actor:continue
   reaction=pulse(delta,3,10,14,24)
   attention+=reaction*gain;nod+=3.4*attention;tilt-=1.1*attention
  else:
   beat+=gain*(pulse(delta,-4,3,5,11)+.83*pulse(delta,n*.57,n*.66,n*.72,n*.88))
   nod+=beat*3;pitch+=beat*1.9;twist-=beat*2.7
   face['raise.R']=face.get('raise.R',0)+.21*beat
 shift=V((.042*gain*sin(2*t+seed)+.057*walk,0,.013*breath))
 pitch+=.75*breath;tilt+=1.02*gain*sin(2.56*t+seed)+.67*walk
 look+=gain*(1.17*sin(2.1*t+seed)+.81*sin(4*t+seed))
 gaze=gain*(.16*sin(t*2.3+seed)+.31*tanh(8*sin(t*3.53+seed)))
 for e in sc.get('actions',[]):
  if e['actor']!=actor:continue
  strength=amount(e,f);u=clamp((f-e['at'])/(e['end']-e['at']));kind=e['do']
  if kind=='look':gaze+=.61*pulse(f-e['at'],-4,0,3,11)*(1 if e.get('angle',0)>0 else -1)
  if kind=='turn':look+=e['angle']*.28*sin(pi*u);tilt+=strength*2
  if kind=='talk':
   side=1 if e.get('side','R')=='L' else -1
   args['arms'][side][1]=rx(-13*beat)@args['arms'][side][1]
  if kind in ('sit','stand','rise','fall'):
   bend=sin(pi*u);pitch+=bend*(14 if kind!='fall' else -8);nod-=bend*9
   shift.z-=.055*sin(2*pi*u)
   for d in (-1,1):
    if kind=='fall' and d==-1:continue
    args['arms'][d][1]=args['arms'][d][1].lerp(V((d*.24,-1,-.28)).normalized(),.54*bend)
  if kind in ('walk','run'):
   shift.z-=.028*abs(walk)
   for d in feet:
    if feet[d].z>.35:feet[d].z+=.057*(feet[d].z-.336)
  if kind=='run' and f>=e['at']:
   move=next(m for m in events if m['actor']==actor and m['at']==e['at'] and m['do']=='run')
   n=max(2,round((move['end']-move['at'])/fps*3.25))
   phase=pi*n*clamp((f-e['at'])/(move['end']-e['at']))
   blend=amount(move,f)
   for d in feet:
    stride=d*cos(phase-.39)
    upper=V((d*.295,.91*stride,-.71)).normalized()
    lower=V((-d*.15,-.88,.21-.92*stride)).normalized()
    args['arms'][d]=[p.lerp(t,blend) for p,t in zip(args['arms'][d],(upper,lower))]
   tilt+=3.4*blend*sin(phase);pitch+=5*blend;nod-=5*blend
  if kind=='stop':nod+=3.6*strength*cos(2*pi*u)
  if kind=='reach' and strength:
   d=-1 if e.get('side','R')=='R' else 1;L='.R' if d<0 else '.L'
   start=solve(a,**args)[1]['upper_arm'+L];v=q.inverted()@(V(e['point'])-start)/a.scale.x
   axis=v.normalized();pole=V((d*.43,.21,-.74));pole=(pole-axis*pole.dot(axis)).normalized()
   la=a.data.bones['upper_arm'+L].length;lb=a.data.bones['forearm'+L].length+a.data.bones['hand'+L].length
   dist=min(la+lb-.001,max(abs(la-lb)+.001,v.length))
   cosA=max(-1,min(1,(la*la+dist*dist-lb*lb)/(2*la*dist)))
   upper=axis*cosA+pole*sqrt(1-cosA**2);lower=(axis*dist-upper*la).normalized()
   args['arms'][d]=[p.lerp(rz(-twist*.58)@end,strength).normalized() for p,end in zip(args['arms'][d],[upper,lower])]
 if gaze:face['left' if gaze>0 else 'right']=abs(gaze)
 face['raise.L']=face.get('raise.L',0)+.19*attention
 # Translate the pelvis, then solve the legs back onto unchanged world anchors.
 shift.z=min(shift.z,0) if abs(walk)>.12 else shift.z
 pivot+=shift;loc+=q@shift*a.scale.x
 args['info']=loc,q,pivot,feet,(pitch,twist,nod,look,tilt),walk
 return args,face,target,breath,beat
def act(cast,sc,f,profiles,cues,keys,offset,fps):
 F=offset+f
 data={k:animate(k,cast[k],sc,f,profiles[k],cues,offset,fps) for k in sc['cast']}
 sol={k:solve(cast[k],**v[0]) for k,v in data.items()}
 for k,(args,face,target,breath,beat) in data.items():
  if target:sol[k]=solve(cast[k],goal=sol[target][1]['face'],**args)
  a=cast[k];a.location,a.rotation_quaternion=args['info'][:2]
  for prop in ['location','rotation_quaternion']:a.keyframe_insert(data_path=prop,frame=F)
  for bone,q in sol[k][0].items():
   p=a.pose.bones[bone]
   if bone.startswith('clavicle'):q=q@rx((breath+beat)*1.3)
   if p.rotation_quaternion.dot(q)<0:q.negate()
   p.rotation_quaternion=q;p.keyframe_insert(data_path='rotation_quaternion',frame=F)
  for side in ['R','L']:
   sign=1 if side=='L' else -1
   point=max((amount(e,f) for e in sc.get('actions',[]) if e['actor']==k and e['do']=='point' and e.get('side','R')==side),default=0.)
   for i in range(4):
    p=a.pose.bones['digit'+str(i)+'.'+side]
    p.rotation_mode='QUATERNION'
    p.rotation_quaternion=rz(sign*((4-i)*beat*2.7+breath*2+(18 if i else -13)*point))
    p.keyframe_insert(data_path='rotation_quaternion',frame=F)
    if i==0:
     p.scale=(1,1+1.18*point,1);p.keyframe_insert(data_path='scale',frame=F)
  for name in list(a.keys()):
   if type(a[name])==float:
    a[name]=float(clamp(face.get(name,0)));a.keyframe_insert(data_path='["'+name+'"]',frame=F)
  portrait.pose(keys[k],a,cues.get(k,{}).get(str(F)),F)
 return {k:x[1] for k,x in sol.items()}

