"""Deterministic coverage, local integer frames. Optional manual replacements."""
from .montage import arrange
from math import hypot
def plan(sc,fps,auto):
 cast=sc['cast'];people=list(cast);N=sc['length'];tempo=sc.get('tempo',1)
 gap=round(fps*.72/tempo);tension=sc.get('tension',.35)
 def other(k):
  x,y,_=cast[k]
  return min((v for v in people if v!=k),key=lambda v:hypot(x-cast[v][0],y-cast[v][1]),default=None)
 def context(k,at):
  return next((e['name'] for e in sc.get('emotions',[]) if e['actor']==k and e['at']<=at<=e['end']),'neutral')
 def group():
  xs=[c[0] for c in cast.values()];ys=[c[1] for c in cast.values()]
  return dict(center=[(min(xs)+max(xs))/2,sum(ys)/len(ys),3.12],span=max(13.6,6+max(xs)-min(xs)))
 first=people[0]
 shots={1:dict(at=1,type='establishing',actor=first,**group(),reason='новая локация')} if auto else {}
 if auto:
  candidates=[]
  for a in sc.get('actions',[]):
   if a['do'] in ['walk','brisk','run','sprint','fall','rise','punch','jump','dodge','sit','point','turn']:
    kind='track' if a['do'] in ('walk','brisk','run','sprint') else ('wide' if a['do']=='punch' else 'full')
    candidates.append((a['at'],dict(actor=a['actor'],type=kind,reason=a['do'],**(group() if kind=='wide' else {}))))
  for l in sc.get('dialogue',[]):
   k=l['actor'];who=l.get('listener',other(k));at=l['at'];duration=l['end']-at+1
   emotion=context(k,at+min(5,duration//2));big=l.get('importance',.4)
   kind='push' if big>.75 else 'close' if emotion in ['fear','surprise','anger'] else 'over' if who and duration>1.3*fps else 'mcu' if tension>.6 or duration<fps else 'medium'
   side=1 if who and cast[who][0]<cast[k][0] else -1
   opt={'from':who} if kind=='over' else {'angle':-side*16,'place':[.5+side*.09,.5]}
   # Keep the dialogue axis stable. Avoid placing the camera behind foreground props.
   if any(p[2]<cast[k][1] and abs(p[1]-cast[k][0])<1.6 for p in sc.get('props',[])):
    opt['height']=2.4;opt['angle']=-side*29
   candidates.append((at,dict(actor=k,type=kind,reason='реплика / '+emotion,**opt)))
   if who and duration>gap*2.7 and (big>.55 or tension>.55):
    candidates.append((l['end']-gap,dict(actor=who,type='close',reason='реакция слушателя')))
  for a in sc.get('emotions',[]):
   if a['name'] in ('surprise','fear') and a.get('strength',1)>.55:
    candidates.append((a['at'],dict(actor=a['actor'],type='close',reason=a['name'])))
  for at,c in sorted(candidates,key=lambda v:v[0]):
   last=max(shots)
   if at-last<gap or N-at<gap//2:continue
   if c['type']==shots[last]['type']:c['type']={'full':'low','medium':'mcu','close':'push','over':'reverse','track':'wide'}.get(c['type'],'medium')
   shots[at]=dict(at=at,**c)
 for e in sc.get('cameras',[]):
  if auto:
   for t in list(shots):
    if t!=1 and abs(t-e['at'])<gap and shots[t]['reason']!='ручной план':del shots[t]
  shots[e['at']]=dict(e,reason='ручной план')
 return arrange(sc,[shots[k] for k in sorted(shots)])
def listing(d):
 result=[];start=0
 for i,sc in enumerate(d['scenes'],1):
  shots=sc['cameras']
  for j,sh in enumerate(shots):
   end=shots[j+1]['at']-1 if j+1<len(shots) else sc['length']
   result.append(dict(sh,scene=i,first=start+sh['at'],last=start+end))
  start+=sc['length']
 return result
def board(rows):
 return '\n'.join(f"{r['scene']:02d} / {r['first']:04d}–{r['last']:04d}  {r['type']:14} {r['actor']:10} {r['cut']:10} {r['reason']}" for r in rows)

