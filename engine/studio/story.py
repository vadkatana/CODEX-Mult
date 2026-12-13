"""Version 1 data contract. Standard library only, also used by Blender."""
from pathlib import Path
import math,re,json
ROOT=Path(__file__).resolve().parents[2]
CAT=ROOT/'catalog/studio.json'
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
C=read(CAT)
def fail(where,msg):raise ValueError(f'{where}: {msg}')
def check(test,w,msg):
 if not test:fail(w,msg)
def fields(d,w,keys,required=''):
 check(isinstance(d,dict),w,'нужен объект')
 for k in required.split():check(k in d,w,'нет поля '+k)
 for k in d:check(k in keys.split(),w,'неизвестное поле '+k)
def num(x,w,lo=-100,hi=100,integer=False):
 check(type(x) in ((int,) if integer else (int,float)) and math.isfinite(x) and lo<=x<=hi,w,f'нужно число {lo}…{hi}'+(' (целое)' if integer else ''))
def vec(v,n,w):
 check(isinstance(v,list) and len(v)==n,w,f'нужен массив длины {n}')
 for x in v:num(x,w,-360,4096 if w=="resolution" else 360)
def color(x,w):check(isinstance(x,str) and re.fullmatch('[0-9a-fA-F]{6}',x),w,'нужен RGB из 6 hex знаков')
def member(x,items,w):check(isinstance(x,str) and x in items,w,f'неизвестный ресурс {x!r}')
def slug(x,w):check(isinstance(x,str) and re.fullmatch('[a-z][a-z0-9_]{0,40}',x) and x not in ('con','aux','prn','nul','com1','lpt1'),w,'нужен короткий идентификатор [a-z0-9_]')
def wav(x,w):
 check(isinstance(x,str),w,'нужен путь WAV')
 p=(ROOT/x).resolve()
 check(p.is_relative_to((ROOT/'assets/audio').resolve()) and p.suffix.lower()=='.wav' and p.is_file(),w,'нет WAV в assets/audio: '+x)
 import wave
 try:
  with wave.open(str(p)) as f:check(f.getsampwidth()==2 and f.getnchannels() in (1,2) and f.getnframes()>0,w,'нужен PCM 16 mono/stereo')
 except (wave.Error,EOFError) as e:fail(w,'нечитаемый WAV '+str(e))
def props(seq,w):
 check(isinstance(seq,list),w,'нужен список')
 for p in seq:
  check(isinstance(p,list) and len(p)==4,w,'объект [тип,x,y,z]');member(p[0],C['props'],w);vec(p[1:],3,w)
