"""Modular sets and props. The original alley is a reusable kit."""
from geometry import *
import runpy,random
from story import ROOT,C
def prop(key,x,y,z):
 def B(p,size,m):return box(key,tuple(a+d for a,d in zip((x,y,z),p)),size,m)
 dark='13192b';rim='536376';steel='303e54';wood='954f34';tan='d38a4a'
 if key=='road':B((0,0,-.08),(70,60,.16),'52566a')
 if key=='sidewalk':
  for i in range(-9,10):B((i*2,0,.09),(1.975,2,.18),'9699a6')
 if key=='brick':
  B((0,.13,4.5),(7,.22,9),'483848')
  for j in range(19):
   for i in range(7):B((i-3+(j%2)*.34,0,.22+j*.47),(.955,.07,.431),['91564f','a56050','b36952'][(i*5+j)%3])
 if key=='facade':
  prop('brick',x,y,z)
  for dx in [-1.66,1.66]:prop('window',x+dx,y-.3,z+3.68)
  prop('door',x,y-.24,z)
 if key=='window':
  B((0,0,2.38),(3.1,.2,3.8),dark)
  for j in [-1,1]:
   for i in [-1,1]:B((i*.721,-.15,2.38+j*.89),(1.355,.106,1.68),'a1cce2' if j==1 else '779bb6')
  B((0,-.13,.53),(3.51,.5,.18),rim)
 if key=='door':
  B((0,0,2.7),(2.81,.22,5.4),dark);B((0,-.165,2.61),(2.54,.18,5.18),steel);B((.89,-.29,2.46),(.39,.13,.12),tan)
 if key=='lamp':
  B((0,0,3.36),(.14,.14,6.72),dark);B((0,0,6.58),(.6,.58,1.03),'ffdf8a')
  B((0,0,7.17),(.84,.72,.16),dark);B((0,0,6.05),(.71,.7,.13),dark)
  card((x,y-.33,z+6.6),4,4,radial('warm','ff982b',.63))
 if key=='stairs':
  for i in range(11):
   B((0,i*.421,.19+i*.359),(2.88,.47,.35),steel);B((0,i*.421-.23,.36+i*.359),(2.9,.05,.04),rim)
   if i%2==0:B((1.35,i*.421,1.27+i*.359),(.085,.085,1.9),tan)
  rod('Rail',(x+1.35,y,z+2.17),(x+1.35,y+4.21,z+5.76),.078,tan)
 if key=='fence':
  for j in range(-7,8):B((j*.42,0,1.78),(.065,.14,3.56),dark)
  for i in [.47,3.13]:B((0,0,i),(6.1,.19,.093),rim)
 if key in ['chair','desk','table','bench','sofa']:
  w,h={'chair':(2.07,1.46),'desk':(4.4,2.53),'bench':(4,1.47),'sofa':(5.5,1.42),'table':(3.92,1.16)}[key]
  for d in (-1,1):
   for r in (-1,1):B((d*(w/2-.2),r*.62,h/2),(.17,.17,h),dark)
  B((0,0,h-.105),(w,1.84,.21),wood if key!='sofa' else '244953')
  if key in ['chair','bench','sofa']:
   B((0,.8,h+.86),(w,.24,1.87),'33606c' if key=='sofa' else wood)
  if key=='sofa':
   for d in (-1,1):B((d*2.7,0,h*.79),(.53,2,2.1),'366470')
  if key=='desk':
   B((0,.3,h+.94),(2.2,.19,1.42),dark);B((0,.17,h+.94),(2.06,.08,1.27),'588dad')
 if key=='shelf':
  for d in (-1,1):B((d*1.78,0,2.8),(.24,1.04,5.6),wood)
  for j in range(5):
   B((0,0,j*1.37+.1),(3.61,1.04,.17),wood)
   for k in range(6):B((-1.4+k*.36,0,j*1.37+.71),(.315,.82,1.02),[tan,steel,'ad4b42'][(j+k)%3])
 if key=='barrel':
  for lo,hi,c,r in [(0,2.21,'793d38',.736),(.06,.17,dark,.775),(.68,.75,rim,.764),(1.53,1.62,rim,.765),(2.1,2.21,dark,.776)]:
   lathe('Drum',[(x,y,z+h,r,r) for h in (lo,hi)],c,outline=0)
 if key=='crates':
  for dx,dz in [(-1.04,0),(1.04,0),(.07,2.11)]:
   B((dx,0,dz+1.04),(2.05,2,2.08),'493540')
   for j in range(6):B((dx,-1.02,dz+.16+j*.346),(1.94,.07,.309),['765043','805447','835c4a'][j%3])
   for h in [.14,1.94]:B((dx,-1.08,dz+h),(2.06,.13,.185),'ac7750')
   for l in (-1,1):B((dx+l*.898,-1.09,dz+1),(.19,.12,2.06),'ac7750')
   rod('Strut',(x+dx-.84,y-1.17,z+dz+.2),(x+dx+.84,y-1.17,z+dz+1.88),.096,'b0774f',4)
