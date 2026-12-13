"""Create a stereo mix, individual dialogue stems and envelope curves."""
from story import *
import sys,wave,numpy as np
import foley as fx
job=Path(sys.argv[1]);d=read(job/'story.json');fps=fx.fps=d['fps']
n=fx.N=round(fx.sr*d['duration']);t=fx.timeline(d['duration'])
fx.mix=np.zeros((n,2));at=1;envs={};voices=read(job/'speech.json');log=[]
def source(p):
 with wave.open(str(p)) as w:
  sr=w.getframerate();a=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(float).reshape(-1,w.getnchannels()).mean(axis=1)/32768
 return np.interp(np.arange(round(len(a)*fx.sr/sr))*sr/fx.sr,np.arange(len(a)),a)
def ramp(t):
 return np.clip(np.minimum(t,t[-1]-t)*15,0,1)
for v in voices:
 start=v['frame'];x=source(ROOT/v['file'] if 'file' in v else job/v['wav'])
 ind=np.flatnonzero(abs(x)>max(.0003,np.max(abs(x))*.012))
 if not len(ind):raise ValueError(f'Нет звука, кадр {start}')
 x=x[max(0,ind[0]-360):ind[-1]+1600];length=v['end']-start+1
 limit=round(length*fx.sr/fps)
 speed=max(1,len(x)/limit);log.append((v['actor'],start,round(len(x)/fx.sr,3),round(speed,3)))
 if speed>1.24:raise ValueError(f'Кадр {start}: реплике нужно {len(x)/fx.sr:.2f} с, увеличьте интервал')
 if speed>1:x=np.interp(np.arange(limit)*speed,np.arange(len(x)),x)
 x=x/max(.01,np.max(abs(x)))*.83
 x*=np.minimum(1,np.minimum(np.arange(len(x)),np.arange(len(x))[::-1])/230)
 fx.put(start,x,v.get('gain',1),v.get('pan',0),.065)
 if v['actor']=='narrator':continue
 curve=envs.setdefault(v['actor'],[0.]*round(d['duration']*fps))
 rms=np.array([np.sqrt((y*y).mean()) if len(y) else 0 for y in np.array_split(np.pad(x,(0,limit-len(x))),length)])
 rms=np.clip((rms/(np.percentile(rms[rms>0],88)+.0001))**.74,0,1)
 for j,r in enumerate(rms):
  amp=.76*r+.14*rms[max(j-1,0)]+.10*rms[min(j+1,length-1)]
  curve[start+j-1]=round(float(max(curve[start+j-1],amp)),4)
for sc in d['scenes']:
 for e in sc.get('audio',[]):
  typ=e['type'];g=e.get('gain',1);p=e.get('pan',0);f=at+e['at']-1
  if typ=='narrator':continue
  length=(e.get('end',sc['length'])-e['at']+1)/fps
  u=fx.timeline(length)
  if typ=='wav':fx.put(f,source(ROOT/e['file'])[:len(u)],g,p)
  elif typ=='ambience':
   for j in [-1,1]:fx.put(f,(fx.noise(u,84,310)*.014+fx.noise(u,1600,7600)*.007)*ramp(u),g,j*.8)
  elif typ=='music':
   y=sum(fx.osc(u,h)*.019 for h in (49,73.43,98,146.83,196.6))
   fx.put(f,y*(.72+.28*np.cos(5*u))*ramp(u),g,p)
   for beat in np.arange(0,length,.63):
    z=fx.timeline(min(.54,length-beat))
    if len(z)>2:fx.put(f+beat*fps,fx.osc(z,58,50,.032)*fx.env(z,.009,.13),.082*g,p)
  elif typ=='steps':
   for frame in np.arange(f,f+length*fps,.456*fps):fx.step(frame,.14*g,p)
  elif typ=='swish':fx.swish(f,min(.4,length),.21*g,p)
  elif typ in ('hit','splash'):fx.thump(f,.36*g,p,typ=='hit')
  else:
   if typ=='bell':
    y=sum(fx.osc(u,h)*np.exp(-u*(2+j))*.125/(1+j*.33) for j,h in enumerate([736,1096,1495,2315,2914]))
   elif typ=='alarm':y=fx.osc(u,530)*.075*(.51+.49*np.cos(u*11))
   elif typ=='rumble':y=(fx.noise(u,48,204)*.085+fx.osc(u,55)*.084)*np.sin(np.pi*u/length)
   elif typ=='click':y=fx.noise(u,560,4200)*.22*np.exp(-56*u)
   elif typ=='power':y=(fx.osc(u,65,620,.31)+fx.noise(u,96,610)*.63)*np.exp(-u*2)*.12
   else:raise ValueError(typ)
   fx.put(f,y*fx.env(u,.002,2*length),g,p,.26)
 at+=sc['length']
with wave.open(str(job/'mix.wav'),'wb') as out:
 out.setnchannels(2);out.setsampwidth(2);out.setframerate(fx.sr)
 out.writeframes((.89*np.tanh(fx.mix*1.52)*32767).astype('<i2').tobytes())
(job/'lips.json').write_text(json.dumps(envs))
(job/'timings.json').write_text(json.dumps(log))
print(log)

