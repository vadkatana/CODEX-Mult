from engine.studio import story as old
from engine.studio.story import ROOT,read,fields,check,member,num,vec,color,slug
from .planner import plan
import copy,re
C=read(ROOT/'catalog/cinema.json')
S=read(ROOT/'catalog/silero.json')
SPEECH='voice speed pause_ms stress intonation take provider'
def speech(obj,w):
 if 'voice' in obj:member(obj['voice'],S['speakers'],w)
 if 'provider' in obj:member(obj['provider'],['silero'],w)
 if 'intonation' in obj:member(obj['intonation'],['question','statement','emphasis','natural'],w)
 for k,a,b in [('speed',.75,1.35),('pause_ms',0,5000),('take',0,99999)]:
  if k in obj:num(obj[k],w,a,b,k!='speed')
 if 'stress' in obj:
  check(isinstance(obj['stress'],dict),w,'stress нужен словарь')
  for a,b in obj['stress'].items():check(isinstance(b,str) and b.replace('+','')==a and a==a.lower(),w,'неверное ударение')
def compile_story(d):
 p=copy.deepcopy(d)
 for sc in p['scenes']:
  sc['cameras']=plan(sc,p['fps'],sc.get('auto',p.get('auto',not sc.get('cameras'))))
 return p
def validate(d):
 d.setdefault('fps',30);profile=d.setdefault('profile','fast');orientation=d.setdefault('orientation','landscape')
 member(profile,C['profiles'],'profile');member(orientation,C['orientation'],'orientation')
 xy=C['profiles'][profile][:2]
 if orientation=='portrait':xy=xy[::-1]
 check(d.setdefault('resolution',xy)==xy,'resolution','размер задаёт профиль')
 fields(d,'project','version id title duration fps resolution characters scenes profile orientation auto grade','version id title duration characters scenes')
 check(d['version']==2,'version','нужна версия 2')
 grade=d.get('grade',{});fields(grade,'grade','exposure gamma saturation contrast')
 for k,v in grade.items():num(v,k,-3 if k=='exposure' else .2,3)
 if 'auto' in d:check(type(d['auto']) is bool,'auto','нужен boolean')
 check(isinstance(d['scenes'],list) and type(d['characters']) is dict,'story','нет сцен или персонажей')
 data=copy.deepcopy(d);data['version']=1
 for k in ('profile','orientation','auto','grade'):data.pop(k,None)
 for k,p in data['characters'].items():
  speech(p,k)
  for key in SPEECH.split():p.pop(key,None)
  num(p.pop('secondary',1),k,0,2)
 ids=set()
 for i,sc in enumerate(data['scenes']):
  raw=d['scenes'][i];w=f'scene {i+1}';cast=sc['cast']
  member(sc.pop('transition','cut'),C['transitions'],w)
  num(sc.pop('tempo',1),w,.4,2);num(sc.pop('tension',.35),w,0,1)
  check(type(sc.pop('auto',False)) is bool,w,'auto нужен boolean')
  light=sc.get('lighting',{});member(light.pop('scheme','night'),C['schemes'],w)
  for key in ['key','fill','rim','practical','haze']:num(light.pop(key,1),w,0,4)
  for v in sc.pop('vehicles',[]):
   fields(v,w,'type at end from to','type at end from to')
   member(v['type'],['tram','car'],w)
   num(v['at'],w,1,sc['length']-1,True);num(v['end'],w,v['at']+1,sc['length'],True)
   for k in ('from','to'):vec(v[k],3,w)
  for p in sc.get('props',[]):
   if p[0] in C['props']:
    from engine.production import set_assets
    if p[0] in set_assets.ASSETS:set_assets.source(p[0])
    p[0]="bench"
  if sc['location'] in C['locations']:sc['location']='empty'
  motion=sc.pop('locomotion',{})
  fields(motion,w,'start brake change turn through clips')
  if 'clips' in motion:
   from .motion_bank import load, GAITS
   fields(motion['clips'],w,' '.join(GAITS))
   for gait,key in motion['clips'].items():load(key,gait)
  for key in ('start','brake','change','turn'):
   if key in motion:num(motion[key],w,1,120,True)
  check(type(motion.get('through',False)) is bool,w,'through нужен boolean')
  upper={}
  for a in sc.get('actions',[]):
   if 'capture' in a:
    from .motion_bank import load, GAITS, OVERLAYS, UPPER
    check('locomotion' in raw,w,'включите Motion Capture')
    kind=a['do'];source=load(a.pop('capture'))['metadata']['category']
    if kind in GAITS:check(source==kind,w,'несовместимый цикл')
    else:
     check(kind in OVERLAYS and source in UPPER,w,'несовместимый жест')
     member(a.pop('capture_side','both'),['L','R','both'],w)
     num(a.pop('palm',0),w,0,1)
     windows=upper.setdefault(a['actor'],[])
     check(not any(lo<=a['end'] and a['at']<=hi for lo,hi in windows),w,'пересечение жестов')
     windows.append((a['at'],a['end']))
   if a['do']=='brisk':a['do']='walk'
   if a['do']=='sprint':a['do']='run'
   if a['do']=='reach':
    vec(a.pop('point',None),3,w);a['do']='idle'
  for l in sc.get('dialogue',[])+[a for a in sc.get('audio',[]) if a['type']=='narrator']:
   who=l.get('actor','narrator');v={**d['characters'].get(who,{}),**l}
   speech(v,w)
   if 'text' in l:
    check('voice' in v,w,'выберите пробный voice из catalog/silero.json')
    text=l['text'].lower().replace('—','-').replace('–','-').replace('«','').replace('»','')
    check(not (set(text)-set(S['symbols'])-{'|','-'}),w,'запишите числа словами и проверьте символы')
    check(not re.search(r'\+(?![ауоыиэяюёе])',text),w,'+ перед ударной гласной')
   if 'file' in l:
    p=(ROOT/l.pop('file')).resolve()
    check(p.is_relative_to((ROOT/'assets/audio').resolve()) and p.suffix.lower() in ('.wav','.mp3') and p.is_file() and 'text' not in l,w,'нужен WAV/MP3 из assets/audio вместо text')
    l['text']='file'
   if 'id' in l:
    name=l.pop('id');slug(name,w);check(name not in ids,w,'одинаковые id');ids.add(name)
   for key in SPEECH.split():l.pop(key,None)
   if 'listener' in l:member(l.pop('listener'),cast,w)
   num(l.pop('importance',.4),w,0,1)
  last=0
  for sh in raw.get('cameras',[]):
   check(sh['at']>last,w,'нарушен порядок камер');last=sh['at']
  shots=plan(raw,d['fps'],raw.get('auto',d.get('auto',not raw.get('cameras'))));sc['cameras']=[]
  for sh in shots:
   z=dict(sh);kind=z['type'];member(kind,C['cameras'],w)
   member(z.pop('cut'),C['transitions'],w)
   for key,a,b in [('lens',12,180),('speed',.1,5),('ease',0,1),('aperture',.1,64),('frames',1,120)]:
    if key in z:num(z.pop(key),w,a,b,key=='frames')
   if 'focus' in z:member(z.pop('focus'),cast,w)
   if 'place' in z:
    v=z.pop('place');vec(v,2,w)
    for n in v:num(n,w,0,1)
   if kind in ('pov','reverse'):check(z.get('from') in cast and z['from']!=z['actor'],w,'нужна вторая роль from')
   for k in ('reason','whip_in','whip_out'):z.pop(k,None)
   z['type']='over' if kind=='over' else 'medium';sc['cameras'].append(z)
 return old.validate(data)
def lines(d):
 result=[];offset=0
 for sc in d['scenes']:
  for l in sc.get('dialogue',[])+[a for a in sc.get('audio',[]) if a['type']=='narrator']:
   who=l.get('actor','narrator')
   settings={k:v for k,v in d['characters'].get(who,{}).items() if k in SPEECH.split()}
   settings.update(l);settings.setdefault('id',f'line_{len(result):03d}')
   result.append(dict(settings,actor=who,frame=l['at']+offset,end=l['end']+offset,wav=f'voice_{len(result):03d}.wav',fps=d['fps']))
  offset+=sc['length']
 return result