def validate(d):
 fields(d,'project','version id title duration fps resolution characters scenes','version id title duration fps resolution characters scenes')
 check(d['version']==1,'version','поддерживается 1')
 slug(d['id'],'id');check(type(d['title'])==str and d['title'].strip(),'title','нет названия')
 num(d['duration'],'duration',.1,600);num(d['fps'],'fps',1,60,True)
 vec(d['resolution'],2,'resolution')
 for x in d['resolution']:num(x,'resolution',128,4096,True);check(x%2==0,'resolution','нужны чётные размеры')
 check((ROOT/C['characters']['hero']['model']).is_file(),'hero','нет character.blend')
 chars=d['characters']
 check(isinstance(chars,dict) and 1<=len(chars)<=12,'characters','нужно 1–12 героев')
 for k,c in chars.items():
  slug(k,'characters');fields(c,k,'preset height build shoulders head legs arms skin clothes shirt pants shoes accessory accent voice expression','preset')
  member(c['preset'],C['characters'],k)
  if c['preset']=='hero':check(set(c)<=set(['preset','voice','expression']),k,'визуальный дизайн hero заблокирован')
  for key,val in c.items():
   if key in ['height','build','shoulders','head','legs','arms']:num(val,k+'.'+key,.8,1.2)
   if key in ['skin','shirt','pants','shoes','accent']:color(val,k+'.'+key)
   if key in ['accessory','voice','expression','clothes']:member(val,{'accessory':C['accessories'],'voice':C['voices'],'expression':C['emotions'],'clothes':['tank','jacket']}[key],k)
 check(isinstance(d['scenes'],list) and d['scenes'],'scenes','нужна хотя бы одна сцена')
 total=0
 for i,sc in enumerate(d['scenes']):
  w=f"scenes[{i}]"
  fields(sc,w,'length location cast props actions emotions dialogue cameras lighting effects audio transition','length location cast cameras')
  N=sc['length'];num(N,w+'.length',2,36000,True);total+=N
  member(sc['location'],C['locations'],w);member(sc.get('transition','cut'),C['transitions'],w)
  props(sc.get('props',[]),w+'.props')
  light=sc.get('lighting',{});fields(light,w+'.lighting','strength color')
  num(light.get('strength',1),w,.05,4);color(light.get('color','ffffff'),w)
  cast=sc['cast'];check(type(cast)==dict and cast,w,'нет актёров')
  for a,v in cast.items():member(a,chars,w+'.cast');vec(v,3,w+'.cast.'+a)
  last=0;moving={}
  for group,keys,req in [
   ('actions','actor do at end side angle to target strength blend','actor do at end'),
   ('emotions','actor name at end strength blend','actor name at end'),
   ('dialogue','actor at end text file voice gain','actor at end'),
   ('cameras','type at actor angle span from height tilt amount center','type at actor'),
   ('effects','type at end position color amount actor','type at end'),
   ('audio','type at end file text voice gain pan','type at')]:
   events=sc.get(group,[]);check(type(events)==list,w+'.'+group,'нужен список')
   if group=='cameras':check(events,w,'нет планов')
   for j,e in enumerate(events):
    z=f'{w}.{group}[{j}]';fields(e,z,keys,req)
    at=e['at'];num(at,z+'.at',1,N,True)
    if 'end' in e:num(e['end'],z+'.end',at+(group in ('actions','dialogue')),N,True)
    for k in ['actor','from','target']:
     if k in e:member(e[k],cast,z+'.'+k)
    for k,lo,hi in [('angle',-360,360),('span',.65,100),('amount',0,200),('gain',0,3),('pan',-1,1),('strength',0,1),('blend',0,999),('height',-16,40),('tilt',-90,90)]:
     if k in e:num(e[k],z+'.'+k,lo,hi)
    for k,n in [('position',3),('center',3),('to',2)]:
     if k in e:vec(e[k],n,z+'.'+k)
    if 'file' in e:wav(e['file'],z)
    if 'color' in e:color(e['color'],z)
    if 'voice' in e:member(e['voice'],C['voices'],z)
    if 'text' in e:check(type(e['text'])==str and 0<len(e['text'].strip())<=500,z,'нужен текст до 500 знаков')
    typ=e.get('type')
    if group=='actions':
     act=e['do'];member(act,C[group],z);member(e.get('side','R'),['L','R'],z)
     if act in ('walk','run','turn'):
      check(('angle' if act=='turn' else 'to') in e,z,'нужна цель to или angle')
      a=e['actor'];check(moving.get(a,0)<at,z,'перекрытие или неверный порядок движения');moving[a]=e['end']
     if act=='punch':check('target' in e and e['target']!=e['actor'],z,'нужен другой target')
    if group=='emotions':member(e['name'],C[group],z)
    if group=='cameras':
     member(typ,C[group],z)
     check((at==1 if j==0 else at>last),z,'первый план с 1, затем по возрастанию');last=at
     if typ=='over':check('from' in e and e['from']!=e['actor'],z,'нужен другой актёр from')
    if group=='effects':member(typ,C[group],z)
    if group=='audio':
     member(typ,C['sounds']+['narrator','wav'],z)
     if typ=='wav':check('file' in e,z,'нет файла')
    if group=='dialogue' or typ=='narrator':
     check(('file' in e)^('text' in e),z,'нужно ровно одно из text/file')
     check('end' in e,z,'нужен end')
 check(abs(total-d['duration']*d['fps'])<.0001,'duration',f'сумма сцен {total} кадров, ожидалось {d["duration"]*d["fps"]}')
 return total
def profiles(d):return {k:{**C['characters'][v['preset']],**v} for k,v in d['characters'].items()}


