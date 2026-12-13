"""One-second live integration test, using real local Eevee, FFmpeg and SAPI."""
from pathlib import Path
import sys,time,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import director as api
def wait_until(job,pred):
 start=time.monotonic()
 while time.monotonic()-start<210:
  state=api.progress(job)
  if state['state']=='failed':raise RuntimeError(state)
  if pred(state):return state
  time.sleep(.2)
 raise TimeoutError(api.progress(job))
story=api.load_story(Path(__file__).with_name('resume.json'))
job=api.create_project(story)
if api.progress(job)['done']>0:
 story['id']='resume_'+str(int(time.time()))
 job=api.create_project(story)
print(job,flush=True)
api.start_render(job)
print('in progress',wait_until(job,lambda s:s['done']>=2),flush=True)
api.cancel(job)
print('stopped',wait_until(job,lambda s:s['state']=='cancelled' and not (job/'worker.lock').exists()),flush=True)
frames=list((job/'frames').glob('??????.png'))
assert 2<=len(frames)<24
def signature(p):return (p.stat().st_mtime_ns,hashlib.sha256(p.read_bytes()).digest())
proof={p:signature(p) for p in frames}
api.resume(job)
print('resumed',wait_until(job,lambda s:s['state']=='complete'),flush=True)
assert all(signature(p)==sig for p,sig in proof.items())
assert (job/'film.mp4').is_file()
print('PASS: original timestamps and checksums preserved for',len(frames),'frames')

