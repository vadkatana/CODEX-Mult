"""Original procedural Foley. No samples or network dependencies."""
from pathlib import Path
import numpy as np
import wave
home=Path(__file__).resolve().parents[2]
sr=48000
N=10*sr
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
 index=round((frame-1)*sr/24)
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
 put(frame-24*dur*.66,wind*np.sin(pi*x)**2.4,gain,pan,.14)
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
# City bed, light drizzle and traffic. Dip right before the counter.
t=timeline(10)
duck=1-.92*np.exp(-((t-7.33)/.29)**2)
for d in (-1,1):
 put(1,(noise(t,90,300)*.011+noise(t,1600,6100)*.006)*duck,1,d)
 put(1,(osc(t,55+d*.17)+.54*osc(t,82.4+d*.25)+.14*osc(t,166.4))*duck,.023,d*.58)
for i in range(96):
 u=timeline(.16)
 put(rng.uniform(1,240),noise(u,1200,5200)*env(u,.002,.012),rng.uniform(.004,.012),rng.uniform(-1,1))
for fr in (11,47,83,123,155,205):
 u=timeline(2.4)
 for f,g in [(41.2,.068),(82.4,.039),(123.54,.014),(166,.008)]:
  put(fr,osc(u,f,1.5,.51)*env(u,.097,.87),g)
for f in (7,19,32,44):step(f,.147,-.32)
for f in (35,47,60,73):step(f,.074,-.71)
for f in (38,49,59,69):step(f,.115,.38)
for f in (44,56,67,78):step(f,.072,.67)
swish(54,.32,.044,-.1);swish(77,.43,.045,.36)
swish(90.9,.26,.245,.21);thump(92,.42,-.22)
step(105,.148,-.16);swish(110,.52,.11,-.19)
thump(116,.27,-.32,False);step(118,.163,-.28)
swish(141,.44,.037,-.14);swish(157,.66,.085,-.33);step(167,.139,-.16)
# Tension accelerando and abrupt stop.
for fr in (124,136,147,156,164,170):
 u=timeline(.74);put(fr,env(u,.007,.101)*osc(u,65,56,.048),.103,0,.25)
u=timeline(1.65)
put(135,(.37*noise(u,260,680)+.25*osc(u,171,-120,1.2))*np.linspace(0,1,len(u))**2*np.minimum((u[-1]-u)/.14,1),.101)
swish(178.7,.26,.32,-.18)
thump(180,.71,.12)
u=timeline(2.39)
put(180,(osc(u,1530)+.48*osc(u,2053))*env(u,.026,.45),.026,.24,.21)
swish(191,.54,.138,.42);thump(203,.415,.63,False)
step(207,.145,.55);step(214,.104,.56)
u=timeline(1.44)
put(207,(osc(u,55)+.42*osc(u,110)+.34*osc(u,164.81))*env(u,.138,1.13),.089)
mix*=np.minimum(1,t/.09)[:,None]*np.minimum(1,(10-t)/.37)[:,None]
mix=np.tanh(mix*1.58)*.88
with wave.open(str(home/'exports/night.wav'),'wb') as stream:
 stream.setnchannels(2);stream.setsampwidth(2);stream.setframerate(sr)
 stream.writeframes((mix*32767).astype('<i2').tobytes())
print('Stereo 48 kHz peak / RMS dBFS',20*np.log10(abs(mix).max()),10*np.log10(np.mean(mix**2)))
