"""Silero token timing for generated lines, Rhubarb phonetic cues for recordings."""
from pathlib import Path
import json,subprocess,math
from voice import samples,trim,SR,read,save,ROOT
SHAPES=['rest','open','A','O','U','I','E','MBP','FV','mid']
RHU={'A':'MBP','B':'mid','C':'E','D':'A','E':'O','F':'U','G':'FV','H':'I','X':'rest'}
def shape(ch,stressed):
 if ch in 'бпм':return 'MBP'
 if ch in 'фв':return 'FV'
 if ch in 'оуёю':
  if ch=='о' and not stressed:return 'open'
  return 'O' if ch in 'оё' else 'U'
 if ch in 'ая':return 'A' if stressed else 'open'
 if ch in 'иеыэ':return 'I' if ch in 'иы' else 'E'
 if ch in 'шжчщ':return 'U'
 return 'mid' if ch.isalpha() else 'rest'
def analyze(path,v):
 x=samples(path);lo,hi=trim(x);limit=(hi-lo)/SR
 raw=path.with_suffix('.cues.json')
 if raw.exists() and 'file' not in v:
  rows=read(raw);kind='Silero token durations + Russian graphemes';stressed=False;events=[]
  for ch,a,end in rows:
   if ch=='+':stressed=True;continue
   name=shape(ch,stressed);stressed=False
   events.append((name,(a*len(x)-lo)/SR,(end*len(x)-lo)/SR))
 else:
  raw=path.with_suffix('.rhubarb.json')
  subprocess.run([ROOT/'tools/rhubarb/rhubarb.exe','-r','phonetic','--threads','2','--extendedShapes','GHX','-f','json','-o',raw,path],check=True)
  events=[(RHU[e['value']],e['start']-lo/SR,e['end']-lo/SR) for e in read(raw)['mouthCues']]
  kind='Rhubarb phonetic'
 clipped=[(name,max(0,a),min(end,limit)) for name,a,end in events if end>0 and a<limit]
 return clipped,limit,kind
def timeline(job,lines):
 result={};report=[]
 for v in lines:
  if v['actor']=='narrator':continue
  path=job/v['wav'];fps=v['fps'];events,limit,source=analyze(path,v)
  if not events:raise ValueError('No visemes for '+v['id'])
  save(path.with_suffix('.visemes.json'),dict(source=source,timeline=events))
  target=result.setdefault(v['actor'],{})
  for n in range(v['end']-v['frame']+1):
   t=(n+.5)/fps
   if t>limit+.03:break
   weights={}
   for name,a,z in events:
    if a>t+.086:break
    if z<t-.08:continue
    distance=max(a-t-.008,t+.008-z,0.)
    sigma=.014 if name=='MBP' else .023
    weight=math.exp(-.5*(distance/sigma)**2)*(2.6 if name=='MBP' else 1)
    weights[name]=weights.get(name,0)+weight
   total=max(.01,sum(weights.values()))
   if total>.02:target[str(v['frame']+n)]={k:round(x/total,4) for k,x in weights.items() if x/total>.009 and k!='rest'}
  report.append(dict(id=v['id'],actor=v['actor'],source=source,start=v['frame'],duration=limit,
    cue_count=len(events),forms=sorted(set(e[0] for e in events)),last_cue=events[-1][2]))
 save(job/'visemes.json',result);save(job/'alignment.json',report)

