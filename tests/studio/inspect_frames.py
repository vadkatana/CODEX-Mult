"""Final readback of source sequence and FFprobe metadata."""
import sys,zlib,struct,hashlib,csv,statistics,json
from pathlib import Path
p=Path(sys.argv[1])
d=json.loads((p/'story.json').read_text(encoding='utf8'));n=round(d['fps']*d['duration'])
report=json.loads((p/'probe.json').read_text(encoding='utf8'))
v,a=report['streams']
assert v['r_frame_rate']==str(d['fps'])+'/1' and int(v['nb_read_frames'])==n
for stream in (v,a):assert abs(float(stream['duration'])-d['duration'])<.05
seen=set();size=0
for f in range(1,n+1):
 buf=(p/f'frames/{f:06d}.png').read_bytes()
 assert buf[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack('>II',buf[16:24]))==d['resolution']
 i=8
 while i+12<=len(buf):
  m=int.from_bytes(buf[i:i+4],'big')
  chunk=buf[i+4:i+8+m]
  assert zlib.crc32(chunk)==int.from_bytes(buf[i+8+m:i+12+m],'big'),f
  i+=m+12
 assert i==len(buf) and chunk==b'IEND'
 size+=len(buf);seen.add(hashlib.sha256(buf).hexdigest())
times={int(i):float(t) for i,t in csv.reader((p/'logs/frames.csv').read_text().splitlines())}
assert set(times)==set(range(1,n+1))
checks=json.loads((p/'checks.json').read_text())
result=dict(count=n,distinct=len(seen),png_bytes=size,mp4_bytes=(p/'film.mp4').stat().st_size,seconds=round(sum(times.values()),3),average=round(statistics.mean(times.values()),4),median=round(statistics.median(times.values()),4),max=max(times.values()),framing=len(checks['framing']),max_ik=max(checks['ik_error'].values()))
print(result)
(p/'qc.json').write_text(json.dumps(result,indent=2))

