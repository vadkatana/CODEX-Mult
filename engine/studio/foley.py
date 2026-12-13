"""Original procedural Foley. No samples or network dependencies."""
from pathlib import Path
import numpy as np
import wave
home=Path(__file__).resolve().parents[2]
sr=48000
N=1
rng=np.random.default_rng(108)
mix=np.zeros((N,2))
pi=np.pi
def timeline(duration):return np.arange(int(sr*duration))/sr
def env(t,attack,decay):
 return np.minimum(t/attack,1)*np.exp(-t/decay)*np.minimum((t[-1]-t)/.014,1)
def noise(t,lo,hi):
 freq=np.fft.rfftfreq(len(t),1/sr)
 v=np.fft.rfft(rng.normal(size=len(t)))
 v/=np.sqrt(1+(freq/hi)**6)
 if lo:v*=1-np.exp(-(freq/lo)**4)
 a=np.fft.irfft(v,n=len(t))
 return a/a.std()
def osc(t,f,boost=0,rate=.08):
 return np.sin(2*pi*(f*t+boost*rate*(1-np.exp(-t/rate))))
def put(frame,x,gain,pan=0,room=0):
 index=round((frame-1)*sr/fps)
 def add(start,amp,left):
  off=max(0,-start);start=max(0,start)
  n=min(N-start,len(x)-off)
  if n>0:mix[start:start+n]+=x[off:off+n,None]*np.sqrt([.5-.46*left,.5+.46*left])*amp
 add(index,gain,pan)
 if room:
  for i,s in enumerate((.047,.082,.111,.169,.225,.301,.415,.58,.67,.81,1.02)):
   add(index+int(s*sr),gain*room*(.74**i),(-1)**i*.66)
def swish(frame,dur,gain,pan=0):
 t=timeline(dur);x=t/dur
 wind=noise(t,160,590)*(.8-x*.65)+.39*noise(t,800,1950)*x+.16*noise(t,1800,6800)*x**2
 put(frame*1.0-fps*dur*.66,wind*np.sin(pi*x)**2.4,gain,pan,.14)
def step(frame,gain,pan):
 t=timeline(.34)
 hz=rng.uniform(74,114)
 body=osc(t,hz,146,.015)*env(t,.0014,.046)
 click=(.66*noise(t,490,1900)+.24*noise(t,2100,6300))*env(t,.001,.018)
 splash=noise(t,2800,6600)*env(t,.026,.057)*.29
 put(frame,body+click+splash,gain,pan,.18)
 put(frame+.94,body*.45+click*.28,gain,pan,.11)
 if gain>.095:
  for j in range(6):
   d=timeline(.096);p=rng.uniform(1100,3900)
   put(frame+rng.uniform(.16,3),osc(d,p,-p*.41,.011)*env(d,.002,.013),gain*.071,pan+rng.uniform(-.13,.13))
def thump(frame,gain,pan,punch=True):
 t=timeline(1.37)
 skin=.62*noise(t,350,2450)*env(t,.0009,.019)
 low=osc(t,52,157,.03)*env(t,.003,.119)
 cloth=noise(t,90,340)*env(t,.003,.072)*.77
 bass=osc(t,35,28,.078)*env(t,.021,.28)*.8
 put(frame,low+cloth+bass,gain,pan,.24)
 if punch:
  put(frame-.14,skin+.47*noise(t,1800,7600)*env(t,.0008,.029),gain,pan,.31)
  put(frame+.48,noise(t,160,1240)*env(t,.002,.052),gain*.48,pan,.14)
 else:put(frame,noise(t,540,4700)*env(t,.013,.092),gain*.43,pan,.29)
