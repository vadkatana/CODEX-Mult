"""Verify PNG structure, checksums and continuity of the delivered sequence."""
import hashlib,struct,zlib
from pathlib import Path
p=Path(__file__).resolve().parents[1]
seen={};dupes=[];bytecount=0
for f in range(1,241):
 path=p/'renders'/'night'/'frames'/('%04d.png'%f)
 data=path.read_bytes();bytecount+=len(data)
 assert data[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',data[16:24])==(960,540),path
 i=8
 while i<len(data):
  size=struct.unpack('>I',data[i:i+4])[0]
  chunk=data[i+4:i+size+8]
  assert zlib.crc32(chunk)==struct.unpack('>I',data[i+8+size:i+12+size])[0],path
  i+=size+12
 assert chunk==b'IEND' and i==len(data),path
 h=hashlib.sha256(data).hexdigest()
 if h in seen:dupes.append((f,seen[h]))
 seen[h]=f
print('240 frames at 960 x 540. PNG CRC OK. Total bytes',bytecount)
print('Byte-identical files',dupes)