def industrial():
 dark='101627';metal='263047';edge='526078';gold='f9ac36'
 for x in range(-12,14,2):
  box('Wall panel',(x,7.78,6), (1.97,.25,12),metal)
  box('Vertical',(x+1,7.41,6),(.27,.55,12),dark)
  box('Lip',(x+1.13,7.11,6),(.039,.02,12),edge)
 for z in [1.01,6.32,10.44]:box('I beam',(0,7.2,z),(26,.34,.3),dark)
 for x in (-7.5,-3.5,.5,4.5,8.5):
  for j in range(5):
   box('Skylight',(x-1.37+j*.69,7.55,8.7),(.64,.15,2.55),['406281','537897','60849c'][(j+1)%3])
  box('Sill',(x,7.11,7.37),(3.76,.66,.17),dark)
 for j in range(2):
  rod('Pipe',(-12,6.81,6.71+j*.33),(12,6.81,6.71+j*.33),.14,'7c442e')
 for x in [-9,-3,3,9]:
  for dx in [-1.7,1.7]:rod('Chain',(x+dx,4.2,8.65),(x+dx,4.2,12),.041,dark)
  box('Fixture',(x,4.2,8.62),(4.1,.68,.31),dark)
  box('Tube',(x,4,8.44),(3.83,.5,.17),'aee5ff')
  card((x,3.8,8.39),6.6,2.7,radial('Bloom','90d9ff',.71))
 box('Shutter',(.53,6.91,3.2),(6.95,.49,6.4),dark)
 for i in range(21):
  box('Roll',(.53,6.56,.166+.297*i),(6.51,.19,.283),['2c4056','32465c','364b60'][i//7])
  box('Glint',(.53,6.46,.259+.297*i),(6.51,.028,.022),edge)
 for x in [-2.84,3.9]:
  box('Caution',(x,6.19,3.16),(.33,.51,6.32),dark)
  for j in range(12):
   y=5.91;z=.54*j
   geo('Hazard',[(x-.16,y,z),(x+.16,y,z+.23),(x+.16,y,z+.51),(x-.16,y,z+.28)],[(0,1,2,3)],gold)
  box('Beacon',(x,6.15,6.39),(.41,.44,.28),'ff472d')
  card((x,5.89,6.43),2,2,radial('Red','ff2e16',1.73))
 # Stencilled bay number and electrical panel
 font=b.data.curves.new('Bay','FONT');font.body='07';font.align_x='CENTER';font.size=2.84
 o=b.data.objects.new('Bay',font);b.context.scene.collection.objects.link(o);o.rotation_euler.x=pi/2;o.location=(.53,6.41,2.22);font.materials.append(emit('78899c'))
 box('Panel',(-3.73,5.98,4.9),(1.31,.61,2.52),dark)
 box('Panel cover',(-3.73,5.59,4.9),(1.19,.25,2.36),edge)
 for j in range(5):box('Vent',(-3.73,5.42,5.32+j*.123),(.78,.13,.055),dark)
 for x in (-3.97,-3.72,-3.47):box('LED',(x,5.41,4.48),(.14,.11,.14),gold)
 for i in range(-9,8):
  box('Floor joint',(i*2.04,-1,.003),(.025,18,.005),dark)
  box('Joint',(0,i*2,.004),(24,.025,.005),dark)
 for x in [-5.14,4.76]:
  box('Safety',(x,0,.011),(.112,16,.009),'aa7741')
  for i in range(-7,7):box('Mark',(x+.25,i,.011),(.07,.55,.009),'be8745')
def make(sc):
 cfg=C['locations'][sc['location']];kit=cfg['kit']
 if kit=='alley':
  ns=runpy.run_path(str(ROOT/'engine/night/street.py'),init_globals={**globals(),'s':b.context.scene})
  halo=radial('Sodium','ff8929',1.12)
  for x,y,z in ns['lamps']:card((x,y-1.11,z),5.45,5.45,halo)
  card((-1.32,8.48,5.81),5.2,3.8,radial('Ice','229be9',.61))
 elif kit=='street':
  prop('road',0,0,0);prop('sidewalk',0,6,0)
  for n in range(-4,5):prop('facade',7*n,9,.03)
  for n in range(-7,8):box('Paint',(n*2,-2,.01),(1.2,.12,.02),'ead894')
 else:
  box('Floor',(0,0,-.1),(26,45,.2),cfg['floor'])
  for x in [-12,12]:box('Wall',(x,-1,6),(.31,22,12),cfg['wall'])
  box('Wall',(0,8.19,6),(26,.39,12),cfg['wall'])
  if kit=='industrial':industrial()
  else:
   box('Moulding',(0,7.94,.23),(24,.15,.46),'252638')
   for i in range(-5,5):box('Seam',(i*2.23,-3,.001),(.012,22,.002),'242339')
 for p in cfg['props']+sc.get('props',[]):prop(*p)

