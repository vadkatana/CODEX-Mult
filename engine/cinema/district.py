"""Modular, local geometry. Repeated pieces reuse the same mesh data."""
from geometry import *
import world
from story import C
import random
from effects import insert
def kit(name,x,y,z):
 ink='0e1728';bronze='bb6741';cream='ffe4a3';teal='40d6d5';steel='394960'
 rng=random.Random(437);blocks={}
 def block(l,p,w,m):
  key=(w,m)
  if key not in blocks:
   o=box(l,(0,0,0),w,m);blocks[key]=o
  else:
   o=blocks[key].copy();b.context.scene.collection.objects.link(o)
  o.location=(p[0]+x,p[1]+y,p[2]+z);return o
 def bar(a,c,r,m):return rod(name,V((x,y,z))+V(a),V((x,y,z))+V(c),r,m)
 def glow(p,w,h,m,k,vertical=True):return card(V((x,y,z))+V(p),w,h,radial('Bloom',m,k),vertical)
 def text(body,p,size,color):
  data=b.data.curves.new('Lettering','FONT');data.body=body;data.align_x='CENTER';data.align_y='CENTER';data.size=size;data.materials.append(emit(color))
  o=b.data.objects.new(body,data);b.context.scene.collection.objects.link(o)
  o.location=V((x,y,z))+V(p);o.rotation_euler.x=pi/2
 def beam(pos,end,r,m):return bar(pos,end,r,m)
 if name=='tram_stop':
  bar((0,0,0),(0,0,7.36),.087,ink);bar((-.046,-.06,0),(-.046,-.06,7.31),.019,'7997ad')
  bar((0,0,0),(0,0,1.15),.19,steel)
  for r,m,dy in [(1.02,ink,-.13),(.95,'2d869b',-.19),(.89,'112340',-.23),(.82,'142945',-.26)]:
   rod('Stop roundel',(x,y+dy+.07,z+6.51),(x,y+dy,z+6.51),r,m,48)
  text('17',(0,-.28,6.53),1.46,cream);glow((0,-.35,6.45),3.7,3.8,'42bdff',.26)
  block('Timetable',(0,-.1,4.12),(1.54,.18,2.14),ink)
  block('Poster',(0,-.21,4.12),(1.39,.06,1.97),'b9c9c4')
  block('Header',(0,-.25,4.89),(1.38,.05,.38),'bf4432')
  text('00:17',(0,-.289,4.9),.33,'ffedc5')
  for j in range(7):
   block('Time',(-.41,-.251,4.48-j*.177),(.32,.021,.062),'31536b')
   block('Route',(.175,-.251,4.48-j*.177),(.67,.021,.043),'395969')
  for i in range(4):block('Seat',(-.89,-.82+.24*i,1.45),(3.3,.21,.117),['905640','6b453a'][i%2])
  for d in (-1,1):block('Cast iron',(-.89+1.23*d,-.52,.68),(.154,.75,1.38),ink)
 if name=='wires':
  for dx in [-1.34,1.34]:
   bar((dx,-17,8.35),(dx,9,8.35),.026,ink)
   for j in range(-2,2):
    bar((dx,j*4,8.35),(dx+.48,j*4,8.97),.031,steel)
    bar((-11,j*4,8.97),(11,j*4,8.97),.023,ink)
 if name=='kiosk':
  block('Kiosk',(0,1,3.21),(5.4,1.67,6.34),ink)
  block('Enamel',(0,0,1.09),(5.22,.16,2.15),'153642')
  for i in range(-11,12):block('Groove',(i*.22,-.1,1.11),(.035,.05,1.84),'0e2636')
  block('Backlight',(0,.108,3.68),(5.07,.07,2.96),'995037')
  for j in range(4):
   h=2.25+j*.69
   block('Shelf',(0,-.065,h),(5.11,.16,.085),'432f34')
   for i in range(20):
    k=rng.choice([.29,.34,.47,.54]);m=rng.choice(['744034','d77b47','ab4840','344653','d9a565','ffba64'])
    block('Tins',(-2.28+.24*i,-.023,h+k/2+.055),(.18,.102,k),m)
    if i%4==0:block('Label',(-2.28+.24*i,-.08,h+.21),(.135,.021,.075),'fed292')
  block('Counter',(0,-.26,2.143),(5.57,.79,.153),steel)
  for i in range(-2,3):block('Steel mullion',(i*1.257,-.169,3.6),(.094,.17,3.01),ink)
  for i in range(-6,7):
   o=block('Awning',(i*.43,-.44,5.195),(.426,1.31,.11),'ab3938' if i%2==0 else 'df9965');o.rotation_euler.x=.27
   block('Valance',(i*.43,-1.052,4.93),(.426,.09,.258),'912f32' if i%2==0 else 'e6ad76')
  block('Sign',(0,-.137,6.126),(5.46,.36,1.26),'103146')
  for h in (5.61,6.64):block('Tube',(0,-.34,h),(5.37,.054,.048),teal)
  text('K O   E',(0,-.35,6.145),1.04,'ffdf94')
  # Overlay the Cyrillic Ф in the same single-stroke lettering.
  for i in range(24):
   def phi(j):return (.544+.39*cos(j*pi/12),-.39,6.14+.25*sin(j*pi/12))
   bar(phi(i),phi(i+1),.044,'ffdf94')
  bar((.544,-.39,5.75),(.544,-.39,6.54),.049,'ffdf94')
  glow((0,-.4,6.12),6.3,2.4,'ff9240',.38)
  glow((0,-1.21,3.67),7,5.1,'ff8f3a',.43)
  glow((0,-2,.033),5.26,8.26,'ff7e33',.17,False)
  for i in range(38):
   xx=rng.uniform(-2.36,2.36);yy=rng.uniform(-6,-.2)
   block('Reflection',(xx,yy,.015),(rng.uniform(.09,.62),.031,.003),rng.choice(['6b4655','935746','45566b']))
 if name=='tram':
  # Side elevation, vintage red enamel with lit compartments.
  block('Bogies',(7.1,0,.68),(13.68,1.43,.67),ink)
  for u in (1.31,2.41,11.44,12.54):
   bar((u,-.78,.5),(u,.78,.5),.48,ink);bar((u,-.82,.5),(u,-.78,.5),.26,steel)
  block('Enamel',(7.12,0,2.11),(14.13,1.76,2.52),'982e32')
  block('Ivory',(7.12,0,4.81),(14.13,1.79,3.54),'dcb884')
  block('Roof',(7.13,0,6.65),(14.42,1.94,.39),ink)
  block('Gutter',(7.13,-1,6.39),(14.25,.04,.067),'4e626c')
  for h,col_ in [(1.26,'551e28'),(2.82,'ffd690')]:block('Stripe',(7.1,-.894,h),(14.09,.044,.086),col_)
  for i in range(7):
   u=1.09+1.97*i
   block('Window seal',(u,-.924,4.62),(1.83,.098,2.73),ink)
   block('Window',(u,-.986,4.62),(1.65,.045,2.54),['f8ad5a','ffd084','ffa746'][i%3])
   block('Transom',(u,-1.03,5.42),(1.76,.062,.1),'835039')
   block('Grab rail',(u+.474,-1.023,4.54),(.06,.046,2.29),'ab6235')
   block('Fluorescent',(u,-1.021,5.77),(1.32,.031,.104),'fffaab')
   if i in (0,3,6):
    block('Destination',(u,-1.054,4.54),(1.51,.055,1.34),'2b2838')
    text('17',(u,-1.1,4.56),1.49,'fff2b0')
   else:
    block('Seat',(u-.24,-1.077,3.79),(.81,.057,.84),'80403a')
    block('Seat',(u+.49,-1.077,3.53),(.47,.057,.35),'743434')
   glow((u,-1.19,4.83),3.35,3.43,'ffab48',.37)
   glow((u,-1.41,.039),2.22,5,'ed7645',.18,False)
  for h,r,m in [(1.96,.37,ink),(1.96,.293,'fff5bd')]:bar((.42,-.97,h),(.42,-(1.05-r*.16),h),r,m)
  glow((.42,-1.22,1.96),5,4,'ffb649',1.66)
  glow((.42,-2.36,.034),1.7,7.3,'ffb243',.64,False)
  for j in (0,1):bar((4+j*.25,0,6.78),(5.4+j*.25,0,8.35),.051,ink)
  bar((5.56,-1.34,8.35),(5.56,1.34,8.35),.043,ink)
 if name=='car':
  for h,w,d,m in [(.77,5.8,1.03,ink),(.99,5.93,.62,'2b5766'),(1.59,3.71,.89,'243745'),(2.07,3.98,.16,'386070')]:
   block('Taxi',(0,0,h),(w,2.3,d),m)
  for sign in (-1,1):
   block('Glass',(sign*.92,-1.16,1.66),(1.65,.04,.69),'567489')
   bar((sign*1.92,-1.32,.56),(sign*1.92,1.22,.56),.569,ink)
   bar((sign*1.92,-1.35,.56),(sign*1.92,-1.32,.56),.286,steel)
   block('Lamp',(sign*2.88,-1.105,1.04),(.24,.24,.25),cream)
 if name=='service_pipe':
  for i in range(3):
   u=i*.31;bar((u,0,0),(u,0,7),.122,steel);bar((u,0,7),(u,1,7.6),.122,steel)
   for j in range(4):bar((u,0,.4+j*1.7),(u,0,.55+j*1.7),.148,ink)
 if name=='books':
  for j in range(7):
   h=rng.uniform(.39,.63);block('Binding',(j*.104,0,h/2),(.098,.4,h),rng.choice([steel,bronze,'65557a','a04937']))
   block('Gold leaf',(j*.104,-.209,.138),(.096,.024,.021),cream)
 if name=='reading_lamp':
  bar((0,0,0),(0,0,3.56),.048,ink);bar((0,0,0),(0,0,.127),.39,steel)
  lathe('Shade',[(x,y,h+z,r,r) for h,r in [(3.38,.68),(4.13,.37)]],cream,outline=.016)
  glow((0,-.71,3.58),3.8,3.1,'ff9040',.43)
 if name=='planter':
  lathe('Clay',[(x,y,z+r*3-.84,r,r) for r in (.28,.55)],bronze)
  for i in range(10):bar((0,0,.68),(sin(i)*.56,cos(i)*.53,rng.uniform(1,2.22)),.112,'3c7062')
