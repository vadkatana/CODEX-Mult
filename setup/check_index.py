"""Local preflight, checks Git index bytes. Does not expose matched values."""
from pathlib import PurePosixPath
import re,subprocess,sys
entries=subprocess.check_output(['git','ls-files','--stage','-z']).split(b'\0')
batch=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
bad=[];files=total=largest=0
secret=re.compile(rb'''(?ix)
 (?:gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{40,}|sk-(?:proj-)?[a-z0-9_-]{32,}|
 (?:AKIA|ASIA)[A-Z0-9]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[a-z0-9-]{15,}|
 -----BEGIN[ \w-]*PRIVATE[ ]KEY-----|https?://[^/\s:@]+:[^/\s@]+@|
 (?:password|passwd|api[_-]?key|client[_-]?secret|auth[_-]?token|access[_-]?token|github_token)
 ["']?\s*[:=]\s*["']?[^\s"'\{\}$]{8,})''')
for item in entries:
    if not item:continue
    meta,raw=item.split(b'\t',1);mode,oid,stage=meta.split()
    name=raw.decode();p=PurePosixPath(name)
    if mode not in (b'100644',b'100755') or stage!=b'0':bad.append((name,'mode'));continue
    batch.stdin.write(oid+b'\n');batch.stdin.flush()
    n=int(batch.stdout.readline().split()[-1])
    blob=batch.stdout.read(n);batch.stdout.read(1);files+=1;total+=n;largest=max(n,largest)
    if n>=50*1024**2:bad.append((name,'size'))
    if set(p.parts)&{'references','frames','__pycache__','cache','temp','logs','renders','projects','venv','.venv'} or p.suffix.lower() in {'.jit','.exe','.dll','.pt','.whl','.zip','.pem','.key','.pfx'}:bad.append((name,'excluded'))
    if re.search(rb'(?i)R:[\\/]ToonFactory|C:[\\/]Users[\\/]',blob) and p.suffix in ('.py','.ps1','.json','.html'):bad.append((name,'machine path'))
    if secret.search(blob):bad.append((name,'possible secret'))
batch.stdin.close();batch.wait()
print('files',files,'bytes',total,'max',largest,'alerts',len(bad))
for alert in bad:print(*alert)
sys.exit(bool(bad))

