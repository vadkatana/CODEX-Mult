"""Run with the local CPU Python. Decode AAC and measure stem offsets independently."""
from pathlib import Path
import numpy as np,sys,json,subprocess,math,wave
root=Path(__file__).resolve().parents[2];p=Path(sys.argv[1])
def read(k):return json.loads((p/k).read_text(encoding='utf-8-sig'))
def decode(file):
 args=[root/'tools/bin/ffmpeg.exe','-v','error','-xerror','-i',file,'-vn','-ar','48000','-ac','1','-f','f32le','-']
 return np.frombuffer(subprocess.check_output(args),dtype='<f4').astype(float)
d=read('plan.json');fps=d['fps'];marks=read('marks.json');vis=read('visemes.json')
rows=read('speech.json');alignment=read('alignment.json');video=decode(p/'film.mp4')
out={'aac':[],'feet':{},'closest_heads':None}
for line in rows:
 x=decode(p/line['wav'])
 ind=np.flatnonzero(abs(x)>max(.0003,np.max(abs(x))*.012));x=x[max(0,ind[0]-360):ind[-1]+1600]
 expected=round((line['frame']-1)*48000/fps)
 r=6000;segment=np.pad(video,r)[expected:expected+len(x)+2*r]
 corr=np.correlate(segment.astype('f'),x.astype('f'),'valid')
 peak=np.argmax(corr);lag=int(peak-r)
 coef=float(corr[peak]/max(1e-8,np.linalg.norm(x)*np.linalg.norm(segment[peak:peak+len(x)])))
 assert abs(lag)<1600 and coef>.48,(lag,coef)
 row={'id':line['id'],'sample_lag':lag,'corr':round(coef,4)}
 if line['actor']!='narrator':
  timing=next(e for e in alignment if e['id']==line['id'])
  assert abs(timing['last_cue']-len(x)/48000)<.04
  weights=vis[line['actor']]
  frames=[int(k) for k,v in weights.items() if line['frame']<=int(k)<=line['end'] and sum(v.values())>.08]
  assert frames and max(frames)<=line['frame']+len(x)*fps/48000+1
  row['mouth_frames']=[min(frames),max(frames)]
 out['aac'].append(row)
start=0;gap=999
for scene in d['scenes']:
 end=start+scene['length']
 for tick in marks[start:end]:
  for k in tick:
   for j in tick:
    if k!=j:gap=min(gap,math.dist(tick[k]['face'],tick[j]['face']))
 for name in scene['cast']:
  for side in ['L','R']:
   track=np.array([v[name]['foot.'+side] for v in marks[start:end]])
   floor=np.min(track[:,2]);on_ground=track[:,2]<=floor+.0002
   anchored=on_ground[:-1]&on_ground[1:]
   drift=np.linalg.norm(np.diff(track[:,:2],axis=0),axis=1)[anchored]
   out['feet'][f'{start+1}.{name}.{side}']=dict(ground_pairs=len(drift),max_delta=round(float(max(drift,default=0)),7))
 start=end
out['closest_heads']=round(gap,4) if gap<999 else None
out['profile']=d['profile'];out['frames']=len(marks);out['fps']=fps
assert len(marks)==round(d['duration']*fps)
assert not read('checks.json')['framing']
(p/'sync_qc.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print(out)