def make(sc,extra):
 from engine.production import set_assets
 sizes = dict(SheenChair=.94,GlassVaseFlowers=.46,ToyCar=.12,Lantern=.51,WaterBottle=.25,BoomBox=.32)
 sizes.update({k:v["height"] for k,v in set_assets.CITY.items()})
 props,library = [],{}
 for i,prop in enumerate(sc.get("props",[])):
  if prop[0] not in sizes:
   props.append(prop)
   continue
  warm = sc.get("lighting",{}).get("scheme") in ("sunset","day")
  library["set_"+str(i)] = dict(asset=prop[0],height=sizes[prop[0]],point=[v/3.35 for v in prop[1:]],
                                tint=[1,.89,.76] if warm else [.71,.8,1])
 if library:
  set_assets.place(library,3.35)
  sc = dict(sc,props=props)
 if sc["location"]=="forest_path":
  from engine.cinema import grove
  grove.make()
  for p in props:
   if p[0] in extra:kit(*p)
   else:world.prop(*p)
  return
 if sc['location']=='animation_lab':
  box('Ground',(0,0,-.1),(120,120,.2),'2a3950')
  for i in range(-40,41):
   color='567392' if i%5==0 else '3b5068'
   box('Grid',(i,0,.001),(.016,80,.002),color)
   box('Grid',(0,i,.001),(80,.016,.002),color)
  for p in sc.get('props',[]):
   if p[0] in extra:kit(*p)
   else:world.prop(*p)
  return
 world.make(dict(sc,props=[p for p in sc.get('props',[]) if p[0] not in extra]))
 default={'office':[('reading_lamp',6,5,0),('planter',-6,5,0)],'living_room':[('reading_lamp',-6,5,0),('planter',5,4,0)],'warehouse':[('service_pipe',-1,7,0)],'day_street':[('car',6,2,0),('wires',0,2,0)]}
 for p in default.get(sc['location'],[])+[p for p in sc.get('props',[]) if p[0] in extra]:kit(*p)

def traffic(sc,offset,total):
 from effects import show
 for event in sc.get('vehicles',[]):
  prev=set(b.context.scene.objects);kit(event['type'],0,0,0)
  items=set(b.context.scene.objects)-prev
  rig=b.data.objects.new(event['type']+'.Path',None);b.context.scene.collection.objects.link(rig)
  first=offset+event['at'];last=offset+event['end']
  for o in items:o.parent=rig;show(o,first,last,total)
  for F in range(first,last+1):
   rig.location=V(event['from']).lerp(V(event['to']),(F-first)/(last-first));insert(rig,F,'location')

