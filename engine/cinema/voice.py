"""CPU-only offline TTS. Run from the isolated voice interpreter."""
import os,sys,hashlib,subprocess,re,wave,json,time,shutil
from abc import ABC,abstractmethod
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
os.environ.update(TORCH_HOME=str(ROOT/'temp/torch'),OMP_NUM_THREADS='3',MKL_NUM_THREADS='3')
MODEL=ROOT/'tools/voice/v5_cis_base_nostress.jit'
FF=ROOT/'tools/bin/ffmpeg.exe'
CACHE=ROOT/'assets/audio/cache'
CACHE.mkdir(exist_ok=True,parents=True)
SR=48000
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def encode(x):return json.dumps(x,sort_keys=True,ensure_ascii=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
META=read(ROOT/'catalog/silero.json')
def cmd(cmd):subprocess.run([str(x) for x in cmd],check=True)
def write_wav(path,x):
 with wave.open(str(path),'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR)
  w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
def samples(p):
 with wave.open(str(p)) as w:return np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(float)/32768
def trim(x):
 ii=np.flatnonzero(abs(x)>max(.0003,np.max(abs(x))*.012))
 if not len(ii):raise ValueError('Пустой звуковой сигнал')
 return max(0,ii[0]-360),min(len(x),ii[-1]+1600)
def stress(text,dictionary):
 t=text.lower().replace('–','—').replace('«','').replace('»','')
 t=re.sub('[а-яё+]+',lambda w:dictionary.get(w.group(),w.group()),t)
 t=re.sub(r'(?<!\+)ё','+ё',t)
 unknown=set(t)-set(META['symbols'])
 if unknown:raise ValueError('Недопустимые символы Silero. Запишите числа буквами: '+str(unknown))
 if re.search(r'\+(?![ауоыиэяюёе])',t):raise ValueError('Знак + ставится перед ударной гласной')
 return t
class TTSProvider(ABC):
 @abstractmethod
 def generate(self,settings,out):...
class SileroCPU(TTSProvider):
 def __init__(self):
  import torch
  self.torch=torch;torch.set_num_threads(3);torch.set_num_interop_threads(1)
  self.model=torch.jit.load(str(MODEL),map_location='cpu').eval()
  self.symbols={s:i for i,s in enumerate(META['symbols'])}
 def phrase(self,text,voice,seed):
  torch=self.torch;torch.manual_seed(seed)
  codes=[2]+[self.symbols[c] for c in text]+[1]
  with torch.inference_mode():
   seq=torch.LongTensor([codes]);speaker=torch.LongTensor([META['speakers'][voice]])
   y=self.model(seq,speaker)
   # Reproduce the pinned graph's duration path in mel frames.
   durations=(self.model.dur_predictor(seq,speaker).exp()-1).round().clamp(min=0).flatten().tolist()
   durations[0]=min(5,durations[0])
  wave_data=y.detach().cpu().numpy().reshape(-1).copy()
  lo,hi=trim(wave_data)
  scale=len(wave_data)/sum(durations)
  if not 540<=scale<=650:raise ValueError(f'Unexpected mel duration {scale}')
  events=[];p=0
  for ch,frames in zip(' '+text+' ',durations):
   a=max(0,p*scale-lo);p+=frames;end=min(hi-lo,p*scale-lo)
   if end>a:events.append([ch,a,end])
  return wave_data[lo:hi],events
 def generate(self,v,out):
  tokens=[stress(x.strip(),v.get('stress',{})) for x in v['text'].split('|') if x.strip()]
  if not tokens:raise ValueError('Пустая реплика')
  marks={'question':'?','emphasis':'!','statement':'.'}
  if v.get('intonation') in marks:tokens[-1]=tokens[-1].rstrip('?!.,…')+marks[v['intonation']]
  buffer=[];cues=[]
  for i,t in enumerate(tokens):
   if i:buffer.append(np.zeros(round(SR*v.get('pause_ms',260)*v.get('speed',1)/1000)))
   x,events=self.phrase(t,v['voice'],120+i+v.get('take',0))
   offset=sum(len(y) for y in buffer)
   cues.extend([[ch,a+offset,end+offset] for ch,a,end in events])
   x*=np.minimum(1,np.minimum(np.arange(len(x)),np.arange(len(x))[::-1])/150)
   buffer.append(x)
  y=np.concatenate(buffer);write_wav(out,.9*y/max(.0001,abs(y).max()))
  return [(ch,a/len(y),end/len(y)) for ch,a,end in cues]
class FileInput(TTSProvider):
 def generate(self,v,out):
  p=(ROOT/v['file']).resolve()
  if not p.is_relative_to((ROOT/'assets/audio').resolve()):raise ValueError(p)
  cmd([FF,'-v','error','-y','-i',p,'-vn','-ar',SR,'-ac',1,'-c:a','pcm_s16le',out])
class Studio:
 def __init__(self):
  self.providers={'file':FileInput()}
  self.pin=read(ROOT/'tools/voice/weights.json')
  if digest(MODEL.read_bytes())!=self.pin['sha256']:raise ValueError('Не совпал SHA-256 весов Silero')
 def render(self,v,dst):
  which='file' if 'file' in v else v.get('provider','silero')
  params={k:v[k] for k in ('voice','text','file','speed','pause_ms','intonation','stress','take') if k in v}
  params.update(provider=which,version=2,sha=digest((ROOT/v['file']).read_bytes()) if which=='file' else self.pin['sha256'])
  h=digest(encode(params));target=CACHE/(h+'.wav');hit=target.is_file()
  if not hit:
   if which=='silero' and which not in self.providers:self.providers[which]=SileroCPU()
   tmp=CACHE/(h+f'.{os.getpid()}.wav')
   cues=self.providers[which].generate(v,tmp)
   speed=v.get('speed',1)
   if speed!=1:
    changed=tmp.with_suffix('.tempo.wav')
    cmd([FF,'-v','error','-y','-i',tmp,'-af',f'atempo={speed}','-ar',SR,changed])
    tmp.unlink();tmp=changed
   if cues:save(CACHE/(h+".cues.json"),cues)
   os.replace(tmp,target);save(CACHE/(h+'.json'),params)
  shutil.copyfile(target,dst)
  if which=='silero':shutil.copyfile(CACHE/(h+".cues.json"),dst.with_suffix(".cues.json"))
  y=samples(dst)
  info=dict(cache=h,hit=hit,seconds=round(len(y)/SR,4),peak_db=round(float(20*np.log10(abs(y).max()+1e-8)),2))
  print(dst.name,info,flush=True)
  return info
def pitch(x):
 # Autocorrelation of voiced 50-ms windows, for audition sorting only.
 x=x[::6];freqs=[]
 for i in range(0,len(x)-400,170):
  v=x[i:i+400].copy();v-=v.mean()
  if np.mean(v**2)<.0008:continue
  ac=np.correlate(v,v,'full')[399:];ac/=ac[0]
  peaks=[n for n in range(25,114) if ac[n-1]<ac[n]>ac[n+1] and ac[n]>.42]
  if peaks:freqs.append(8000/max(peaks,key=lambda n:ac[n]))
 return round(float(np.median(freqs)),1) if freqs else None
def audition(studio,all_voices=False):
 conf=read(ROOT/'catalog/voice_lab.json');base=ROOT/'assets/audio/voice_lab'
 if all_voices:base=base/'scan'
 base.mkdir(parents=True,exist_ok=True);data={}
 table={sp:{'voice':sp} for sp in META['speakers']} if all_voices else conf['voices']
 for name,v in table.items():
  text='Посл+едний трамв+ай ид+ёт по мост+у.' if all_voices else ' | '.join(conf['texts'])
  dst=base/(name+'.wav');info=studio.render(dict(v,text=text),dst)
  data[name]=dict(info,voice=v['voice'],median_f0=pitch(samples(dst)));save(base/'levels.json',data)
if __name__=='__main__':
 studio=Studio();action=sys.argv[1]
 if action in ('lab','scan'):audition(studio,action=='scan')
 else:
  job=Path(action);lines=read(job/'speech.json');report=[]
  for v in lines:
   path=job/v['wav'];info=studio.render(v,path)
   lo,hi=trim(samples(path));ratio=(hi-lo)/SR/((v['end']-v['frame']+1)/v['fps'])
   if ratio>1.003:raise ValueError(f"{v['id']} needs {(hi-lo)/SR:.2f} s, extend its interval or change speed")
   report.append(info)
  save(job/'voice_report.json',report)
  from visemes import timeline
  timeline(job,lines)

