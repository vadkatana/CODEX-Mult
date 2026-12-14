"""Public Python interface and CLI for a single local worker on Windows."""
import argparse,sys,hashlib,subprocess,os,shutil,time,tempfile,zlib,struct
from engine.studio.story import *
_local=ROOT/'tools/runtime.json'
_runtime=read(_local) if _local.is_file() else {}
_default=Path(os.environ.get('ProgramFiles',''))/'Blender Foundation/Blender 5.2/blender.exe'
BLENDER=Path(os.environ.get('TOON_BLENDER') or _runtime.get('blender') or shutil.which('blender') or _default)
if not BLENDER.is_absolute():BLENDER=ROOT/BLENDER
if _runtime.get('pwsh'):
 os.environ['PATH']=str((ROOT/_runtime['pwsh']).parent)+os.pathsep+os.environ.get('PATH','')
PY=BLENDER.parent/'5.2/python/bin/python.exe'
BIN=ROOT/'tools/bin';FF=BIN/'ffmpeg.exe';PROBE=BIN/'ffprobe.exe'
if os.name!='nt':
 # The silent lab only needs Python with NumPy, Blender and the system codecs.
 PY=Path(os.environ.get('TOON_PYTHON') or sys.executable)
 FF=Path(shutil.which('ffmpeg') or FF);PROBE=Path(shutil.which('ffprobe') or PROBE)
ENGINE=ROOT/'engine/studio'
from engine.cinema import contract,planner,montage
from engine.studio.story import validate as validate_v1
CIN=ROOT/'engine/cinema'
VOICE=ROOT/'tools/voice/cpu/Scripts/python.exe'
def validate(d):return contract.validate(d) if d.get('version')==2 else validate_v1(d)
def save(p,v):
 tmp=p.with_suffix(f'.{os.getpid()}.tmp')
 tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
 os.replace(tmp,p)
def load_story(path):
 d=read(path);validate(d);return d
