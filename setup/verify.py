"""Verify the frozen baseline plus all current stories. No renders or SAPI required."""
from pathlib import Path
import sys,hashlib,json,subprocess
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import director
manifest=director.read(root/'setup/assets.json')
for name,data in manifest.items():
    path=root/name
    if not path.is_file() or path.stat().st_size!=data['size'] or hashlib.sha256(path.read_bytes()).hexdigest()!=data['sha256']:
        raise SystemExit('Missing or changed release asset: '+name)
for path in sorted((root/'stories').glob('*.json')):
    d=director.load_story(path)
    print(path.name,d['fps'],'fps',director.validate(d),'frames')
for path in [director.FF,director.PROBE]:
    subprocess.run([path,'-version'],stdout=subprocess.DEVNULL,check=True)
if not director.BLENDER.is_file() or not director.PY.is_file():raise SystemExit('Blender missing')
print('Assets OK:',len(manifest))

