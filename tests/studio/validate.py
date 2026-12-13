from pathlib import Path
from copy import deepcopy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import director as api
from engine.studio.story import C
stories=[api.load_story(p) for p in [api.ROOT/'stories/tram.json',api.ROOT/'stories/relay.json',Path(__file__).with_name('library.json')]]
def rejected(path,value):
 d=deepcopy(stories[0]);item=d
 for k in path[:-1]:item=item[k]
 item[path[-1]]=value
 try:api.validate(d)
 except ValueError as ex:print('PASS',ex);return
 raise AssertionError((path,value))
for k,v in [('id','../escaped'),('duration',100),('resolution',[801,540]),('fps',0),('characters',[]),('scenes',[])]:rejected([k],v)
for k,v in [('location','invalid'),('cast',{'ghost':[1,1,1]}),('props',[['ghost',1,1,1]]),('cameras',[]),('transition','dissolve'),('audio',[dict(type='wav',at=1,file='missing.wav')])]:rejected(['scenes',0,k],v)
for key,arg,bad in [('actions','do','nonexistent'),('actions','actor','lost'),('actions','end',299),('cameras','type','fisheye'),('cameras','at',5),('dialogue','voice','unknown'),('emotions','name','ghost'),('effects','type','bad'),('effects','color','#777')]:
 rejected(['scenes',0,key,0,arg],bad)
rejected(['characters','max','shirt'],'333333')
for category,key in [('actions','do'),('cameras','type'),('effects','type'),('locations',None)]:
 used=set()
 for d in stories:
  for sc in d['scenes']:
   if key is None:used.add(sc['location'])
   else:used.update(e[key] for e in sc.get(category,[]))
 missing=set(C[category])-used
 print(category,len(used),'missing',missing)
 assert not missing
print('PASS contracts')