def validate_project(d,check_tools=True):
 """Check the contract, required local executables and installed voices before a job."""
 n=validate(d)
 if check_tools:
  missing=[str(x) for x in (BLENDER,PY,FF,PROBE) if not x.is_file()]
  if missing:raise ValueError("Нет инструментов: "+", ".join(missing))
  if d['version']==2:
   if not contract.lines(d):return n
   for tool in (VOICE,ROOT/'tools/voice/v5_cis_base_nostress.jit',ROOT/'tools/rhubarb/rhubarb.exe'):
    if not tool.is_file():raise ValueError('Нет '+str(tool))
   return n
  used=set();people=profiles(d)
  for scene in d['scenes']:
   for event in scene.get('dialogue',[])+scene.get('audio',[]):
    if 'text' in event:
     who=event.get('actor')
     used.add(C['voices'][event.get('voice',people.get(who,{}).get('voice','pavel'))])
  if used:
   if not shutil.which('pwsh'):raise ValueError("Для локальной речи нужен PowerShell 7")
   cmd="Add-Type -AssemblyName System.Speech; $s=[System.Speech.Synthesis.SpeechSynthesizer]::new(); try{$s.GetInstalledVoices()|ForEach-Object{if($_.Enabled){$_.VoiceInfo.Name}}}finally{$s.Dispose()}"
   result=subprocess.run(['pwsh','-NoProfile','-Command',cmd],stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',errors='replace')
   absent=used-set(result.stdout.splitlines())
   if absent:raise ValueError('Нет голосов Windows: '+', '.join(sorted(absent))+'. Укажите WAV вместо text.')
 return n
def create_project(story):
 validate(story)
 h=hashlib.sha256(json.dumps(story,sort_keys=True,ensure_ascii=False).encode())
 for p in [CAT,ROOT/C['characters']['hero']['model'],*sorted(ENGINE.glob('*.py')),ROOT/'engine/night/street.py',ROOT/'scripts/voices.ps1']:
  h.update(p.read_bytes())
 if story['version']==2:
  if story['profile']!='fast':h.update((CIN/'quality/build.py').read_bytes())
  for p in [ROOT/contract.C['locomotion'],*sorted(CIN.glob('*.py')),ROOT/'catalog/cinema.json',ROOT/'tools/voice/weights.json',ROOT/'catalog/silero.json']:
   h.update(p.read_bytes())
 for scene in story['scenes']:
  for e in scene.get('dialogue',[])+scene.get('audio',[]):
   if 'file' in e:h.update((ROOT/e['file']).read_bytes())
 folder=ROOT/'projects'/story['id']/h.hexdigest()[:12]
 for p in ['frames','previews','logs']:(folder/p).mkdir(parents=True,exist_ok=True)
 if not (folder/'story.json').exists():save(folder/'story.json',story)
 if story['version']==2 and not (folder/'shots.txt').exists():
  plan=contract.compile_story(story);rows=planner.listing(plan)
  save(folder/'plan.json',plan);save(folder/'shots.json',rows)
  (folder/'shots.txt').write_text(planner.board(rows),encoding='utf8')
 return folder
def child(cmd,job,log):
 env=os.environ.copy()
 env.update(TEMP=str(ROOT/'temp'),TMP=str(ROOT/'temp'),BLENDER_USER_RESOURCES=str(ROOT/'temp/blender'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONIOENCODING='utf8')
 with (job/'logs'/log).open('ab') as stream:
  ret=subprocess.run([str(x) for x in cmd],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
 if ret:raise RuntimeError(str(job/'logs'/log)+'\n'+(job/'logs'/log).read_text(encoding='utf8',errors='replace')[-950:])
def audio(job,d):
 if d['version']==2:
  lines=contract.lines(d);save(job/'speech.json',lines)
  if lines:child([VOICE,'-B',CIN/'voice.py',job],job,'voice.log')
  else:
   save(job/'visemes.json',{});save(job/'alignment.json',[])
  for l in lines:l.pop('file',None)
  save(job/'speech.json',lines)
  child([PY,'-B',ENGINE/'mix.py',job],job,'audio.log')
  return
 chars=profiles(d);voices=[];tts=[];start=0
 for sc in d['scenes']:
  for line in sc.get('dialogue',[])+[a for a in sc.get('audio',[]) if a['type']=='narrator']:
   who=line.get('actor','narrator')
   v=dict(line,actor=who,frame=start+line['at'],end=start+line['end'])
   if 'text' in v:
    v['wav']=f'voice_{len(voices):03d}.wav'
    tts.append(dict(wav=v['wav'],name=C['voices'][v.get('voice',chars.get(who,{}).get('voice','pavel'))],text=v['text']))
   voices.append(v)
  start+=sc['length']
 save(job/'tts.json',tts);save(job/'speech.json',voices)
 if tts:child(['pwsh','-NoProfile','-File',ROOT/'scripts/voices.ps1',job],job,'voice.log')
 child([PY,'-B',ENGINE/'mix.py',job],job,'audio.log')
def cancel(job):
 (job/'cancel').touch()
def progress(job):
 p=job/'status.json';s=read(p) if p.exists() else {'state':'created'}
 s.update(done=len(list((job/'frames').glob('??????.png'))),total=validate(read(job/'story.json')))
 return s
def export_mp4(job,*,frame_dir=None,caption_filter=None):
 d=load_story(job/'story.json');count=validate(d)
 frame_dir=frame_dir or job/'frames'
 for f in range(1,count+1):
  p=frame_dir/f'{f:06d}.png'
  if not p.is_file():raise ValueError(f'Нет кадра {f}')
 target=job/'film.mp4';tmp=job/'encoding.mp4'
 filters=montage.video(read(job/'plan.json')) if d['version']==2 else []
 if caption_filter:
  filters=['-vf',','.join([*filters[1:],caption_filter])]
 child([FF,'-y','-loglevel','error','-xerror','-framerate',d['fps'],'-start_number','1','-i',frame_dir/'%06d.png','-i',job/'mix.wav',*filters,'-c:v','libx264','-preset','fast','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',tmp],job,'encode.log')
 report=json.loads(subprocess.check_output([PROBE,'-v','error','-count_frames','-show_entries','stream=codec_name,nb_read_frames,width,height,r_frame_rate,duration,sample_rate,channels','-of','json',tmp]))
 v,a=report['streams']
 if int(v['nb_read_frames'])!=count or [v['width'],v['height']]!=d['resolution'] or abs(float(a['duration'])-d['duration'])>.08:raise RuntimeError(report)
 save(job/'probe.json',report);os.replace(tmp,target)
 return target
def execute(job,action,frames='',background=False):
 d=load_story(job/'story.json')
 if create_project(d)!=job.resolve():raise ValueError('Изменились ресурсы или код. Создайте новую ревизию.')
 if action!='export' and not (job/'lips.json').exists():validate_project(d)
 lock=job/'worker.lock'
 try:
  with lock.open('x') as out:out.write(str(os.getpid()))
 except FileExistsError:raise RuntimeError('Ревизия уже занята')
 def state(x,**kw):save(job/'status.json',dict(state=x,**kw))
 try:
  if not background:(job/'cancel').unlink(missing_ok=True)
  if (job/'cancel').exists():state('cancelled');return
  if action=='export':state('export');export_mp4(job);state('complete');return
  if action=='audio' or not (job/'lips.json').exists():
   state('audio');audio(job,d)
   if action=='audio':state('audio_ready');return
  if (job/'cancel').exists():state('cancelled');return
  blend=job/'scene.blend'
  engine=CIN if d['version']==2 else ENGINE
  if not blend.is_file():
   state('build')
   builder=CIN/'quality/build.py' if d['version']==2 and d['profile']!='fast' else engine/'build.py'
   child([BLENDER,'-b','--factory-startup','--python-exit-code','1','-P',builder,'--',job],job,'build.log')
  if (job/'cancel').exists() or not blend.is_file():state('cancelled');return
  if action=='build':state('built');return
  state(action)
  child([BLENDER,'-b',blend,'--python-exit-code','1','-P',engine/'render.py','--',job,action,frames],job,'render.log')
  if (job/'cancel').exists():state('cancelled');return
  if action=='preview':state('preview_ready');return
  if action=='rerender' and progress(job)['done']<validate(d):state('partial');return
  state('export');export_mp4(job);state('complete')
 except Exception as e:state('failed',error=str(e));raise
 finally:lock.unlink(missing_ok=True)
def preview(job,frames=''):return execute(job,'preview',frames)
def start_render(job):
 if (job/'worker.lock').exists():raise RuntimeError('Задача уже выполняется')
 (job/'cancel').unlink(missing_ok=True)
 return subprocess.Popen([sys.executable,'-B',__file__,'worker',str(job)],cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).pid
def resume(job):return start_render(job)
if __name__=='__main__':
 cli=argparse.ArgumentParser()
 cli.add_argument('action',choices=['validate','create','audio','build','preview','render','start','status','cancel','resume','export','worker','shots','board','rerender','revoice'])
 cli.add_argument('path');cli.add_argument('--frames',default='')
 cli.add_argument('--scene',type=int);cli.add_argument('--line');cli.add_argument('--voice');cli.add_argument('--file')
 a=cli.parse_args()
 try:
  path=Path(a.path)
  if a.action=='validate':print('OK',validate_project(read(path)),'frames');sys.exit(0)
  job=path.resolve() if path.is_dir() else create_project(load_story(path))
  if not job.is_relative_to(ROOT/'projects') or not (job/'story.json').is_file():raise ValueError('Не найден каталог проекта')
  print(job,flush=True)
  if a.action=='shots':print((job/'shots.txt').read_text(encoding='utf8'))
  elif a.action=='board':
   preview(job,a.frames)
   child(['pwsh','-NoProfile','-File',ROOT/'scripts/studio_sheet.ps1',job,'previews','2','480'],job,'board.log')
  elif a.action=='rerender':
   src=load_story(job/'story.json')
   if src['version']!=2 or not a.scene or not 1<=a.scene<=len(src['scenes']):raise ValueError('V2: --scene от 1')
   start=sum(sc['length'] for sc in src['scenes'][:a.scene-1])+1
   execute(job,'rerender',f"{start},{start+src['scenes'][a.scene-1]['length']-1}")
  elif a.action=='revoice':
   src=load_story(job/'story.json')
   if src['version']!=2 or not a.line or (a.file and a.voice):raise ValueError('V2: --line id [--file путь | --voice имя]')
   row=next((x for sc in src['scenes'] for x in sc.get('dialogue',[])+sc.get('audio',[]) if x.get('id')==a.line),None)
   if not row:raise ValueError('Нет такой реплики с id')
   if a.file:row.pop('text',None);row['file']=a.file
   elif a.voice:row['voice']=a.voice
   row['take']=row.get('take',0)+1
   job=create_project(src);print(job);execute(job,'audio')
  elif a.action=='cancel':cancel(job)
  elif a.action in ('start','resume'):print('PID',start_render(job))
  elif a.action not in ('status','create'):execute(job,'render' if a.action=='worker' else a.action,a.frames,background=a.action=='worker')
  print(progress(job))
 except (ValueError,OSError,RuntimeError,KeyError,TypeError) as err:print('ERROR',err,file=sys.stderr);sys.exit(1)


