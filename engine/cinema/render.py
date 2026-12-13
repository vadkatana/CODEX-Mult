import sys,time,json,os,struct,zlib
from pathlib import Path
import bpy as b
job,action,subset=sys.argv[sys.argv.index('--')+1:];job=Path(job)
s=b.context.scene;preview=action=='preview'
frames=range(1,s.frame_end+1)
if action=="rerender":
 start,end=map(int,subset.split(","));frames=range(start,end+1)
if preview:
 s.eevee.taa_render_samples=3
 frames=list(map(int,subset.split(','))) if subset else json.loads((job/'checks.json').read_text())['preview']
out=job/('previews' if preview else 'frames')
def valid(file):
 if not file.exists():return False
 buf=file.read_bytes()
 if len(buf)<48 or buf[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack('>II',buf[16:24])!=(s.render.resolution_x,s.render.resolution_y):return False
 i=8
 while i+12<=len(buf):
  n=int.from_bytes(buf[i:i+4],'big')
  if i+n+12>len(buf):return False
  chunk=buf[i+4:i+8+n]
  if zlib.crc32(chunk)!=int.from_bytes(buf[i+8+n:i+12+n],'big'):return False
  i+=n+12
 return i==len(buf) and chunk==b'IEND'
with (job/'logs'/('preview.csv' if preview else 'frames.csv')).open('a',buffering=1) as log:
 for f in frames:
  if (job/'cancel').exists():break
  if not 1<=f<=s.frame_end:raise ValueError(f)
  p=out/f'{f:06d}.png'
  if action!="rerender" and valid(p):continue
  t=time.perf_counter();s.frame_set(f);tmp=out/'pending.png';s.render.filepath=str(tmp)
  b.ops.render.render(write_still=True)
  if not valid(tmp):raise ValueError(tmp)
  os.replace(tmp,p);log.write(f'{f},{time.perf_counter()-t:.4f}\n')

