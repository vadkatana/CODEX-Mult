"""Fast checks without Blender or provider startup. Includes an FFmpeg transition test."""
from pathlib import Path
import sys,copy,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import director as api
from engine.cinema import contract,planner,montage
root=api.ROOT
for name,rev,frames in [('tram','235dfcd7f495',240),('relay','c71a20b7a793',216)]:
 d=api.load_story(root/f'stories/{name}.json')
 assert d['fps']==24 and api.validate(d)==frames and api.create_project(d).name==rev
 print(name,rev,'OK')
original=api.read(root/'stories/tram_v2.json')
for profile,xy in contract.C['profiles'].items():
 for orientation in ['portrait','landscape']:
  d=dict(original,profile=profile,orientation=orientation)
  assert api.validate(d)==300 and d['fps']==30
  assert d['resolution']==(xy[:2] if orientation=='landscape' else xy[1::-1])
  print(profile,orientation,d['resolution'])
d=copy.deepcopy(original);sc=d['scenes'][0];del sc['cameras']
api.validate(d);rows=planner.listing(contract.compile_story(d))
assert rows[0]['first']==1 and rows[-1]['last']==300 and len(rows)>=4
assert rows==planner.listing(contract.compile_story(d))
print(planner.board(rows))
for kind in contract.C['cameras']:
 shot={'at':1,'actor':'max','type':kind}
 if kind in ('over','reverse','pov'):shot['from']='nika'
 if kind=='rack':shot['focus']='nika'
 sc.update(auto=False,cameras=[shot])
 assert api.validate(d)==300
print('Camera types',len(contract.C['cameras']))
for cut in contract.C['transitions']:
 sc['cameras']=[dict(at=1,actor='max',type='wide'),dict(at=21,actor='nika',type='medium',cut=cut,frames=4)]
 api.validate(d);plan=contract.compile_story(d)
 pos=plan['scenes'][0]['cameras'][1]['at']
 assert pos=={'j_cut':25,'l_cut':17}.get(cut,21)
 plan['scenes'][0]['length']=42
 filters=montage.video(plan)
 if filters:
  media=subprocess.check_output([api.FF,'-v','error','-f','lavfi','-i','testsrc2=s=64x48:r=30:d=1.4',*filters,'-pix_fmt','rgb24','-f','rawvideo','-'])
  assert len(media)==42*64*48*3,(cut,len(media))
 print(cut,pos,filters)
for bad in ['bad-provider','missing-stem','odd-frames','unknown-transition','missing-actor']:
 d=copy.deepcopy(original);sc=d['scenes'][0]
 if bad=='bad-provider':d['characters']['max']['provider']='unpaid_demo'
 elif bad=='missing-stem':sc['dialogue'][0]={'actor':'max','at':1,'end':6,'file':'../test.mp3'}
 elif bad=='odd-frames':sc['length']=301
 elif bad=='unknown-transition':sc['cameras'][0]['cut']='nonsense'
 else:sc['cameras'][0]['actor']='nobody'
 try:api.validate(d)
 except (ValueError,KeyError):continue
 raise AssertionError(bad)
print('OK')

